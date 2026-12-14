"""Reglas de negocio del dashboard de presupuesto por persona.

Todo se expresa en Lempiras. Las requisiciones en dólares se convierten con la
tasa de cambio guardada en la tabla de pagos (``SolicitudPago.tasa_cambio_usd``).
"""
from decimal import Decimal, InvalidOperation

from presupuestos.models import SolicitudPago
from presupuestos.selectors import presupuesto_personal as sel

CERO = Decimal('0')
CODIGOS_USD = {'USD', 'US$', 'US', 'DOLAR', 'DÓLAR', 'DOLARES', 'DÓLARES'}


def _nombre(user):
    if user is None:
        return 'Sin solicitante'
    return user.get_full_name() or user.username


def es_dolar(moneda):
    """True si la moneda de la requisición es dólar."""
    if moneda is None:
        return False
    return (moneda.codigo or '').strip().upper() in CODIGOS_USD or (moneda.simbolo or '').strip() in ('$', 'US$')


def _nueva_persona(uid, user):
    return {'usuario_id': uid, 'nombre': _nombre(user), 'requisiciones': {}, 'total': CERO,
            'sin_tasa': 0}


def construir_dashboard(solicitud):
    """Detalle por persona (en Lempiras): requisiciones, total pedido, límite y exceso."""
    tasa = solicitud.tasa_cambio_usd
    personas = {}
    total_usd = CERO
    pendientes_tasa = 0

    for item in sel.items_pago_de_solicitud(solicitud.pk):
        req = item.requisicion
        user = req.usuario_solicitante
        uid = user.pk if user else None
        persona = personas.setdefault(uid, _nueva_persona(uid, user))
        moneda = req.moneda
        usd = es_dolar(moneda)
        if usd:
            monto_hnl = item.monto_solicitado * tasa if tasa else None
            total_usd += item.monto_solicitado
        else:
            monto_hnl = item.monto_solicitado

        r = persona['requisiciones'].setdefault(req.pk, {
            'id': req.pk,
            'numero': req.cr8ca_requisicion,
            'asunto': req.cr8ca_asunto,
            'proveedor': req.proveedor.nombre if req.proveedor else '',
            'es_usd': usd,
            'monto_original': CERO,
            'monto': CERO,
            'sin_tasa': False,
            'pagos': [],
        })
        r['monto_original'] += item.monto_solicitado
        if monto_hnl is None:
            r['sin_tasa'] = True
            persona['sin_tasa'] += 1
            pendientes_tasa += 1
        else:
            r['monto'] += monto_hnl
            persona['total'] += monto_hnl
        r['pagos'].append({
            'solicitud_id': item.solicitud_id,
            'descripcion': item.descripcion,
            'estatus': item.estatus,
            'monto_original': item.monto_solicitado,
            'monto': monto_hnl,
            'es_usd': usd,
        })

    limite = solicitud.limite_presupuesto
    total_general = sum((p['total'] for p in personas.values()), CERO)
    filas = []
    for persona in personas.values():
        persona['requisiciones'] = list(persona['requisiciones'].values())
        persona['porcentaje_tabla'] = (
            round(float(persona['total'] / total_general * 100), 1) if total_general else 0)
        filas.append(persona)
    filas.sort(key=lambda p: (-p['total'], p['nombre'].lower()))

    hay_limite = limite is not None and limite > 0
    excedido = hay_limite and total_general > limite
    pct = float(total_general / limite * 100) if hay_limite else None
    return {
        'personas': filas,
        'total_general': total_general,
        'total_requisiciones': sum(len(p['requisiciones']) for p in filas),
        'total_usd': total_usd,
        'tasa': tasa,
        'pendientes_tasa': pendientes_tasa,
        'limite': limite if hay_limite else None,
        'disponible': (limite - total_general) if hay_limite else None,
        'excedido': excedido,
        'exceso': (total_general - limite) if excedido else CERO,
        'porcentaje': round(pct, 1) if pct is not None else None,
        'barra': min(round(pct), 100) if pct is not None else 0,
    }

def _a_decimal(valor, mensaje):
    try:
        return Decimal(str(valor).replace(',', '').strip())
    except (InvalidOperation, ValueError):
        raise ValueError(mensaje)


def guardar_limite(solicitud_id, monto):
    """Guarda el límite (HNL) de la tabla de pagos. Vacío o 0 lo elimina."""
    solicitud = SolicitudPago.objects.get(pk=solicitud_id)
    if str(monto).strip() in ('', '0'):
        solicitud.limite_presupuesto = None
    else:
        monto = _a_decimal(monto, 'Monto inválido.')
        if monto < 0:
            raise ValueError('El límite no puede ser negativo.')
        solicitud.limite_presupuesto = monto
    solicitud.save(update_fields=['limite_presupuesto', 'actualizado_en'])
    return solicitud.limite_presupuesto

