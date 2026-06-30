from djongo import models
from voidsound.models import Artista


class Usuario(models.Model):
    TIPO_USUARIO_CHOICES = [
        ('free', 'Free'),
        ('individual', 'Individual'),
        ('duo', 'Duo'),
        ('familiar', 'Familiar'),
    ]

    # _id es ObjectId autogenerado por Mongo (PK real del documento)
    _id = models.ObjectIdField(primary_key=True)
    # usuario_id es el ID lógico entero heredado de MSSQL, con índice único en Atlas
    usuario_id = models.IntegerField(unique=True)
    nombre = models.CharField(max_length=50)
    email = models.EmailField(max_length=100, unique=True)
    contraseña = models.CharField(max_length=50)
    tipo_usuario = models.CharField(max_length=10, choices=TIPO_USUARIO_CHOICES, default='free')


    canciones_liked = models.JSONField(default=list, blank=True)
    artistas_seguidos = models.JSONField(default=list, blank=True)


    class Meta:
        db_table = 'Usuarios'

    def __str__(self):
        return self.nombre


class Playlist(models.Model):
    _id = models.ObjectIdField(primary_key=True)
    # playlist_id es el ID lógico entero con índice único en Atlas
    playlist_id = models.IntegerField(unique=True)
    nombre = models.CharField(max_length=100)

    # usuario_id referenciado como FK hacia Usuario (usa usuario_id como campo de join)
    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        null=True,
        to_field='usuario_id',
        db_column='usuario_id'
    )

    # Array de strings con id_cancion. Coincide con canciones: [{bsonType: "string"}] en Atlas.
    canciones = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = 'Playlists'

    def __str__(self):
        return self.nombre


class Reproduccion(models.Model):
    _id = models.ObjectIdField(primary_key=True)
    reproduccion_id = models.IntegerField(unique=True)
    fecha = models.DateTimeField(auto_now_add=True)

    # Referencias por ID plano (igual que en Atlas: usuario_id int, cancion_id string)
    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        null=True,
        to_field='usuario_id',
        db_column='usuario_id'
    )
    cancion = models.ForeignKey(
        'voidsound.Cancion',
        on_delete=models.SET_NULL,
        null=True,
        db_column='cancion_id'
    )

    class Meta:
        db_table = 'HistorialReproducciones'

    def __str__(self):
        return f"Reproduccion {self.reproduccion_id}"


class Notificacion(models.Model):
    # _id es el ObjectId autogenerado por MongoDB (PK real del documento)
    _id = models.ObjectIdField(primary_key=True)

    # ID lógico del usuario destinatario (referencia plana, igual que en la colección Atlas)
    usuario_id = models.IntegerField()

    titulo = models.CharField(max_length=200)
    mensaje = models.TextField()
    fecha = models.DateTimeField()

    # False = no leída, True = leída
    leido = models.BooleanField(default=False)

    class Meta:
        db_table = 'Notificaciones'

    def __str__(self):
        return f"[{'✓' if self.leido else '●'}] {self.titulo} → usuario {self.usuario_id}"
