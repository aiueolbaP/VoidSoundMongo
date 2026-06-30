from djongo import models


class Artista(models.Model):
    artista_id = models.IntegerField(primary_key=True, help_text="Id único de cada artista")
    nombre = models.CharField(max_length=50, help_text="Nombre registrado del artista")
    pais = models.CharField(max_length=50, help_text="País de origen del artista")
    albumes = models.JSONField(default=list, blank=True)

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = 'Artistas'


class Cancion(models.Model):
    ESTADO_CHOICES = [
        ('activa', 'Activa'),
        ('inactiva', 'Inactiva'),
    ]

    id = models.CharField(primary_key=True, max_length=50, db_column='_id')
    nombre = models.CharField(max_length=100)
    duracion = models.IntegerField()
    estado = models.CharField(max_length=10, choices=ESTADO_CHOICES, default='activa')


    album_id = models.IntegerField()
    artista_id = models.IntegerField()

    genero = models.JSONField(default=list, blank=True)
    preview_url = models.URLField(max_length=500, blank=True, null=True, default="")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = 'Canciones'
