from inventarios.models import CategoriaMaterial, Material

from hidro.models import ReporteHidro

CATEGORIA_HIDRO_CLAVE = 'hidrosanit'


def reportes_de_usuario(user):
    """Reportes creados por el usuario (cada contratista solo ve los suyos)."""
    return ReporteHidro.objects.filter(creado_por=user).select_related('creado_por')


def ticket_para_autollenado(pk):
    from callcenter.models import SolicitudTicket
    return (SolicitudTicket.objects
            .select_related('ubicacion', 'enlace_solicitante__institucion')
            .filter(pk=pk).first())


def otnp_para_autollenado(pk):
    from mantenimiento.models import OrdenTrabajo
    return (OrdenTrabajo.objects
            .select_related('ubicacion', 'aviso__solicitante')
            .filter(pk=pk, tipo='NO_PROGRAMADA').first())


def reporte_con_fotos(pk):
    """Reporte con sus relaciones listas para detalle o PDF."""
    return (ReporteHidro.objects.select_related('creado_por')
            .prefetch_related('fotos').filter(pk=pk).first())


def categorias_hidrosanitarias_ids():
    """IDs de las categorías de material cuyo nombre contiene 'hidrosanit' y todas sus subcategorías."""
    ids = set(CategoriaMaterial.objects
              .filter(nombre__icontains=CATEGORIA_HIDRO_CLAVE).values_list('pk', flat=True))
    pendientes = set(ids)
    while pendientes:
        hijos = set(CategoriaMaterial.objects.filter(padre_id__in=pendientes)
                    .values_list('pk', flat=True)) - ids
        ids |= hijos
        pendientes = hijos
    return ids


def materiales_hidrosanitarios():
    """Materiales de bodega de la categoría hidrosanitaria, ordenados por nombre."""
    return (Material.objects.filter(categoria_id__in=categorias_hidrosanitarias_ids())
            .order_by('nombre'))
