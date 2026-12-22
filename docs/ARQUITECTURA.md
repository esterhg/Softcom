# Arquitectura de Softcom (Django por capas)

Estándar para las 23 apps Django de Softcom. Se adopta **de forma gradual**:
cada flujo se migra cuando se toca, sin reescribir el sistema y sin cambiar el
comportamiento para el usuario.

Tecnología: Python + Django (ORM, auth, sesiones, admin/Jazzmin, plantillas).
No se introducen FastAPI, Flask, React ni otros frameworks como sustituto.

---

## 1. Capas y responsabilidades

| Capa | Ubicación en la app | Hace | No hace |
|---|---|---|---|
| **URLs** | `urls.py` (+ `urls_<area>.py`) | Declara rutas y nombres (`app:nombre`). | Lógica. |
| **Views** | `views.py`, `views_<area>.py` (o `reportes.py`) | Lee `request` (GET/POST), valida permisos, llama a selectors/services, devuelve `render`, `redirect` o `JsonResponse`. | Consultas complejas, reglas de negocio, armado de archivos. |
| **Services** | `services/<area>.py` | Reglas de negocio y procesos: cálculos, agregaciones, validaciones, escrituras (con `transaction.atomic`), generación de Excel/PDF, notificaciones. | Conocer `request`/`HttpResponse`. |
| **Selectors** | `selectors/<area>.py` | Consultas de **lectura** reutilizables: QuerySets con `select_related`, filtros, anotaciones. | Escribir en BD, renderizar. |
| **Models** | `models.py` / `models/` | Entidades, campos, relaciones, `Meta`, validaciones de integridad del propio modelo. | Orquestar procesos entre modelos. |
| **Permissions** | `permissions.py` | Reglas de acceso (grupos de Django) y decoradores. Una sola definición por regla. | — |
| **Templates** | `templates/<app>/`, componentes en `templates/<app>/includes/` | Presentación. | Lógica de negocio. |
| **Middleware** | `core/middleware.py` | Procesos transversales (sesión, auditoría, contexto global). | Lógica de una app concreta. |

### Regla de dependencia

```
urls  ->  views  ->  services  ->  selectors  ->  models
                \-------------------^
```

- Las **views** pueden usar services, selectors y permissions.
- Los **services** pueden usar selectors y models; **nunca** `request`.
- Los **selectors** solo usan models (y utilidades de `core`).
- Los **models** no importan views, services ni selectors.
- Las utilidades de `core` no dependen de ninguna app de negocio.

### Parámetros entre capas

Las vistas pasan a selectors/services datos simples: `request.GET` (un
QueryDict se comporta como dict), ids, fechas, el usuario. Así los selectors y
services se prueban sin HTTP.

---

## 2. Estructura estándar de una app

```
<app>/
├── urls.py                 # rutas de la app (app_name = '<app>')
├── urls_<area>.py          # opcional: rutas de un área, incluidas desde urls.py
├── views.py                # vistas (o views_<area>.py por área)
├── permissions.py          # grupos y decoradores de acceso
├── selectors/
│   ├── __init__.py
│   └── <area>.py           # consultas de lectura
├── services/
│   ├── __init__.py
│   └── <area>.py           # reglas de negocio y procesos
├── models.py | models/
├── templates/<app>/
│   └── includes/           # componentes de la app
├── migrations/
└── test_<area>.py          # pruebas de services/selectors/vistas
```

Notas:
- `selectors/` y `services/` son paquetes dentro de la app, se importan como
  `from <app>.selectors import <area>`. No crear un `selectors.py` en la raíz
  del proyecto: chocaría con el módulo `selectors` de la librería estándar.
- Los servicios existentes con otro nombre (p. ej. `inventarios/services_salida.py`,
  `mantenimiento/services.py`) se mantienen y se integran cuando se migre su flujo.
- Pruebas: nombrar `test_<area>.py` (lo detectan `manage.py test` y `pytest`).

---

## 3. Componentes compartidos en `core`

| Módulo | Uso |
|---|---|
| `core/filtros_columna.py` | Motor de filtros por columna (`op_<key>` / `val_<key>`): `aplicar_filtros`, `columnas_con_estado`, operadores `OP_*` y fábricas `persona`, `a_texto`, `fecha_texto`, `no_vacio`. |
| `core/templates/core/includes/filtro_th.html` | Encabezado de tabla con panel "Filtrar por" (operador + valor, Aplicar / Borrar). |
| `core/templates/core/includes/filtros_columna_assets.html` | CSS + JS del panel (incluir una vez por página). |
| `core/excel.py` | Exportación a Excel con estilo Softcom: `estilos`, `escribir_headers`, `autoajustar`, `respuesta_xlsx`. |
| `core/fechas.py` | `parse_fecha_iso` para filtros de fecha (`desde` / `hasta`). |
| `core/navegacion.py` | `querystring_sin` (enlaces que conservan filtros) y `url_retorno` (`?next=` seguro). |

