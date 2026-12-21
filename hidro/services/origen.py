"""
Autollenado del Reporte Hidro desde su origen (ticket del callcenter u OTNP).

Mapeo ticket:
    dependencia        ← institución del enlace solicitante · edificio de la ubicación · unidad
    ticket             ← folio del ticket (o ID de solicitud)
    area_sistema       ← ruta de la ubicación · área
    servicio           ← servicio
    fecha_emision      ← fecha de solicitud
    usuario_reporta    ← solicitante
    fecha_restriccion / fecha_reprogramacion ← restricción de acceso

Mapeo OTNP:
    ticket             ← código de la orden (OTNP-AAAA-00000)
    dependencia        ← edificio de la ubicación
    area_sistema       ← ruta de la ubicación
    fecha_emision      ← fecha de creación
    usuario_reporta    ← solicitante del aviso
    fecha_restriccion  ← inicio real (o programado)
    fecha_reprogramacion ← fin real (o programado)
"""
from django.utils import timezone

from hidro.models import ReporteHidro

CAMPOS_ORIGEN = (
    'dependencia', 'ticket', 'area_sistema', 'servicio',
    'fecha_emision', 'usuario_reporta', 'fecha_restriccion', 'fecha_reprogramacion',
)
SERVICIO_DEFAULT = ReporteHidro._meta.get_field('servicio').default


def _edificio(ubicacion):
    """Primer ancestro (o la propia ubicación) de tipo EDIFICIO; si no hay, la raíz."""
    visitados = set()
    actual = ubicacion
    while actual and actual.pk not in visitados:
        if actual.tipo == 'EDIFICIO':
            return actual
        visitados.add(actual.pk)
        actual = actual.padre
    return ubicacion.get_root() if ubicacion else None


def _nombre_usuario(user):
    if not user:
        return ''
    return user.get_full_name() or user.username


def _fecha_local(dt):
    return timezone.localtime(dt).date() if dt else None


def datos_desde_ticket(ticket):
    """Valores del reporte derivados de un SolicitudTicket (solo claves con valor)."""
    datos = {
        'ticket': ticket.folio or str(ticket.id_solicitud),
        'servicio': ticket.servicio or '',
        'fecha_emision': _fecha_local(ticket.fecha_solicitud),
        'usuario_reporta': ticket.solicitante or '',
    }
    institucion = getattr(ticket.enlace_solicitante, 'institucion', None) if ticket.enlace_solicitante_id else None
    if institucion:
        datos['dependencia'] = institucion.nombre
    elif ticket.ubicacion_id:
        edificio = _edificio(ticket.ubicacion)
        datos['dependencia'] = edificio.nombre if edificio else ''
    else:
        datos['dependencia'] = ticket.unidad or ''

    if ticket.ubicacion_id:
        datos['area_sistema'] = ticket.ubicacion.get_ruta_completa(' > ')
    else:
        datos['area_sistema'] = ticket.area or ''

    restriccion = _restriccion(ticket)
    if restriccion:
        datos['fecha_restriccion'] = restriccion.fecha_restriccion
        datos['fecha_reprogramacion'] = restriccion.fecha_reprogramacion
    return _limpiar(datos)


def _restriccion(ticket):
    from callcenter.models import RestriccionAcceso
    try:
        return ticket.restriccion_acceso
    except RestriccionAcceso.DoesNotExist:
        return None


def datos_desde_otnp(ot):
    """Valores del reporte derivados de una OrdenTrabajo No Programada."""
    datos = {
        'ticket': ot.codigo_de_orden or '',
        'fecha_emision': _fecha_local(ot.creado_en),
        'fecha_restriccion': ot.fecha_ejecucion or ot.inicio_programado,
        'fecha_reprogramacion': ot.fecha_finalizacion or ot.fin_programado,
    }
    if ot.ubicacion_id:
        edificio = _edificio(ot.ubicacion)
        datos['dependencia'] = edificio.nombre if edificio else ''
        datos['area_sistema'] = ot.ubicacion.get_ruta_completa(' > ')
    if ot.aviso_id and ot.aviso.solicitante_id:
        datos['usuario_reporta'] = _nombre_usuario(ot.aviso.solicitante)
    return _limpiar(datos)


def _limpiar(datos):
    """Quita vacíos y recorta los textos al largo máximo del campo del reporte."""
    limpio = {}
    for campo, valor in datos.items():
        if valor in (None, ''):
            continue
        if isinstance(valor, str):
            maximo = ReporteHidro._meta.get_field(campo).max_length
            valor = valor.strip()[:maximo] if maximo else valor.strip()
        limpio[campo] = valor
    return limpio


def datos_de_origen(ticket=None, otnp=None):
    """Combina ambos orígenes: el ticket manda; la OTNP completa lo que falte."""
    datos = {}
    if otnp is not None:
        datos.update(datos_desde_otnp(otnp))
    if ticket is not None:
        datos.update(datos_desde_ticket(ticket))
    return datos


def _esta_vacio(reporte, campo):
    valor = getattr(reporte, campo)
    if campo == 'servicio':
        return valor in (None, '', SERVICIO_DEFAULT)
    return valor in (None, '')


def autollenar_reporte(reporte, solo_vacios=True):
    """Copia al reporte los datos del ticket/OTNP vinculados. No guarda. Devuelve los campos tocados."""
    datos = datos_de_origen(
        ticket=reporte.ticket_vinculado if reporte.ticket_vinculado_id else None,
        otnp=reporte.otnp_vinculada if reporte.otnp_vinculada_id else None,
    )
    tocados = []
    for campo, valor in datos.items():
        if not solo_vacios or _esta_vacio(reporte, campo):
            setattr(reporte, campo, valor)
            tocados.append(campo)
    return tocados
