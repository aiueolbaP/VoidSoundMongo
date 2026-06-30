from django.urls import path
from . import views

urlpatterns = [
    # Artistas
    path('artistas/', views.ArtistaListView.as_view(), name='artista_list'),
    path('artistas/<int:pk>/', views.ArtistaDetailView.as_view(), name='artista_detail'),
    path('artistas/nuevo/', views.ArtistaCreateView.as_view(), name='artista_create'),
    path('artistas/<int:pk>/editar/', views.ArtistaUpdateView.as_view(), name='artista_update'),
    path('artistas/<int:pk>/eliminar/', views.ArtistaDeleteView.as_view(), name='artista_delete'),
    path('artista/<int:pk>/', views.ArtistaView.as_view(), name='artista_public'),

    # Canciones
    path('canciones/', views.CancionListView.as_view(), name='cancion_list'),
    path('canciones/nuevo/', views.CancionCreateView.as_view(), name='cancion_create'),
    path('canciones/<str:pk>/', views.CancionDetailView.as_view(), name='cancion_detail'),
    path('canciones/<str:pk>/editar/', views.CancionUpdateView.as_view(), name='cancion_update'),
    path('canciones/<str:pk>/eliminar/', views.CancionDeleteView.as_view(), name='cancion_delete'),

    # Reportes y Exportación
    path('artistas/reporte/csv/', views.ExportArtistasCSVView.as_view(), name='artista_report_csv'),
    path('artistas/reporte/print/', views.ArtistaReportPrintView.as_view(), name='artista_report_print'),
    path('canciones/reporte/csv/', views.ExportCancionesCSVView.as_view(), name='cancion_report_csv'),
    path('canciones/reporte/print/', views.CancionReportPrintView.as_view(), name='cancion_report_print'),
]
