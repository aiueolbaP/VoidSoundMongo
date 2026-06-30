from django.urls import path
from . import views

urlpatterns = [
    path('pagos/', views.PagoListView.as_view(), name='pago_list'),
    path('pagos/<int:pk>/', views.PagoDetailView.as_view(), name='pago_detail'),
    path('pagos/<int:pk>/editar/', views.PagoUpdateView.as_view(), name='pago_update'),
    path('pagos/<int:pk>/eliminar/', views.PagoDeleteView.as_view(), name='pago_delete'),

    # Reportes y Exportación de Pagos
    path('pagos/reporte/csv/', views.ExportPagosCSVView.as_view(), name='pago_report_csv'),
    path('pagos/reporte/print/', views.PagoReportPrintView.as_view(), name='pago_report_print'),

    # Regalías
    path('regalias/', views.RegaliaListView.as_view(), name='regalia_report_list'),
    path('regalias/reporte/csv/', views.ExportRegaliasCSVView.as_view(), name='regalia_report_csv'),
    path('regalias/reporte/print/', views.RegaliaReportPrintView.as_view(), name='regalia_report_print'),
]
