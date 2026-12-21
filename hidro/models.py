from django.contrib.auth.models import User
from django.db import IntegrityError, models, transaction
from django.utils import timezone


class ReporteHidro(models.Model):
    """
    Reporte de falla / fuga en accesorio de tubería.

    - Secciones 2 y 3: las llena la contratista desde /app/ (Reporte de ICCE).
    - Secciones 1 y 4 y anexos fotográficos: las llena el supervisor en el admin.
    """
    ESTADO_CHOICES = [
        ('pendiente', 'Pendiente de supervisor'),
        ('en_revision', 'En revisión'),
        ('completado', 'Completado'),
    ]
    CODIGO_PREFIJO = 'RH-'

    codigo = models.CharField(
        max_length=20, unique=True, null=True, blank=True, db_index=True,
        verbose_name="Correlativo",
    )
    estado = models.CharField(max_length=15, choices=ESTADO_CHOICES, default='pendiente', db_index=True)

    # ── Sección 2: especificaciones técnicas del accesorio (contratista) ──
    accesorios_inventario = models.ManyToManyField(
        'inventarios.Material', blank=True,
        related_name='reportes_hidro', verbose_name="Accesorios (inventario de bodega)",
        help_text="Materiales de la categoría hidrosanitaria. Puede ser más de uno.",
    )
    tipo_accesorio = models.CharField(
        max_length=500, verbose_name="Tipo de accesorio",
        help_text="Nombres de los accesorios elegidos, más el texto escrito en «Otros».",
    )
    cedula = models.CharField(max_length=30, blank=True, verbose_name="Cédula / Schedule (SCH)")
    tamano = models.CharField(max_length=40, verbose_name="Tamaño / Diámetro (pulgadas)")
    marca = models.CharField(max_length=80, blank=True, verbose_name="Marca / Fabricante")
    material = models.CharField(max_length=60, verbose_name="Material")
    fluido = models.CharField(max_length=60, verbose_name="Fluido conductor")

    # ── Sección 3: diagnóstico y descripción de la falla (contratista) ──
    falla_corrosion = models.BooleanField(default=False, verbose_name="Corrosión / Picadura")
    falla_fisura = models.BooleanField(default=False, verbose_name="Fisura / Grieta")
    falla_empaque = models.BooleanField(default=False, verbose_name="Empaque / Junta Fuga")
    falla_desgaste = models.BooleanField(default=False, verbose_name="Desgaste Rosca / Soldadura")
    descripcion = models.TextField(verbose_name="Descripción de la incidencia y fuga")

    # ── Origen: ticket o OTNP (supervisor). Al elegirlo se autollenan las secciones 1 y 4. ──
    ticket_vinculado = models.ForeignKey(
        'callcenter.SolicitudTicket', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reportes_hidro', verbose_name="Ticket vinculado",
    )
    otnp_vinculada = models.ForeignKey(
        'mantenimiento.OrdenTrabajo', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reportes_hidro', verbose_name="OTNP vinculada",
        limit_choices_to={'tipo': 'NO_PROGRAMADA'},
    )

    # ── Sección 1: datos generales de ubicación y control (supervisor) ──
    dependencia = models.CharField(max_length=150, blank=True, verbose_name="Dependencia / Edificio")
    folio = models.CharField(max_length=40, blank=True, verbose_name="Folio", help_text="Ej: RA-TUB-00000")
    ticket = models.CharField(max_length=40, blank=True, verbose_name="N.º ticket / reporte")
    area_sistema = models.CharField(max_length=150, blank=True, verbose_name="Área / Sistema")
    servicio = models.CharField(
        max_length=150, blank=True, default="Mantenimiento de Instalaciones", verbose_name="Servicio",
    )
    fecha_emision = models.DateField(null=True, blank=True, verbose_name="Fecha de emisión")

    # ── Sección 4: control de tiempos y restricción del servicio (supervisor) ──
    usuario_reporta = models.CharField(max_length=150, blank=True, verbose_name="Usuario que reporta")
    fecha_restriccion = models.DateTimeField(null=True, blank=True, verbose_name="Fecha y hora de restricción")
    fecha_reprogramacion = models.DateTimeField(null=True, blank=True, verbose_name="Fecha y hora de reprogramación")

    creado_por = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name='reportes_hidro_creados',
        verbose_name="Reportado por (contratista)",
    )
    creado_en = models.DateTimeField(default=timezone.now, verbose_name="Fecha del reporte")
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Reporte Hidro"
        verbose_name_plural = "Reportes Hidro"
        ordering = ['-creado_en', '-id']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ticket_vinculado__isnull=True) | models.Q(otnp_vinculada__isnull=True),
                name='hidro_reporte_ticket_xor_otnp',
                violation_error_message='El reporte se vincula a un ticket o a una OTNP, no a ambos.',
            ),
        ]

    def __str__(self):
        return self.codigo or 'RH-TEMP'

    def clean(self):
        super().clean()
        if self.ticket_vinculado_id and self.otnp_vinculada_id:
            from django.core.exceptions import ValidationError
            mensaje = 'Elige un ticket o una OTNP, no ambos.'
            raise ValidationError({'ticket_vinculado': mensaje, 'otnp_vinculada': mensaje})

    def save(self, *args, **kwargs):
        es_nuevo = self.pk is None
        super().save(*args, **kwargs)
        if es_nuevo and not self.codigo:
            self._asignar_codigo()

    def _asignar_codigo(self, max_retries=5):
        """Asigna RH-0001, RH-0002… de forma segura ante concurrencia."""
        for intento in range(max_retries):
            try:
                with transaction.atomic():
                    ultimo = (ReporteHidro.objects.select_for_update()
                              .filter(codigo__startswith=self.CODIGO_PREFIJO)
                              .order_by('-codigo').first())
                    siguiente = 1
                    if ultimo and ultimo.codigo:
                        try:
                            siguiente = int(ultimo.codigo[len(self.CODIGO_PREFIJO):]) + 1
                        except ValueError:
                            pass
                    nuevo = f"{self.CODIGO_PREFIJO}{siguiente:04d}"
                    ReporteHidro.objects.filter(pk=self.pk).update(codigo=nuevo)
                    self.codigo = nuevo
                    return
            except IntegrityError:
                if intento == max_retries - 1:
                    nuevo = f"{self.CODIGO_PREFIJO}{self.pk:04d}"
                    ReporteHidro.objects.filter(pk=self.pk).update(codigo=nuevo)
                    self.codigo = nuevo

    @property
    def fallas_seleccionadas(self):
        """Lista de (etiqueta, marcada) en el orden del formato."""
        return [
            (self._meta.get_field(n).verbose_name, getattr(self, n))
            for n in ('falla_corrosion', 'falla_fisura', 'falla_empaque', 'falla_desgaste')
        ]

    @property
    def fallas_texto(self):
        marcadas = [etq for etq, marcada in self.fallas_seleccionadas if marcada]
        return ', '.join(marcadas) if marcadas else '—'

    @property
    def horas_restriccion(self):
        """Horas entre la restricción y la reprogramación (None si faltan fechas)."""
        if self.fecha_restriccion and self.fecha_reprogramacion:
            horas = (self.fecha_reprogramacion - self.fecha_restriccion).total_seconds() / 3600
            if horas >= 0:
                return round(horas, 1)
        return None

    @property
    def estado_badge(self):
        return {
            'pendiente': 'badge-prog',
            'en_revision': 'badge-info',
            'completado': 'badge-ok',
        }.get(self.estado, 'badge-pend')

    @property
    def reportado_por_display(self):
        if self.creado_por:
            return self.creado_por.get_full_name() or self.creado_por.username
        return '—'


class FotoReporteHidro(models.Model):
    """Anexo fotográfico del reporte (4 posiciones fijas, las sube la contratista)."""
    NUMERO_CHOICES = [
        (1, 'Foto 1: Vista general de la tubería y accesorio afectado'),
        (2, 'Foto 2: Acercamiento al punto exacto de la fuga'),
        (3, 'Foto 3: Estado del accesorio desmontado (daño/corrosión)'),
        (4, 'Foto 4: Accesorio reemplazado o reparación finalizada'),
    ]

    reporte = models.ForeignKey(ReporteHidro, on_delete=models.CASCADE, related_name='fotos')
    numero = models.PositiveSmallIntegerField(choices=NUMERO_CHOICES, verbose_name="Posición")
    imagen = models.ImageField(upload_to='hidro/reportes/fotos/', verbose_name="Imagen")
    subido_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Foto del reporte"
        verbose_name_plural = "Anexos fotográficos"
        ordering = ['numero']
        constraints = [
            models.UniqueConstraint(fields=['reporte', 'numero'], name='hidro_foto_unica_por_posicion'),
        ]

    def __str__(self):
        return f"{self.reporte} — {self.get_numero_display()}"
