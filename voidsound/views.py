import pymongo
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from .models import Artista, Cancion
from .forms import ArtistaForm, CancionForm
from django.db.models import Max

#func para sacar el id más álto de albumes
def get_next_album_id():
    artistas = Artista.objects.all()
    max_id = 0
    for artista in artistas:
        for album in (artista.albumes or []):
            if album.get('album_id', 0) > max_id:
                max_id = album['album_id']
    return max_id + 1


class ArtistaListView(ListView):
    model = Artista
    context_object_name = 'artistas'


class ArtistaDetailView(DetailView):
    model = Artista


class ArtistaCreateView(CreateView):
    model = Artista
    form_class = ArtistaForm
    success_url = reverse_lazy('artista_list')

    def form_valid(self, form):
        import json
        artista = form.save(commit=False)
        max_id = Artista.objects.aggregate(Max('artista_id'))['artista_id__max']
        artista.artista_id = (max_id + 1) if max_id is not None else 1
        from datetime import datetime

        albumes_raw = self.request.POST.get('albumes_json', '[]')
        try:
            albumes = json.loads(albumes_raw)
            next_id = get_next_album_id()
            for album in albumes:
                if album.get('album_id', 0) == 0:
                    album['album_id'] = next_id
                    next_id += 1
                # Convertir string de fecha a datetime
                if album.get('fecha_lanzamiento') and isinstance(album['fecha_lanzamiento'], str):
                    album['fecha_lanzamiento'] = datetime.strptime(album['fecha_lanzamiento'], '%Y-%m-%d')
            artista.albumes = albumes
        except (json.JSONDecodeError, ValueError):
            artista.albumes = []
        artista.save()
        return redirect(self.success_url)


