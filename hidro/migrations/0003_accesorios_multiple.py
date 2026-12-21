from django.db import migrations, models


def copiar_fk_a_m2m(apps, schema_editor):
    """Conserva el accesorio único anterior como primer elemento de la nueva lista."""
    Reporte = apps.get_model('hidro', 'ReporteHidro')
    for r in Reporte.objects.exclude(accesorio_inventario__isnull=True):
        r.accesorios_inventario.add(r.accesorio_inventario_id)


def copiar_m2m_a_fk(apps, schema_editor):
    Reporte = apps.get_model('hidro', 'ReporteHidro')
    for r in Reporte.objects.all():
        primero = r.accesorios_inventario.first()
        if primero:
            r.accesorio_inventario_id = primero.pk
            r.save(update_fields=['accesorio_inventario'])


class Migration(migrations.Migration):

    dependencies = [
        ('hidro', '0002_grupos_hidro'),
        ('inventarios', '0047_crear_grupo_supervisor_almacen'),
    ]

    operations = [
        migrations.AddField(
            model_name='reportehidro',
            name='accesorios_inventario',
            field=models.ManyToManyField(blank=True, help_text='Materiales de la categoría hidrosanitaria. Puede ser más de uno.', related_name='reportes_hidro_multi', to='inventarios.material', verbose_name='Accesorios (inventario de bodega)'),
        ),
        migrations.RunPython(copiar_fk_a_m2m, copiar_m2m_a_fk),
        migrations.RemoveField(
            model_name='reportehidro',
            name='accesorio_inventario',
        ),
        migrations.AlterField(
            model_name='reportehidro',
            name='accesorios_inventario',
            field=models.ManyToManyField(blank=True, help_text='Materiales de la categoría hidrosanitaria. Puede ser más de uno.', related_name='reportes_hidro', to='inventarios.material', verbose_name='Accesorios (inventario de bodega)'),
        ),
        migrations.AlterField(
            model_name='reportehidro',
            name='tamano',
            field=models.CharField(max_length=40, verbose_name='Tamaño / Diámetro (pulgadas)'),
        ),
        migrations.AlterField(
            model_name='reportehidro',
            name='tipo_accesorio',
            field=models.CharField(help_text='Nombres de los accesorios elegidos, más el texto escrito en «Otros».', max_length=500, verbose_name='Tipo de accesorio'),
        ),
    ]