def guardar_tasa(solicitud_id, tasa):
    """Guarda la tasa USD→HNL de una tabla de pagos. Vacío o 0 la elimina."""
    solicitud = SolicitudPago.objects.get(pk=solicitud_id)
    if str(tasa).strip() in ('', '0'):
        solicitud.tasa_cambio_usd = None
    else:
        tasa = _a_decimal(tasa, 'Tasa inválida.')
        if tasa <= 0:
            raise ValueError('La tasa debe ser mayor que cero.')
        solicitud.tasa_cambio_usd = tasa
    solicitud.save(update_fields=['tasa_cambio_usd', 'actualizado_en'])
    return solicitud.tasa_cambio_usd


# ---------------------------------------------------------------------------
# Dashboard para pantalla / TV
# ---------------------------------------------------------------------------

def solicitud_de_config(config):
    """Tabla de pagos a mostrar: la elegida o, si no hay, la más reciente."""
    return config.solicitud or sel.listar_solicitudes().first()


def _f(valor):
    """Decimal -> float para JSON (None se conserva)."""
    return None if valor is None else float(valor)


def datos_tv(config):
    """Datos del dashboard de pantalla, listos para serializar a JSON."""
    resultado = {
        'config': {
            'titulo': config.titulo,
            'subtitulo': config.subtitulo,
            'intervalo_refresh': config.intervalo_refresh,
            'segundos_slide': config.segundos_slide,
            'mostrar_resumen': config.mostrar_resumen,
            'mostrar_ranking': config.mostrar_ranking,
            'mostrar_personas': config.mostrar_personas,
            'mostrar_requisiciones': config.mostrar_requisiciones,
        },
        'solicitud': None,
    }
    solicitud = solicitud_de_config(config)
    if solicitud is None:
        return resultado

    data = construir_dashboard(solicitud)
    ids = [p['usuario_id'] for p in data['personas'] if p['usuario_id']]
    fotos = sel.fotos_por_usuario(ids)

    personas = []
    requisiciones = []
    for p in data['personas']:
        personas.append({
            'nombre': p['nombre'],
            'es_persona': p['usuario_id'] is not None,
            'foto': fotos.get(p['usuario_id']),
            'total': _f(p['total']),
            'num_requisiciones': len(p['requisiciones']),
            'porcentaje_tabla': p['porcentaje_tabla'],
            'sin_tasa': p['sin_tasa'],
        })
        for r in p['requisiciones']:
            requisiciones.append({
                'numero': r['numero'],
                'asunto': r['asunto'] or '',
                'proveedor': r['proveedor'],
                'persona': p['nombre'],
                'monto': _f(r['monto']),
                'es_usd': r['es_usd'],
                'monto_original': _f(r['monto_original']),
                'sin_tasa': r['sin_tasa'],
            })
    requisiciones.sort(key=lambda r: -r['monto'])

    con_pagos = [p for p in personas if p['total'] > 0 and p['es_persona']]
    mayor = max(con_pagos, key=lambda p: p['total']) if con_pagos else None
    menor = min(con_pagos, key=lambda p: p['total']) if len(con_pagos) >= 2 else None

    resultado.update({
        'solicitud': {'id': solicitud.pk, 'descripcion': solicitud.descripcion,
                      'fecha': solicitud.fecha_solicitud.strftime('%d/%m/%Y')},
        'resumen': {
            'total': _f(data['total_general']),
            'limite': _f(data['limite']),
            'disponible': _f(data['disponible']),
            'excedido': data['excedido'],
            'exceso': _f(data['exceso']),
            'porcentaje': data['porcentaje'],
            'total_usd': _f(data['total_usd']),
            'tasa': _f(data['tasa']),
            'pendientes_tasa': data['pendientes_tasa'],
            'num_personas': len(personas),
            'num_requisiciones': data['total_requisiciones'],
        },
        'mayor': mayor,
        'menor': menor,
        'top3': sorted(con_pagos, key=lambda p: -p['total'])[:3],
        'personas': personas,
        'requisiciones': requisiciones[:10],
    })
    return resultado


def _entero(valor, minimo, maximo, defecto):
    try:
        return max(minimo, min(maximo, int(valor)))
    except (TypeError, ValueError):
        return defecto


def guardar_config(config, post):
    """Guarda la configuración del dashboard, el límite y la tasa de la tabla elegida."""
    config.titulo = (post.get('titulo') or config.titulo).strip()[:200]
    config.subtitulo = (post.get('subtitulo') or '').strip()[:300]
    config.intervalo_refresh = _entero(post.get('intervalo_refresh'), 10, 600, config.intervalo_refresh)
    config.segundos_slide = _entero(post.get('segundos_slide'), 5, 120, config.segundos_slide)
    for campo in ('mostrar_resumen', 'mostrar_ranking', 'mostrar_personas', 'mostrar_requisiciones'):
        setattr(config, campo, campo in post)

    solicitud_id = post.get('solicitud')
    if solicitud_id:
        solicitud = SolicitudPago.objects.get(pk=solicitud_id)
        config.solicitud = solicitud
        guardar_limite(solicitud.pk, post.get('monto_limite', ''))
        guardar_tasa(solicitud.pk, post.get('tasa', ''))
    else:
        config.solicitud = None
    config.save()
    return config


def regenerar_token(config):
    """Invalida el enlace público anterior y genera uno nuevo."""
    from presupuestos.models import _nuevo_token_dashboard
    config.token = _nuevo_token_dashboard()
    config.save(update_fields=['token'])
    return config.token
