from django.contrib import admin
from .models import Usuario, Playlist, Reproduccion

admin.site.register(Usuario)
admin.site.register(Playlist)
admin.site.register(Reproduccion)