### Cómo agregar filtros por columna a una tabla

1. En el selector de la app, declarar las columnas:
   ```python
   from core.filtros_columna import OP_TEXTO, aplicar_filtros, persona
   COLUMNAS = [
       {'key': 'producto', 'label': 'Producto', 'kind': 'texto', 'ops': OP_TEXTO,
        'campos': ['material__nombre'], 'presencia': Q(material__isnull=False)},
       dict(key='usuario', label='Usuario', **persona('usuario', 'ann_usuario')),
   ]
   def listado(params):
       return aplicar_filtros(Modelo.objects.all(), params, COLUMNAS)
   ```
2. En la vista: `'columnas': columnas_con_estado(request.GET, COLUMNAS)`.
3. En la plantilla, dentro de un `<form id="filtros-form" method="get">` y la tabla:
   ```django
   <tr>{% for c in columnas %}{% include "core/includes/filtro_th.html" with c=c %}{% endfor %}</tr>
   ...
   {% include "core/includes/filtros_columna_assets.html" %}
   ```

---

## 4. Estándar de navegación

1. **Rutas con nombre.** Siempre `{% url 'app:nombre' %}` / `reverse()`; nunca
   URLs escritas a mano. Agrupar por área en `urls_<area>.py` cuando `urls.py`
   crece.
2. **Pantallas de consulta = GET.** Filtros, búsqueda, orden y página van en la
   URL. Así funcionan el botón Atrás, la recarga y los enlaces compartidos, y
   se conserva el estado de la pantalla.
   - Paginación y exportación conservan los filtros:
     `querystring_sin(request.GET, 'page')`.
   - Exportaciones: `.../excel/` con los mismos parámetros de la pantalla.
3. **Acciones que modifican datos = POST + Post/Redirect/Get.** La vista procesa
   el POST, guarda, agrega un mensaje (`django.contrib.messages`) y responde con
   `redirect(...)`. Nunca `render` tras un POST exitoso (evita reenvíos al
   recargar). Para formularios AJAX/modales, tras el éxito se navega por GET a
   la pantalla de destino.
4. **Destino de regreso.** Si una pantalla puede abrirse desde varios lugares,
   el origen pasa en `?next=<url>` y se valida con
   `url_retorno(request, default=reverse('app:inicio'))`.
5. **Permisos.** Sin sesión: redirección al login (`login_required`). Con sesión
   pero sin permiso: 403. La misma regla de `permissions.py` decide qué
   botones/pestañas se muestran.

---

## 5. Pruebas

- **Selectors**: verifican la consulta (filtros aplicados, regla de negocio).
- **Services**: verifican resultados con objetos de prueba (sin BD cuando es
  posible).
- **Vistas**: permisos (302/403/200) y contexto.

Ejecutar (con el entorno virtual activo):

```powershell
python manage.py test inventarios.test_reportes core.test_filtros_columna core.test_navegacion
```

> Atención: en local la base de datos apunta por túnel al servidor. Las pruebas
> que usan BD crean una base `test_*` en ese servidor. No ejecutarlas contra
> producción; usar una base de desarrollo (`DATABASE_URL` en `.env`).
> Las pruebas `SimpleTestCase` no usan BD y son seguras en cualquier entorno.

---

## 6. Proceso para migrar un flujo

1. **Mapear dependencias**: quién importa el código (`grep`), rutas y nombres,
   plantillas, permisos, otras apps.
2. Crear/ampliar `selectors/<area>.py` y `services/<area>.py` moviendo el
   código **sin cambiar comportamiento**.
3. Dejar la vista delgada. Mantener alias en el módulo original cuando otros
   módulos importen nombres antiguos.
4. Mover rutas a `urls_<area>.py` si aplica, conservando paths y nombres.
5. Escribir pruebas de selectors/services.
6. Verificar y documentar en la sección 7.

---

## 7. Registro de migración

| Paso | App / flujo | Estado |
|---|---|---|
| 1 | `inventarios` — Movimientos y Pases pendientes de justificar | Migrado (pendiente de validación) |
| 5 | `hidro` — Reporte Hidro / Reporte de ICCE (contratista en /app/, supervisor en admin) | Nuevo (migraciones 0001-0006 aplicadas en la BD del servidor vía túnel; pendiente de validación) |
| 6 | `mantenimiento` — Filtros por columna en el listado de órdenes (`mantenimiento:ordenes_lista` y su Excel) | Nuevo (pendiente de validación). Columnas en `mantenimiento/selectors/ordenes.py` (`COLUMNAS_ORDENES`); la vista sigue en `views/dashboard_general.py` |
| — | `inventarios` — Centro de reportes, Inventario actual, Catálogo (Excel) | Pendiente (siguen en `reportes.py`) |
| — | Resto de apps | Pendiente |

