import logging

from django.db import transaction

from hidro.models import FotoReporteHidro

logger = logging.getLogger(__name__)


def guardar_fotos(reporte, archivos):
    """Guarda o reemplaza las fotos por posición. `archivos` es {numero: archivo}."""
    for numero, archivo in archivos.items():
        foto = FotoReporteHidro.objects.filter(reporte=reporte, numero=numero).first()
        if foto:
            # Primero se sube la nueva; la anterior se borra solo si la subida salió bien.
            storage, nombre_anterior = foto.imagen.storage, foto.imagen.name
            foto.imagen = archivo
            foto.save()
            if nombre_anterior and nombre_anterior != foto.imagen.name:
                try:
                    storage.delete(nombre_anterior)
                except Exception:
                    logger.exception('No se pudo borrar la foto anterior %s', nombre_anterior)
        else:
            FotoReporteHidro.objects.create(reporte=reporte, numero=numero, imagen=archivo)


def eliminar_foto(reporte, numero):
    """Borra la foto de una posición (registro y archivo). Devuelve False si no existía."""
    foto = FotoReporteHidro.objects.filter(reporte=reporte, numero=numero).first()
    if foto is None:
        return False
    archivo = foto.imagen
    foto.delete()
    try:
        archivo.delete(save=False)
    except Exception:
        # El registro ya no existe; si el almacenamiento falla queda un archivo huérfano, no un dato roto.
        logger.exception('No se pudo borrar el archivo de la foto %s del reporte %s', numero, reporte.pk)
    return True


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
