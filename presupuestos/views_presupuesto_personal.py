from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse

from presupuestos.models import SolicitudPago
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
