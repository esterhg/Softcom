import datetime
import logging
from urllib.parse import urlencode

from botocore.exceptions import BotoCoreError, ClientError
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import formats, timezone
from django.views.decorators.http import require_POST

from .forms import FotosReporteForm, ReporteContratistaForm
from .permissions import contratista_required, puede_ver_pdf
from .selectors.reportes import (
    otnp_para_autollenado, reporte_con_fotos, reportes_de_usuario, ticket_para_autollenado,
)
from .services.origen import datos_de_origen
from .services.pdf import generar_pdf_reporte
from .services.reportes import eliminar_foto, guardar_fotos, registrar_reporte_contratista

logger = logging.getLogger(__name__)

# Fallos del almacenamiento de archivos (MinIO/S3 caído o inalcanzable).
ERRORES_ALMACENAMIENTO = (BotoCoreError, ClientError, OSError)
MENSAJE_FOTOS_NO_GUARDADAS = (
    'No se pudieron guardar las fotos: el servidor de archivos no responde. '
    'Intenta de nuevo en unos minutos o envía el reporte sin fotos y agrégalas después.'
)


@contratista_required
def app_lista(request):
    """Lista de reportes de la contratista."""
    return render(request, 'hidro/app_lista.html', {
        'reportes': reportes_de_usuario(request.user)[:100],
    })


@contratista_required
def app_crear(request):
    if request.method == 'POST':
        form = ReporteContratistaForm(request.POST)
        fotos = FotosReporteForm(request.POST, request.FILES)
        if form.is_valid() and fotos.is_valid():
            try:
                reporte = registrar_reporte_contratista(form, request.user, fotos.archivos())
            except ERRORES_ALMACENAMIENTO:
                # La transacción del service revierte el reporte; no queda nada a medias.
                logger.exception('No se pudieron guardar las fotos del reporte hidro')
                form.add_error(None, MENSAJE_FOTOS_NO_GUARDADAS)
            else:
                # PRG: vuelve al inicio de /app/; el aviso lo muestra hidro/includes/toast_enviado.html.
                destino = reverse('core:mobile_dashboard')
                return redirect(f'{destino}?{urlencode({"reporte_hidro": reporte.codigo})}')
    else:
        form = ReporteContratistaForm()
        fotos = FotosReporteForm()
    return render(request, 'hidro/app_crear.html', {
        'form': form, 'slots': fotos.slots(), 'checks': form.checks_falla,
    })


@contratista_required
def app_detalle(request, pk):
    reporte = reportes_de_usuario(request.user).filter(pk=pk).first()
    if reporte is None:
        raise Http404
    fotos_actuales = {f.numero: f for f in reporte.fotos.all()}
    return render(request, 'hidro/app_detalle.html', {
        'r': reporte,
        'slots': FotosReporteForm().slots(fotos_actuales),
        'fotos_actuales': fotos_actuales,
    })


@contratista_required
@require_POST
def app_fotos(request, pk):
    """Agrega o reemplaza fotos de un reporte propio que aún no está completado."""
    reporte = reportes_de_usuario(request.user).filter(pk=pk).first()
    if reporte is None:
        raise Http404
    if reporte.estado == 'completado':
        messages.warning(request, 'El reporte ya está completado; no se pueden cambiar las fotos.')
        return redirect('hidro:app_detalle', pk=pk)
    fotos = FotosReporteForm(request.POST, request.FILES)
    if fotos.is_valid() and fotos.archivos():
        try:
            guardar_fotos(reporte, fotos.archivos())
        except ERRORES_ALMACENAMIENTO:
            logger.exception('No se pudieron guardar las fotos del reporte hidro %s', pk)
            messages.error(request, MENSAJE_FOTOS_NO_GUARDADAS)
        else:
            messages.success(request, 'Fotos guardadas.')
    else:
        errores = ' '.join(e for lista in fotos.errors.values() for e in lista)
        messages.error(request, errores or 'Selecciona al menos una foto.')
    return redirect('hidro:app_detalle', pk=pk)


@contratista_required
@require_POST
def app_foto_eliminar(request, pk, numero):
    """Elimina la foto de una posición de un reporte propio que aún no está completado."""
    reporte = reportes_de_usuario(request.user).filter(pk=pk).first()
    if reporte is None:
        raise Http404
    if reporte.estado == 'completado':
        messages.warning(request, 'El reporte ya está completado; no se pueden cambiar las fotos.')
    elif eliminar_foto(reporte, numero):
        messages.success(request, f'Foto {numero} eliminada. Puedes agregar otra.')
    else:
        messages.info(request, 'Esa posición ya no tenía foto.')
    return redirect('hidro:app_detalle', pk=pk)

@login_required
def admin_datos_origen(request):
    """JSON para el admin: valores de las secciones 1 y 4 desde ?ticket=<id> y/o ?otnp=<id>."""
    if not (request.user.is_staff and request.user.has_perm('hidro.change_reportehidro')):
        return JsonResponse({'error': 'Sin permiso.'}, status=403)
    ticket_id = request.GET.get('ticket', '')
    otnp_id = request.GET.get('otnp', '')
    if ticket_id and otnp_id:
        return JsonResponse({'error': 'Elige un ticket o una OTNP, no ambos.'}, status=400)
    ticket = ticket_para_autollenado(int(ticket_id)) if ticket_id.isdigit() else None
    otnp = otnp_para_autollenado(int(otnp_id)) if otnp_id.isdigit() else None
    datos = datos_de_origen(ticket=ticket, otnp=otnp)

    # Formato que esperan los widgets del admin (fecha y fecha/hora divididos).
    campos = {}
    for campo, valor in datos.items():
        if isinstance(valor, datetime.datetime):
            local = timezone.localtime(valor)
            campos[f'{campo}_0'] = formats.localize_input(local.date())
            campos[f'{campo}_1'] = formats.localize_input(local.time().replace(microsecond=0))
        elif isinstance(valor, datetime.date):
            campos[campo] = formats.localize_input(valor)
        else:
            campos[campo] = valor
    return JsonResponse({'campos': campos})


@login_required
def pdf_reporte(request, pk):
    """Genera el PDF al vuelo; no se guarda en ningún storage."""
    reporte = reporte_con_fotos(pk)
    if reporte is None:
        raise Http404
    if not puede_ver_pdf(request.user, reporte):
        return HttpResponseForbidden('No tienes permiso para ver este reporte.')
    try:
        contenido = generar_pdf_reporte(reporte)
    except Exception:
        logger.exception('Error generando PDF del reporte hidro %s', pk)
        messages.error(request, 'No se pudo generar el PDF. Intenta de nuevo.')
        if request.user.has_perm('hidro.change_reportehidro'):
            return redirect('admin:hidro_reportehidro_change', pk)
        return redirect('hidro:app_lista')
    respuesta = HttpResponse(contenido, content_type='application/pdf')
    respuesta['Content-Disposition'] = f'inline; filename="Reporte_Hidro_{reporte.codigo}.pdf"'
    return respuesta