### Paso 1 — `inventarios`: Movimientos y Pases pendientes

| Antes (`inventarios/reportes.py`) | Ahora |
|---|---|
| `GRUPO_SUPERVISOR_ALMACEN`, `es_supervisor_almacen`, `supervisor_almacen_required` | `inventarios/permissions.py` |
| `_estilos`, `_escribir_headers`, `_autoajustar` | `core/excel.py` (`estilos`, `escribir_headers`, `autoajustar`, + `respuesta_xlsx`) |
| `_parse_fecha` | `core/fechas.py` (`parse_fecha_iso`) |
| Motor de filtros (`OP_*`, `aplicar_filtros`, `columnas_con_estado`, fábricas) | `core/filtros_columna.py` |
| `COLUMNAS_MOVIMIENTOS`, `COLUMNAS_PASES` | `inventarios/selectors/reportes.py` |
| `_pases_pendientes_qs` | `selectors/reportes.py`: `pases_pendientes_base()`, `pases_pendientes(params)` |
| `_departamento_de` | `selectors/reportes.py`: `departamento_de()` |
| Consulta de `tabla_movimientos_view` | `selectors/reportes.py`: `movimientos_tabla(params)` |
| Consulta y mapa de activos de `export_movimientos_excel` | `selectors/reportes.py`: `movimientos_export(params)`, `activos_por_movimiento(qs)` |
| Resumen por departamento | `services/reportes.py`: `resumen_por_departamento()` |
| Armado de los Excel | `services/reportes.py`: `libro_excel_pases()`, `libro_excel_movimientos()` |
| Rutas de reportes en `urls.py` | `inventarios/urls_reportes.py` (mismos paths y nombres) |
| `templates/inventarios/includes/filtro_th.html` y `filtros_columna_assets.html` | `core/templates/core/includes/` (los anteriores quedan como alias) |

`inventarios/reportes.py` conserva alias con los nombres antiguos por
compatibilidad.

### Paso 2 — `presupuestos`: Solicitudes de alta (proveedor / material) en Requisiciones

Fase 1 (base, sin pantallas todavía). Pendiente de validación.

| Pieza | Ubicación |
|---|---|
| Modelos `SolicitudAltaProveedor`, `SolicitudAltaMaterial` | `presupuestos/models.py` (migración `0085_solicitudes_alta`, **no aplicada**) |
| Grupos: Procura/PROCURA (proveedores); Supervisor de Almacen y Almacenes (materiales) | `presupuestos/permissions.py` |
| Consultas de lectura (pendientes, conteos) | `presupuestos/selectors/solicitudes_alta.py` |
| Crear / aprobar / rechazar y bloqueos de la requisición | `presupuestos/services/solicitudes_alta.py` |
| Regla: proveedor y material obligatorios, **SERVICIO exento**; envío bloqueado con altas pendientes | `presupuestos/validaciones.py` (`errores_requisicion`), `presupuestos/forms.py` |
| Pruebas sin BD | `presupuestos/test_solicitudes_alta.py` |

Pendiente: botones de solicitud en el formulario, bandeja de aprobación y lista de proveedores.

### Paso 3 — `presupuestos`: Dashboard de presupuesto por persona

Ruta: `presupuestos:dashboard_presupuesto_personal` (`/presupuestos/pagos/presupuesto-personal/?solicitud=<id>`).

| Pieza | Ubicación |
|---|---|
| Campos `SolicitudPago.limite_presupuesto` (HNL) y `SolicitudPago.tasa_cambio_usd` (migración `0087_limite_y_tasa_tabla_pagos`, **no aplicada**) | `presupuestos/models.py` |
| Consultas de lectura (ítems de la tabla de pagos elegida) | `presupuestos/selectors/presupuesto_personal.py` |
| Agrupación por solicitante, conversión USD→HNL, comparación con el límite de la tabla, guardado de límite y tasa | `presupuestos/services/presupuesto_personal.py` |
| Vista HTTP (GET con `?solicitud=<id>`; POST de límite/tasa con Post/Redirect/Get) | `presupuestos/views_presupuesto_personal.py` |
| Plantilla | `presupuestos/templates/presupuestos/solicitudes_pago/presupuesto_personal.html` |