class ArtistaUpdateView(UpdateView):
    model = Artista
    form_class = ArtistaForm
    success_url = reverse_lazy('artista_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        import json
        context['albumes_json'] = json.dumps(self.object.albumes or [], cls=DateTimeEncoder)
        return context

    def form_valid(self, form):
        import json
        id_antigua = self.get_object().pk
        id_nueva = form.cleaned_data.get('artista_id')
        artista = form.save(commit=False)
        from datetime import datetime

        albumes_raw = self.request.POST.get('albumes_json', '[]')
        try:
            albumes = json.loads(albumes_raw)
            next_id = get_next_album_id()
            for album in albumes:
                if album.get('album_id', 0) == 0:
                    album['album_id'] = next_id
                    next_id += 1

                if album.get('fecha_lanzamiento') and isinstance(album['fecha_lanzamiento'], str):
                    album['fecha_lanzamiento'] = datetime.strptime(album['fecha_lanzamiento'], '%Y-%m-%d')
            artista.albumes = albumes
        except (json.JSONDecodeError, ValueError):
            artista.albumes = []

        if id_nueva and id_antigua != id_nueva:
            artista.pk = id_nueva
            artista.save()
            Cancion.objects.filter(artista_id=id_antigua).update(artista_id=id_nueva)
            Artista.objects.filter(pk=id_antigua).delete()
            return redirect(self.success_url)

        artista.save()
        return redirect(self.success_url)


class ArtistaDeleteView(DeleteView):
    model = Artista
    success_url = reverse_lazy('artista_list')

    def form_valid(self, form):
        artista = self.get_object()

        Cancion.objects.filter(artista_id=artista.artista_id).update(estado='inactiva')
        return super().form_valid(form)


class ArtistaView(DetailView):
    model = Artista
    template_name = 'voidsound/artista_public.html'
    context_object_name = 'artista'

    def get_object(self, queryset=None):
        return Artista.objects.get(artista_id=self.kwargs['pk'])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        artista = self.object
        usuario_id = self.request.session.get('usuario_id')

        canciones = list(Cancion.objects.filter(artista_id=artista.artista_id, estado='activa'))

        # Agrupar canciones por album_id
        canciones_por_album = {}
        for cancion in canciones:
            canciones_por_album.setdefault(cancion.album_id, []).append(cancion)

        # Adjuntar las canciones a cada álbum
        albumes_con_canciones = []
        for album in (artista.albumes or []):
            album['canciones'] = canciones_por_album.get(album['album_id'], [])
            albumes_con_canciones.append(album)

        context['albumes_con_canciones'] = albumes_con_canciones

        if usuario_id:
            client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
            db = client[settings.DATABASES['default']['NAME']]
            usuario_doc = db['Usuarios'].find_one(
                {'usuario_id': usuario_id},
                {'artistas_seguidos': 1, 'canciones_liked': 1}
            )
            client.close()
            context['artistas_seguidos'] = usuario_doc.get('artistas_seguidos', []) if usuario_doc else []
            context['likes'] = usuario_doc.get('canciones_liked', []) if usuario_doc else []
        else:
            context['artistas_seguidos'] = []
            context['likes'] = []

        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        artista = self.object
        usuario_id = request.session.get('usuario_id')
        if not usuario_id:
            return redirect('login_usuario')

        client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
        db = client[settings.DATABASES['default']['NAME']]

        usuario_doc = db['Usuarios'].find_one({'usuario_id': usuario_id}, {'artistas_seguidos': 1})
        artistas_seguidos = usuario_doc.get('artistas_seguidos', []) if usuario_doc else []

        if artista.artista_id in artistas_seguidos:
            db['Usuarios'].update_one(
                {'usuario_id': usuario_id},
                {'$pull': {'artistas_seguidos': artista.artista_id}}
            )
        else:
            db['Usuarios'].update_one(
                {'usuario_id': usuario_id},
                {'$addToSet': {'artistas_seguidos': artista.artista_id}}
            )

        client.close()
        return redirect('artista_public', pk=artista.artista_id)


# === CRUD CANCIONES ===
import json
from datetime import datetime, date

class DateTimeEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        return super().default(obj)


class CancionListView(ListView):
    model = Cancion
    context_object_name = 'canciones'
    template_name = 'voidsound/cancion_list.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        canciones = list(context['canciones'])
        artista_ids = [c.artista_id for c in canciones]
        artistas = {a.artista_id: a for a in Artista.objects.filter(artista_id__in=artista_ids)}
        for cancion in canciones:
            artista = artistas.get(cancion.artista_id)
            cancion.artista = artista

            cancion.album_nombre = next(
                (a['nombre'] for a in (artista.albumes or []) if a['album_id'] == cancion.album_id),
                f'Álbum {cancion.album_id}'
            ) if artista else f'Álbum {cancion.album_id}'
        context['todos_artistas'] = list(Artista.objects.all())
        context['canciones'] = canciones
        return context

    def post(self, request):
        accion = request.POST.get('accion')

        if accion == 'crear_notificacion':
            from voidsound.models import Artista
            artista_id = request.POST.get('artista_id')
            titulo = request.POST.get('titulo', '').strip()
            mensaje = request.POST.get('mensaje', '').strip()

            if not artista_id or not titulo or not mensaje:
                messages.error(request, "Todos los campos son obligatorios.")
                return redirect('cancion_list')

            try:
                artista_id = int(artista_id)
                artista = Artista.objects.get(artista_id=artista_id)
            except (ValueError, Artista.DoesNotExist):
                messages.error(request, "Artista inválido.")
                return redirect('cancion_list')

            client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
            db = client[settings.DATABASES['default']['NAME']]

            # Buscar todos los usuarios que siguen a este artista
            seguidores = db['Usuarios'].find(
                {'artistas_seguidos': artista_id},
                {'usuario_id': 1}
            )

            nuevas_notifs = []
            for seguidor in seguidores:
                nuevas_notifs.append({
                    'usuario_id': seguidor['usuario_id'],
                    'titulo': titulo,
                    'mensaje': mensaje,
                    'fecha': datetime.now(),
                    'leido': False,
                })

            if nuevas_notifs:
                db['Notificaciones'].insert_many(nuevas_notifs)
                messages.success(request, f"Notificación enviada a {len(nuevas_notifs)} seguidor(es) de {artista.nombre}.")
            else:
                messages.warning(request, f"{artista.nombre} no tiene seguidores aún.")

            client.close()
            return redirect('cancion_list')



class CancionDetailView(DetailView):
    model = Cancion
    context_object_name = 'cancion'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        cancion = context['cancion']
        artista =  Artista.objects.get(artista_id=cancion.artista_id)

        cancion.artista = artista

        cancion.album_nombre = next(
            (a['nombre'] for a in (artista.albumes or []) if a['album_id'] == cancion.album_id),
            f'Álbum {cancion.album_id}'
        ) if artista else f'Álbum {cancion.album_id}'
        context['cancion'] = cancion
        return context


class CancionCreateView(CreateView):
    model = Cancion
    form_class = CancionForm
    success_url = reverse_lazy('cancion_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        artistas = Artista.objects.all()
        for artista in artistas:
            artista.albumes_json = json.dumps(artista.albumes or [], cls=DateTimeEncoder)
        context['artistas'] = artistas
        context['artista_actual'] = getattr(self.object, 'artista_id', None) if hasattr(self, 'object') else None
        context['album_actual'] = getattr(self.object, 'album_id', None) if hasattr(self, 'object') else None
        return context

    def form_valid(self, form):
        cancion = form.save(commit=False)
        cancion.genero = form.cleaned_data['genero']
        artista_id = self.request.POST.get('artista_id')
        album_id = self.request.POST.get('album_id')
        cancion.artista_id = int(artista_id)
        cancion.album_id = int(album_id)
        cancion.save()
        return redirect(self.success_url)


class CancionUpdateView(UpdateView):
    model = Cancion
    form_class = CancionForm
    success_url = reverse_lazy('cancion_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        artistas = Artista.objects.all()
        for artista in artistas:
            artista.albumes_json = json.dumps(artista.albumes or [], cls=DateTimeEncoder)
        context['artistas'] = artistas
        context['artista_actual'] = getattr(self.object, 'artista_id', None) if hasattr(self, 'object') else None
        context['album_actual'] = getattr(self.object, 'album_id', None) if hasattr(self, 'object') else None
        return context

    def get_initial(self):
        import json
        initial = super().get_initial()
        initial['genero'] = json.dumps(self.object.genero or [])
        return initial

    def form_valid(self, form):
        cancion = form.save(commit=False)
        cancion.genero = form.cleaned_data['genero']
        cancion.artista_id = int(self.request.POST.get('artista_id'))
        cancion.album_id = int(self.request.POST.get('album_id'))
        cancion.save()
        return redirect(self.success_url)

class CancionDeleteView(DeleteView):
    model = Cancion
    success_url = reverse_lazy('cancion_list')


# === REPORTES Y EXPORTACIÓN ===
import csv
from django.http import HttpResponse
from django.views.generic import TemplateView

class ExportArtistasCSVView(TemplateView):
    def get(self, request, *args, **kwargs):
        from user.models import Reproduccion
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="reporte_artistas.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['ID Artista', 'Nombre', 'Pais', 'Total Albumes', 'Total Reproducciones'])
        
        artistas = Artista.objects.all()
        for artista in artistas:
            album_count = len(artista.albumes or [])
            canciones = Cancion.objects.filter(artista_id=artista.artista_id)
            cancion_ids = [c.id for c in canciones]
            repros = Reproduccion.objects.filter(cancion_id__in=cancion_ids).count()
            writer.writerow([artista.artista_id, artista.nombre, artista.pais, album_count, repros])
            
        return response

class ArtistaReportPrintView(TemplateView):
    template_name = 'voidsound/artista_report_print.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from user.models import Reproduccion
        
        artistas = list(Artista.objects.all())
        for artista in artistas:
            artista.total_albumes = len(artista.albumes or [])
            canciones = Cancion.objects.filter(artista_id=artista.artista_id)
            cancion_ids = [c.id for c in canciones]
            artista.total_reproducciones = Reproduccion.objects.filter(cancion_id__in=cancion_ids).count()
            
        context['artistas'] = artistas
        return context


class ExportCancionesCSVView(TemplateView):
    def get(self, request, *args, **kwargs):
        from user.models import Reproduccion
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="reporte_canciones.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['ID Cancion', 'Titulo', 'Artista', 'Album', 'Total Escuchas', 'Detalle Usuarios (ID: Escuchas)'])
        
        canciones = Cancion.objects.all()
        artistas = {a.artista_id: a for a in Artista.objects.all()}
        
        for cancion in canciones:
            artista = artistas.get(cancion.artista_id)
            artista_nombre = artista.nombre if artista else 'Desconocido'
            album_nombre = next(
                (a['nombre'] for a in (artista.albumes or []) if a['album_id'] == cancion.album_id),
                f'Album {cancion.album_id}'
            ) if artista else f'Album {cancion.album_id}'
            
            reproducciones = Reproduccion.objects.filter(cancion_id=cancion.id)
            total_escuchas = reproducciones.count()
            
            user_counts = {}
            for r in reproducciones:
                user_counts[r.usuario_id] = user_counts.get(r.usuario_id, 0) + 1
            
            user_detail_str = "; ".join([f"Usuario {uid}: {count}" for uid, count in user_counts.items()])
            
            writer.writerow([cancion.id, cancion.nombre, artista_nombre, album_nombre, total_escuchas, user_detail_str])
            
        return response

class CancionReportPrintView(TemplateView):
    template_name = 'voidsound/cancion_report_print.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from user.models import Reproduccion, Usuario
        
        canciones = list(Cancion.objects.all())
        artistas = {a.artista_id: a for a in Artista.objects.all()}
        usuarios_dict = {u.usuario_id: u.nombre for u in Usuario.objects.all()}
        
        for cancion in canciones:
            artista = artistas.get(cancion.artista_id)
            cancion.artista_nombre = artista.nombre if artista else 'Desconocido'
            cancion.album_nombre = next(
                (a['nombre'] for a in (artista.albumes or []) if a['album_id'] == cancion.album_id),
                f'Album {cancion.album_id}'
            ) if artista else f'Album {cancion.album_id}'
            
            reproducciones = Reproduccion.objects.filter(cancion_id=cancion.id)
            cancion.total_escuchas = reproducciones.count()
            
            user_counts = {}
            for r in reproducciones:
                user_counts[r.usuario_id] = user_counts.get(r.usuario_id, 0) + 1
                
            cancion.usuarios_detalle = [
                {'nombre': usuarios_dict.get(uid, f'Usuario {uid}'), 'count': count}
                for uid, count in user_counts.items()
            ]
            
        context['canciones'] = canciones
        return context
