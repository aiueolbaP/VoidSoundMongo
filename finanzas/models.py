from django.db import models
from djongo import models as djongo_models
import decimal

class Pago(models.Model):
    ESTADO_PAGO_CHOICES = [('cancelado', 'Cancelado'), ('pendiente', 'Pendiente')]

    _id = djongo_models.ObjectIdField(primary_key=True)
    pago_id = models.IntegerField(unique=True)
    monto = models.DecimalField(max_digits=10, decimal_places=2)
    fecha = models.DateTimeField()
    estado = models.CharField(max_length=15, choices=ESTADO_PAGO_CHOICES, default='pendiente')
    suscripcion_id = models.IntegerField()

    class Meta:
        db_table = 'Pagos'

    def __str__(self):
        return f"Pago {self.pago_id} - {self.estado}"


class Regalia(models.Model):
    ESTADO_CHOICES = [('pendiente', 'Pendiente'), ('pagado', 'Pagado')]

    _id = djongo_models.ObjectIdField(primary_key=True)
    artista_id = models.IntegerField()
    periodo = models.CharField(max_length=7)  # formato YYYY-MM
    total_reproducciones = models.IntegerField()
    monto_pagar = models.DecimalField(max_digits=10, decimal_places=2)
    estado = models.CharField(max_length=10, choices=ESTADO_CHOICES, default='pendiente')
    fecha_procesado = models.DateTimeField()

    class Meta:
        db_table = 'Regalias'

    def __str__(self):
        return f"Regalia {self.artista_id} - {self.periodo}"
