"""
Columnas filtrables del listado de órdenes de trabajo (/mantenimiento/ordenes/).

Se aplican con ``core.filtros_columna.aplicar_filtros`` a partir de los
parámetros GET ``op_<key>`` / ``val_<key>``.
"""
from django.db.models import CharField, Q, Value
from django.db.models.functions import Concat

from core.filtros_columna import OP_BASICO, OP_TEXTO, no_vacio
from mantenimiento.models import OrdenTrabajo

COLUMNAS_ORDENES = [
    {'key': 'codigo', 'label': 'Código', 'kind': 'texto', 'ops': OP_TEXTO,
     'campos': ['codigo_de_orden'], 'presencia': no_vacio('codigo_de_orden')},
    {'key': 'tipo', 'label': 'Tipo', 'kind': 'eleccion', 'ops': OP_BASICO,
     'campo': 'tipo', 'opciones': OrdenTrabajo.TIPO_CHOICES},
    {'key': 'prioridad', 'label': 'Prioridad', 'kind': 'eleccion', 'ops': OP_BASICO,
     'campo': 'prioridad', 'opciones': OrdenTrabajo.PRIORIDAD_CHOICES},
    {'key': 'estado', 'label': 'Estado', 'kind': 'eleccion', 'ops': OP_BASICO,
     'campo': 'estado', 'opciones': OrdenTrabajo.ESTADO_CHOICES},
    {'key': 'descripcion', 'label': 'Descripción', 'kind': 'texto', 'ops': OP_TEXTO,
     'campos': ['descripcion_corta'], 'presencia': no_vacio('descripcion_corta')},
    {'key': 'rutina', 'label': 'Rutina', 'kind': 'texto', 'ops': OP_TEXTO,
     'campos': ['rutina__nombre'], 'presencia': Q(rutina__isnull=False)},
    {'key': 'ubicacion', 'label': 'Ubicación', 'kind': 'texto', 'ops': OP_TEXTO,
     'campos': ['ubicacion__nombre'], 'presencia': Q(ubicacion__isnull=False)},
    {'key': 'tecnico', 'label': 'Técnico', 'kind': 'texto', 'ops': OP_TEXTO,
     'campos': ['ann_tecnico', 'tecnico_puesto__puesto_en_empresa',
                'tecnico__username', 'tecnico__first_name', 'tecnico__last_name'],
     'anotar': {'ann_tecnico': lambda: Concat(
         'tecnico_puesto__nombre', Value(' '), 'tecnico_puesto__apellido',
         output_field=CharField())},
     'presencia': Q(tecnico_puesto__isnull=False) | Q(tecnico__isnull=False)},
]
