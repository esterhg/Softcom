from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from .models import FotoReporteHidro, ReporteHidro
from .selectors.reportes import materiales_hidrosanitarios
from .services.origen import autollenar_reporte

BADGES = {
    'pendiente': ('#fef3c7', '#92400e'),
    'en_revision': ('#eff6ff', '#1d4ed8'),
    'completado': ('#dcfce7', '#166534'),
}


class FotoReporteHidroInline(admin.TabularInline):
    model = FotoReporteHidro
    extra = 0
    max_num = 4
    fields = ('numero', 'imagen')
    verbose_name = "Foto"
    verbose_name_plural = "Anexos fotográficos"


@admin.register(ReporteHidro)
class ReporteHidroAdmin(admin.ModelAdmin):
    list_display = (
        'codigo', 'ticket', 'dependencia', 'tipo_accesorio', 'tamano',
        'reportado_por_display', 'creado_en', 'estado_coloreado', 'enlace_pdf',
    )
    list_filter = ('estado', 'creado_en', 'fluido')
    search_fields = (
        'codigo', 'ticket', 'dependencia', 'area_sistema',
        'tipo_accesorio', 'descripcion', 'creado_por__username', 'creado_por__first_name',
    )
    date_hierarchy = 'creado_en'
    list_select_related = ('creado_por',)
    inlines = [FotoReporteHidroInline]
    readonly_fields = ('codigo', 'creado_por', 'creado_en', 'horas_restriccion_display', 'enlace_pdf')

    fieldsets = (
        ('Control', {
            'fields': ('codigo', 'estado', 'creado_por', 'creado_en', 'enlace_pdf'),
        }),
        ('Sección 1 · Datos generales (supervisor)', {
            'description': (
                'Vincula un ticket o una OTNP (solo uno de los dos): los campos de las secciones 1 y 4 '
                'se llenan con su información. Puedes corregirlos antes de guardar.'
            ),
            'fields': (
                ('ticket_vinculado', 'otnp_vinculada'),
                ('dependencia', 'ticket'),
                ('area_sistema', 'servicio'),
                'fecha_emision',
            ),
        }),
        ('Sección 2 · Accesorio (contratista)', {
            'fields': (
                'accesorios_inventario', 'tipo_accesorio',
                ('cedula', 'tamano'), ('marca', 'material'), 'fluido',
            ),
        }),
        ('Sección 3 · Diagnóstico de la falla (contratista)', {
            'fields': (
                'falla_corrosion', 'falla_fisura',
                'falla_empaque', 'falla_desgaste',
                'descripcion',
            ),
        }),
        ('Sección 4 · Tiempos y restricción (supervisor)', {
            'fields': (
                'usuario_reporta',
                ('fecha_restriccion', 'fecha_reprogramacion'),
                'horas_restriccion_display',
            ),
        }),
    )

    filter_horizontal = ('accesorios_inventario',)
    autocomplete_fields = ('ticket_vinculado', 'otnp_vinculada')

    class Media:
        js = ('hidro/js/admin_autollenado.js',)

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        url = reverse('hidro:admin_datos_origen')
        for nombre in ('ticket_vinculado', 'otnp_vinculada'):
            campo = form.base_fields.get(nombre)
            if campo is not None:
                widget = getattr(campo.widget, 'widget', campo.widget)
                widget.attrs['data-autollenado-url'] = url
        return form

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == 'accesorios_inventario':
            kwargs['queryset'] = materiales_hidrosanitarios()
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    @admin.display(description='Estado', ordering='estado')
    def estado_coloreado(self, obj):
        fondo, texto = BADGES.get(obj.estado, ('#f1f5f9', '#475569'))
        return format_html(
            '<span style="background:{};color:{};padding:2px 8px;border-radius:3px;'
            'font-size:11px;font-weight:700;white-space:nowrap;">{}</span>',
            fondo, texto, obj.get_estado_display(),
        )

    @admin.display(description='Reportado por')
    def reportado_por_display(self, obj):
        return obj.reportado_por_display

    @admin.display(description='Horas de restricción')
    def horas_restriccion_display(self, obj):
        horas = obj.horas_restriccion
        return f'{horas} horas' if horas is not None else 'Se calcula con las fechas guardadas'

    @admin.display(description='PDF')
    def enlace_pdf(self, obj):
        if not obj.pk:
            return '—'
        return format_html(
            '<a href="{}" target="_blank" rel="noopener" class="button" '
            'style="background:#0070f2;color:#fff;padding:4px 10px;border-radius:4px;">'
            'Generar PDF</a>',
            reverse('hidro:pdf', args=[obj.pk]),
        )

    def save_model(self, request, obj, form, change):
        if not change and not obj.creado_por_id:
            obj.creado_por = request.user
        # Respaldo si el navegador no ejecutó el autollenado: completa solo los campos vacíos.
        if {'ticket_vinculado', 'otnp_vinculada'} & set(form.changed_data):
            autollenar_reporte(obj, solo_vacios=True)
        super().save_model(request, obj, form, change)
