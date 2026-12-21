from django.db import transaction

from hidro.models import FotoReporteHidro


def guardar_fotos(reporte, archivos):
    """Guarda o reemplaza las fotos por posición. `archivos` es {numero: archivo}."""
    for numero, archivo in archivos.items():
        foto = FotoReporteHidro.objects.filter(reporte=reporte, numero=numero).first()
        if foto:
            foto.imagen.delete(save=False)
            foto.imagen = archivo
            foto.save()
        else:
            FotoReporteHidro.objects.create(reporte=reporte, numero=numero, imagen=archivo)


@transaction.atomic
def registrar_reporte_contratista(form, usuario, archivos=None):
    """Crea el reporte con los datos de la contratista (secciones 2 y 3) y sus fotos."""
    reporte = form.save(commit=False)
    reporte.creado_por = usuario
    reporte.estado = 'pendiente'
    reporte.save()
    form.save_m2m()
    if archivos:
        guardar_fotos(reporte, archivos)
    return reporte
