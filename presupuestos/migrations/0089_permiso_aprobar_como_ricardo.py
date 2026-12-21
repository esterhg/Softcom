from django.db import migrations


def asignar_a_ester(apps, schema_editor):
    """Crea el permiso (si aún no existe) y se lo asigna solo a ester.hernandez."""
    ContentType = apps.get_model('contenttypes', 'ContentType')
    Permission = apps.get_model('auth', 'Permission')
    User = apps.get_model('auth', 'User')

    ct, _ = ContentType.objects.get_or_create(app_label='presupuestos', model='requisicion')
    perm, _ = Permission.objects.get_or_create(
        content_type=ct,
        codename='aprobar_como_ricardo',
        defaults={'name': 'Puede aprobar requisiciones en lugar de Ricardo Zerrate (un solo titular)'},
    )
    # Garantiza un único titular.
    for u in User.objects.filter(user_permissions=perm):
        u.user_permissions.remove(perm)
    ester = User.objects.filter(username='ester.hernandez').first()
    if ester:
        ester.user_permissions.add(perm)


class Migration(migrations.Migration):

    dependencies = [
        ('presupuestos', '0088_config_dashboard_presupuesto'),
        ('auth', '0012_alter_user_first_name_max_length'),
        ('contenttypes', '0002_remove_content_type_name'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='requisicion',
            options={
                'ordering': ['-createdon'],
                'permissions': [(
                    'aprobar_como_ricardo',
                    'Puede aprobar requisiciones en lugar de Ricardo Zerrate (un solo titular)',
                )],
                'verbose_name': 'Requisición',
                'verbose_name_plural': 'Requisiciones',
            },
        ),
        migrations.RunPython(asignar_a_ester, migrations.RunPython.noop),
    ]
