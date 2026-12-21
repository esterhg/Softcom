from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden

from core.middleware import es_contratista

GRUPO_CONTRATISTA = 'Contratista'
GRUPO_SUPERVISOR_HIDRO = 'Supervisor Hidro'


def puede_usar_app_hidro(user):
    """Contratistas y superusuarios (este último, para pruebas) usan el formulario de /app/."""
    return user.is_authenticated and (user.is_superuser or es_contratista(user))


def puede_ver_pdf(user, reporte):
    """Staff con permiso de ver el reporte, o la contratista que lo creó."""
    if not user.is_authenticated:
        return False
    if user.is_superuser or (user.is_staff and user.has_perm('hidro.view_reportehidro')):
        return True
    return reporte.creado_por_id == user.pk


def contratista_required(view):
    @wraps(view)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if not puede_usar_app_hidro(request.user):
            return HttpResponseForbidden('No tienes acceso al Reporte de ICCE.')
        return view(request, *args, **kwargs)
    return _wrapped
