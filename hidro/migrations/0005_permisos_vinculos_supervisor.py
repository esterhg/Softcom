"""
Migración de datos: el grupo Supervisor Hidro necesita «ver» tickets y órdenes de trabajo
para usar los buscadores (autocomplete) de Ticket vinculado y OTNP vinculada en el admin.
"""
from django.db import migrations

GRUPO_SUPERVISOR = 'Supervisor Hidro'
PERMISOS = (
    ('callcenter', 'view_solicitudticket'),
    ('mantenimiento', 'view_ordentrabajo'),
)


def agregar(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    grupo = Group.objects.filter(name=GRUPO_SUPERVISOR).first()
    if grupo is None:
        return
    for app_label, codename in PERMISOS:
        perm = Permission.objects.filter(content_type__app_label=app_label, codename=codename).first()
        if perm:
            grupo.permissions.add(perm)


def quitar(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    grupo = Group.objects.filter(name=GRUPO_SUPERVISOR).first()
    if grupo is None:
        return
    for app_label, codename in PERMISOS:
        perm = Permission.objects.filter(content_type__app_label=app_label, codename=codename).first()
        if perm:
            grupo.permissions.remove(perm)


class Migration(migrations.Migration):

    dependencies = [
        ('hidro', '0004_vincular_ticket_otnp'),
    ]

    operations = [
        migrations.RunPython(agregar, quitar),
    ]
