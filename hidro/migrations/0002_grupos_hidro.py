"""
Migración de datos: crea los grupos del Reporte Hidro.

- Contratista: sin permisos de admin; solo usa /app/ (Reporte de ICCE).
- Supervisor Hidro: ver/agregar/cambiar Reportes Hidro y sus fotos en el admin
  (el usuario también necesita is_staff).
"""
from django.contrib.auth.management import create_permissions
from django.db import migrations

GRUPO_CONTRATISTA = 'Contratista'
GRUPO_SUPERVISOR = 'Supervisor Hidro'
MODELOS = ('reportehidro', 'fotoreportehidro')
ACCIONES = ('view', 'add', 'change')


def crear_grupos(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')

    # Los permisos se crean normalmente en post_migrate; aquí se fuerzan para poder asignarlos.
    from django.apps import apps as apps_reales
    create_permissions(apps_reales.get_app_config('hidro'), apps=apps, verbosity=0)

    Group.objects.get_or_create(name=GRUPO_CONTRATISTA)
    supervisor, _ = Group.objects.get_or_create(name=GRUPO_SUPERVISOR)
    codenames = [f'{a}_{m}' for a in ACCIONES for m in MODELOS]
    supervisor.permissions.add(*Permission.objects.filter(
        content_type__app_label='hidro', codename__in=codenames,
    ))


def borrar_grupos(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Group.objects.filter(name__in=[GRUPO_CONTRATISTA, GRUPO_SUPERVISOR]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('hidro', '0001_initial'),
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.RunPython(crear_grupos, borrar_grupos),
    ]
