"""Consultas de lectura para el dashboard de presupuesto por persona."""
from presupuestos.models import ItemSolicitudPago, SolicitudPago

# Estatus que no cuentan como dinero pedido.
ESTATUS_EXCLUIDOS = ('RECHAZADO', 'POSPUESTO')


def listar_solicitudes():
    """Tablas de pago (solicitudes) disponibles para elegir, más recientes primero."""
    return SolicitudPago.objects.order_by('-fecha_solicitud', '-pk')


def items_pago_de_solicitud(solicitud_id):
    """Ítems de una tabla de pago, sin rechazados ni pospuestos."""
    return (
        ItemSolicitudPago.objects
        .filter(solicitud_id=solicitud_id)
        .exclude(estatus__in=ESTATUS_EXCLUIDOS)
        .select_related('solicitud', 'requisicion', 'requisicion__usuario_solicitante',
                        'requisicion__proveedor', 'requisicion__moneda_req',
                        'requisicion__partida__presupuesto_anual__moneda')
        .order_by('requisicion__cr8ca_requisicion', 'pk')
    )


def fotos_por_usuario(user_ids):
    """{user_id: url_foto} tomado de la ficha de personal (TecnicoPuesto.foto)."""
    from mantenimiento.models import TecnicoPuesto
    fotos = {}
    qs = (TecnicoPuesto.objects.filter(user_id__in=list(user_ids), foto__isnull=False)
          .exclude(foto=''))
    for tp in qs:
        fotos[tp.user_id] = tp.foto.url
    return fotos
