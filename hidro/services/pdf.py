"""Generación del PDF del Reporte Hidro. Se arma en memoria y no se guarda en ningún storage."""
import base64
import io
import logging
import os

from django.conf import settings
from django.template.loader import render_to_string

from hidro.models import FotoReporteHidro

logger = logging.getLogger(__name__)

LOGO_PATH = os.path.join(settings.BASE_DIR, 'activos', 'static', 'activos', 'img', 'logo_operadora_cc.png')
FOTO_MAX_PX = 1000


def _logo_data_uri():
    if not os.path.exists(LOGO_PATH):
        return ''
    with open(LOGO_PATH, 'rb') as f:
        return 'data:image/png;base64,' + base64.b64encode(f.read()).decode()


def _foto_data_uri(foto):
    """Foto reducida a JPEG en base64. Devuelve '' si no se puede leer."""
    from PIL import Image, ImageOps
    try:
        with foto.imagen.open('rb') as f:
            img = Image.open(f)
            img = ImageOps.exif_transpose(img).convert('RGB')
            img.thumbnail((FOTO_MAX_PX, FOTO_MAX_PX))
            buf = io.BytesIO()
            img.save(buf, format='JPEG', quality=80)
        return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        logger.exception('No se pudo leer la foto %s del reporte hidro', foto.pk)
        return ''


def _anexos(reporte):
    por_numero = {}
    if reporte.pk:
        por_numero = {f.numero: f for f in reporte.fotos.all()}
    anexos = []
    for numero, titulo in FotoReporteHidro.NUMERO_CHOICES:
        foto = por_numero.get(numero)
        anexos.append({'titulo': titulo, 'src': _foto_data_uri(foto) if foto else ''})
    return anexos


def generar_pdf_reporte(reporte):
    """Devuelve los bytes del PDF del reporte."""
    from xhtml2pdf import pisa

    html = render_to_string('hidro/reporte_pdf.html', {
        'r': reporte,
        'logo': _logo_data_uri(),
        'anexos': _anexos(reporte),
    })
    buffer = io.BytesIO()
    resultado = pisa.CreatePDF(html, dest=buffer, encoding='utf-8')
    if resultado.err:
        raise RuntimeError('xhtml2pdf no pudo generar el PDF del reporte.')
    return buffer.getvalue()
