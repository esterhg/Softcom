from django.urls import path

from . import views

app_name = 'hidro'

urlpatterns = [
    path('app/', views.app_lista, name='app_lista'),
    path('app/nuevo/', views.app_crear, name='app_crear'),
    path('app/<int:pk>/', views.app_detalle, name='app_detalle'),
    path('app/<int:pk>/fotos/', views.app_fotos, name='app_fotos'),
    path('app/<int:pk>/fotos/<int:numero>/eliminar/', views.app_foto_eliminar, name='app_foto_eliminar'),
    path('pdf/<int:pk>/', views.pdf_reporte, name='pdf'),
    path('admin-api/datos-origen/', views.admin_datos_origen, name='admin_datos_origen'),
]
