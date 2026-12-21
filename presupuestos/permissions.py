"""
Permisos de la app Presupuestos.

Centraliza quién puede aprobar las solicitudes de alta que nacen en una
requisición: proveedores (Procura) y materiales (Almacén / Supervisor de Almacén).
"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden

from inventarios.permissions import GRUPO_SUPERVISOR_ALMACEN

# En producción existen ambas variantes de mayúsculas del grupo Procura.
GRUPOS_PROCURA = ('Procura', 'PROCURA')
GRUPOS_ALMACEN = (GRUPO_SUPERVISOR_ALMACEN, 'Almacenes')


def _en_grupos(user, nombres, permitir_superusuario=True):
    if not user.is_authenticated:
        return False
    if permitir_superusuario and user.is_superuser:
        return True
    return user.groups.filter(name__in=nombres).exists()


def puede_aprobar_proveedores(user):
    """Solo el grupo Procura aprueba altas de proveedor (ni el superusuario sin el grupo)."""
    return _en_grupos(user, GRUPOS_PROCURA, permitir_superusuario=False)


def puede_aprobar_materiales(user):
    """Almacén / Supervisor de Almacén (o superusuario) aprueba altas de material."""
    return _en_grupos(user, GRUPOS_ALMACEN)


def puede_gestionar_proveedores(user):
    """Crear, editar y eliminar proveedores: solo el grupo Procura."""
    return _en_grupos(user, GRUPOS_PROCURA, permitir_superusuario=False)


PERM_APROBAR_COMO_RICARDO = 'aprobar_como_ricardo'
USERNAME_APROBADOR_SUPLENTE = 'ester.hernandez'


def puede_aprobar_como_ricardo(user):
    """
    Aprobar requisiciones como Ricardo Zerrate.

    Solo cuenta el permiso asignado directamente al usuario: no se hereda por
    grupo ni por ser superusuario, para que haya un único titular.
    """
    if not user.is_authenticated or not user.is_active:
        return False
    return user.user_permissions.filter(
        content_type__app_label='presupuestos',
        codename=PERM_APROBAR_COMO_RICARDO,
    ).exists()


def _requerir(regla, mensaje):
    """Decorador: login + cumplir ``regla``; sin permiso responde 403."""
    def decorador(view):
        @wraps(view)
        @login_required
        def _wrapped(request, *args, **kwargs):
            if not regla(request.user):
                return HttpResponseForbidden(mensaje)
            return view(request, *args, **kwargs)
        return _wrapped
    return decorador


# Tablas separadas: cada grupo solo accede a la suya.
procura_required = _requerir(
    puede_aprobar_proveedores, "Solo Procura puede ver las solicitudes de alta de proveedor.")
almacen_altas_required = _requerir(
    puede_aprobar_materiales, "Solo Almacén puede ver las solicitudes de alta de material.")


aprobar_como_ricardo_required = _requerir(
    puede_aprobar_como_ricardo, "No tienes permiso para aprobar requisiciones como Ricardo Zerrate.")


def puede_ver_dashboard_tv(request, config):
    """Pantalla de presupuesto: usuario staff con sesión, o enlace con el token correcto."""
    import hmac
    user = request.user
    if user.is_authenticated and user.is_staff:
        return True
    token = request.GET.get('t', '')
    return bool(token) and hmac.compare_digest(token, config.token)
