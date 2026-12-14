from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache

from presupuestos.models import ConfigDashboardPresupuesto, SolicitudPago
from .permissions import puede_ver_dashboard_tv
from .selectors import presupuesto_personal as sel
from .services import presupuesto_personal as svc


@login_required
@staff_member_required
def dashboard_presupuesto_personal(request):
    """Presupuesto por persona a partir de la tabla de pago (solicitud) elegida."""
    if request.method == 'POST':
        solicitud_id = request.POST.get('solicitud', '')
        try:
            if request.POST.get('accion') == 'tasa':
                tasa = svc.guardar_tasa(solicitud_id, request.POST.get('tasa'))
                messages.success(request, f'Tasa guardada: {tasa:,.4f}' if tasa else 'Tasa eliminada')
            else:
                monto = svc.guardar_limite(solicitud_id, request.POST.get('monto_limite'))
                messages.success(request, f'Límite guardado: {monto:,.2f}' if monto else 'Límite eliminado')
        except (ValueError, SolicitudPago.DoesNotExist) as exc:
            messages.error(request, str(exc) or 'Registro no encontrado.')
        return redirect(f"{reverse('presupuestos:dashboard_presupuesto_personal')}?solicitud={solicitud_id}")

    solicitudes = list(sel.listar_solicitudes())
    elegida = None
    sid = request.GET.get('solicitud', '')
    if sid.isdigit():
        elegida = next((s for s in solicitudes if s.pk == int(sid)), None)

    data = {'personas': [], 'total_general': 0, 'total_requisiciones': 0}
    if elegida:
        data = svc.construir_dashboard(elegida)
    context = {
        **data,
        'solicitudes': solicitudes,
        'solicitud': elegida,
        'title': 'Presupuesto por Persona',
    }
    return render(request, 'presupuestos/solicitudes_pago/presupuesto_personal.html', context)


# ---------------------------------------------------------------------------
# Dashboard para pantalla / TV (acceso por token) y su configuración
# ---------------------------------------------------------------------------
@never_cache
def dashboard_presupuesto_tv(request):
    """Pantalla pública con carrusel. Requiere sesión staff o ?t=<token>."""
    config = ConfigDashboardPresupuesto.get_active()
    if not puede_ver_dashboard_tv(request, config):
        return HttpResponseForbidden('Enlace no válido.')
    api = reverse('presupuestos:dashboard_presupuesto_tv_api')
    if request.GET.get('t'):
        api += f"?t={request.GET['t']}"
    return render(request, 'presupuestos/solicitudes_pago/presupuesto_tv.html',
                  {'config': config, 'api_url': api})


@never_cache
def dashboard_presupuesto_tv_api(request):
    """JSON que consulta la pantalla cada N segundos."""
    config = ConfigDashboardPresupuesto.get_active()
    if not puede_ver_dashboard_tv(request, config):
        return JsonResponse({'error': 'Enlace no válido.'}, status=403)
    return JsonResponse(svc.datos_tv(config))


@login_required
@staff_member_required
def dashboard_presupuesto_config(request):
    """Configuración del dashboard de pantalla: tabla, límite, dólar y diapositivas."""
    config = ConfigDashboardPresupuesto.get_active()
    if request.method == 'POST':
        try:
            if request.POST.get('accion') == 'regenerar_token':
                svc.regenerar_token(config)
                messages.success(request, 'Enlace público regenerado. El anterior ya no funciona.')
            else:
                svc.guardar_config(config, request.POST)
                messages.success(request, 'Configuración del dashboard guardada correctamente.')
        except (ValueError, SolicitudPago.DoesNotExist) as exc:
            messages.error(request, str(exc) or 'Tabla de pagos no encontrada.')
        return redirect('presupuestos:dashboard_presupuesto_config')

    solicitud = svc.solicitud_de_config(config)
    url_tv = request.build_absolute_uri(reverse('presupuestos:dashboard_presupuesto_tv')) + f'?t={config.token}'
    context = {
        'config': config,
        'solicitudes': list(sel.listar_solicitudes()[:100]),
        'solicitud': solicitud,
        'url_tv': url_tv,
        'title': 'Configuración del Dashboard de Presupuesto',
    }
    return render(request, 'presupuestos/solicitudes_pago/presupuesto_tv_config.html', context)