Regla: el total de cada persona suma los ítems de la tabla de pagos elegida, agrupados por `requisicion.usuario_solicitante`; se excluyen los ítems RECHAZADO y POSPUESTO. Los montos de requisiciones en dólares se convierten con la tasa de la tabla. El límite es único por tabla y se compara contra el total general.

### Paso 4 — `presupuestos`: Dashboard de presupuesto en pantalla (TV) y su configuración

Rutas: `presupuestos:dashboard_presupuesto_tv` (`/presupuestos/pagos/presupuesto-personal/tv/?t=<token>`), `dashboard_presupuesto_tv_api` y `dashboard_presupuesto_config` (`.../config/`, solo staff).

| Pieza | Ubicación |
|---|---|
| Modelo `ConfigDashboardPresupuesto` (singleton: tabla elegida, diapositivas, tiempos, token; migración `0088_config_dashboard_presupuesto`, **no aplicada**) | `presupuestos/models.py` |
| Fotos de personas (`TecnicoPuesto.foto`) | `presupuestos/selectors/presupuesto_personal.py` |
| Datos de la pantalla (mayor, menor, top 3, requisiciones), guardado de configuración, regeneración de token | `presupuestos/services/presupuesto_personal.py` |
| Acceso: staff con sesión o `?t=<token>` | `presupuestos/permissions.py` (`puede_ver_dashboard_tv`) |
| Vistas HTTP | `presupuestos/views_presupuesto_personal.py` |
| Plantillas | `presupuestos/templates/presupuestos/solicitudes_pago/presupuesto_tv.html`, `presupuesto_tv_config.html` |

### Paso 5 — `hidro`: Reporte Hidro (Reporte de ICCE)

Rutas: `hidro:app_lista` (`/hidro/app/`), `hidro:app_crear`, `hidro:app_detalle`, `hidro:pdf` (`/hidro/pdf/<id>/`). Pendiente de validación.

| Pieza | Ubicación |
|---|---|
| Modelos `ReporteHidro`, `FotoReporteHidro` | `hidro/models.py` |
| Permisos (grupos `Contratista`, `Supervisor Hidro`) | `hidro/permissions.py` |
| Lectura (reportes del usuario, materiales hidrosanitarios) | `hidro/selectors/reportes.py` |
| Registro del reporte | `hidro/services/reportes.py` |
| PDF al vuelo (xhtml2pdf, no se guarda) | `hidro/services/pdf.py`, `hidro/templates/hidro/reporte_pdf.html` |
| Admin del supervisor (secciones 1 y 4, fotos, botón PDF) | `hidro/admin.py` |
| Autollenado desde ticket / OTNP | `hidro/services/origen.py`, `hidro:admin_datos_origen`, `hidro/static/hidro/js/admin_autollenado.js` |
| Restricción del rol Contratista | `core/middleware.py` (`ContratistaOnlyMiddleware`), `settings.CONTRATISTA_GROUPS` |
| Inicio de /app/ para contratistas | `core/views.py` (`mobile_dashboard`) → `hidro/templates/hidro/app_inicio.html` |

Reglas:
- La contratista llena las secciones 2 y 3 y sube las fotos del anexo (al crear o después desde el detalle, mientras el reporte no esté completado; `hidro:app_fotos`). El supervisor completa 1 y 4 en el admin y puede corregir las fotos.
- Tipo de accesorio: selección múltiple de `inventarios.Material` cuya categoría (o ancestro) tiene «hidrosanit» en el nombre, más «Otros» con texto libre. Se guarda en `accesorios_inventario` (M2M) y como texto en `tipo_accesorio`.
- Cédula, tamaño (pulgadas con su DN), marca, material y fluido son listas con las opciones del formato y «Otro (escribir)».
- En `/app/` del panel completo, el módulo vive en su propia pestaña «Hidro» (superusuarios y quienes tengan permiso sobre Reportes Hidro), separada de Monitoreo.
- El rol Contratista solo accede a `/app/`, `/hidro/app/` y `/hidro/pdf/`; el resto redirige a `/app/`.
- El supervisor vincula un ticket (`callcenter.SolicitudTicket`) **o** una OTNP (`OrdenTrabajo` tipo NO_PROGRAMADA), nunca ambos: lo validan `ReporteHidro.clean()`, la restricción `hidro_reporte_ticket_xor_otnp` (migración 0006) y el admin, que bloquea el otro buscador. Al elegirlo, el admin llena las secciones 1 y 4. Al guardar, el servidor completa solo los campos vacíos. El grupo `Supervisor Hidro` tiene permiso de ver tickets y OT para los buscadores (migración 0005).
