from bson import Decimal128
from django.contrib import messages
from django.db.models import Max
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.urls import reverse_lazy, reverse
from django.views.generic.edit import FormMixin

from voidsound.models import Cancion, Artista
from .models import Playlist, Usuario, Reproduccion
from .forms import RegistroUsuarioForm, PlaylistForm, LoginForm, EditUserForm, AddCancionForm
from django.views.generic import CreateView, FormView, TemplateView, UpdateView, DeleteView, DetailView
from django.views import View


#region Usuario y Perfil

#Para los ids de suscripciones
import pymongo
from django.conf import settings
from datetime import datetime

def get_next_suscripcion_id():
    client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
    db = client[settings.DATABASES['default']['NAME']]
    pipeline = [
        {'$unwind': '$suscripciones'},
        {'$group': {'_id': None, 'max_id': {'$max': '$suscripciones.id_suscripcion'}}}
    ]
    result = list(db['Usuarios'].aggregate(pipeline))
    client.close()
    return (result[0]['max_id'] + 1) if result else 1

class RegistroUserView(CreateView):
    form_class = RegistroUsuarioForm
    template_name = 'user/registro.html'

    def form_valid(self, form):
        user = form.save(commit=False)
        max_id = Usuario.objects.aggregate(Max('usuario_id'))['usuario_id__max']
        user.usuario_id = (max_id + 1) if max_id is not None else 1
        user.save()

        try:
            client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
            db = client[settings.DATABASES['default']['NAME']]

            pipeline = [
                {'$unwind': '$suscripciones'},
                {'$group': {'_id': None, 'max_id': {'$max': '$suscripciones.id_suscripcion'}}}
            ]
            result = list(db['Usuarios'].aggregate(pipeline))
            next_sus_id = (result[0]['max_id'] + 1) if result else 1
            print(f"Próximo id_suscripcion: {next_sus_id}")

            suscripcion = {
                'id_suscripcion': next_sus_id,
                'tipo': 'free',
                'fecha_inicio': datetime.now(),
                'estado': 'activa'
            }
            resultado = db['Usuarios'].update_one(
                {'_id': user._id},
                {'$push': {'suscripciones': suscripcion}}
            )

            client.close()
        except Exception as e:
            print(f"ERROR en suscripcion: {e}")

        self.request.session['usuario_id'] = user.usuario_id
        return redirect('index')


class LoginView(FormView):
    template_name = 'user/login.html'
    form_class = LoginForm
    success_url = reverse_lazy('index')

    def dispatch(self, request, *args, **kwargs):
        if request.method == 'POST' and request.POST.get('logout') == 'true':
            return super().dispatch(request, *args, **kwargs)
        if 'usuario_id' in request.session:
            return redirect('index')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        usuario = form.user
        self.request.session['usuario_id'] = usuario.usuario_id
        return super().form_valid(form)

    def post(self, request, *args, **kwargs):
        if request.POST.get('logout') == 'true':
            request.session.flush()
            return redirect('login_usuario')
        return super().post(request, *args, **kwargs)


PRECIOS_PLAN = {
    'individual': 5.99,
    'duo': 7.99,
    'familiar': 9.99,
    'free': 0.00,
}

class UserProfileView(TemplateView):
    template_name = 'user/profile.html'

    def dispatch(self, request, *args, **kwargs):
        if 'usuario_id' not in request.session:
            return redirect('login_usuario')
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        usuario_id = self.request.session['usuario_id']
        usuario = Usuario.objects.get(usuario_id=usuario_id)
        context['usuario'] = usuario
        context['playlists'] = Playlist.objects.filter(usuario=usuario)

        # Cargar notificaciones y artistas seguidos desde MongoDB
        client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
        db = client[settings.DATABASES['default']['NAME']]

        notificaciones = list(db['Notificaciones'].find(
            {'usuario_id': usuario_id}
        ).sort('fecha', -1))  # más recientes primero
        notificaciones_limpias = []
        for notif in notificaciones:
            notif['id_str'] = str(notif['_id'])
            notificaciones_limpias.append(notif)
        context['notificaciones'] = notificaciones_limpias
        context['notificaciones_no_leidas'] = sum(1 for n in notificaciones if not n.get('leido', False))

        # Cargar artistas seguidos
        from voidsound.models import Artista
        artistas_seguidos_ids = usuario.artistas_seguidos or []
        if artistas_seguidos_ids:
            artistas_seguidos = list(Artista.objects.filter(artista_id__in=artistas_seguidos_ids))
        else:
            artistas_seguidos = []
        context['artistas_seguidos'] = artistas_seguidos

        # Para el panel admin: lista de artistas para crear notificaciones
        context['todos_artistas'] = list(Artista.objects.all())

        client.close()
        return context

    def post(self, request):
        accion = request.POST.get('accion')

        # --- Marcar notificación como leída ---
        if accion == 'marcar_leida':
            from bson import ObjectId
            notif_id_string = request.POST.get('notif_id')
            client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
            db = client[settings.DATABASES['default']['NAME']]
            db['Notificaciones'].update_one(
                {'_id': ObjectId(notif_id_string)},
                {'$set': {'leido': True}}
            )
            client.close()
            return redirect('profile')



        # --- Cambio de plan ---
        plan = request.POST.get('plan')
        if not plan or plan not in PRECIOS_PLAN:
            messages.error(request, "Plan inválido.")
            return redirect('profile')

        client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
        db = client[settings.DATABASES['default']['NAME']]
        usuario_id = request.session['usuario_id']

        usuario_doc = db['Usuarios'].find_one({'usuario_id': usuario_id})
        suscripciones = usuario_doc.get('suscripciones', [])

        # Inactivar todas las suscripciones activas
        db['Usuarios'].update_one(
            {'usuario_id': usuario_id},
            {'$set': {'suscripciones.$[].estado': 'inactiva'}}
        )

        # Buscar si ya existe una suscripción de ese tipo
        sus_existente = next((s for s in suscripciones if s['tipo'] == plan), None)

        if sus_existente:
            # Reactivar la existente
            db['Usuarios'].update_one(
                {'usuario_id': usuario_id, 'suscripciones.id_suscripcion': sus_existente['id_suscripcion']},
                {'$set': {'suscripciones.$.estado': 'activa'}}
            )
            suscripcion_id = sus_existente['id_suscripcion']
        else:
            # Crear nueva suscripción
            next_sus_id = get_next_suscripcion_id()
            nueva_sus = {
                'id_suscripcion': next_sus_id,
                'tipo': plan,
                'fecha_inicio': datetime.now(),
                'estado': 'activa'
            }
            if plan != 'free':
                nueva_sus['fecha_fin'] = datetime(datetime.now().year + 1, datetime.now().month, datetime.now().day)
            db['Usuarios'].update_one(
                {'usuario_id': usuario_id},
                {'$push': {'suscripciones': nueva_sus}}
            )
            suscripcion_id = next_sus_id

        # Actualizar tipo_usuario en Django y en Atlas
        Usuario.objects.filter(usuario_id=usuario_id).update(tipo_usuario=plan)
        db['Usuarios'].update_one(
            {'usuario_id': usuario_id},
            {'$set': {'tipo_usuario': plan}}
        )

        # Generar pago solo si no es free
        if plan != 'free':
            pipeline = [{'$group': {'_id': None, 'max_id': {'$max': '$pago_id'}}}]
            result = list(db['Pagos'].aggregate(pipeline))
            next_pago_id = (result[0]['max_id'] + 1) if result else 1

            pago = {
                'pago_id': next_pago_id,
                'monto': Decimal128(str(PRECIOS_PLAN[plan])),
                'fecha': datetime.now(),
                'estado': 'pendiente',
                'suscripcion_id': suscripcion_id
            }
            db['Pagos'].insert_one(pago)

        client.close()
        messages.success(request, f"Plan cambiado a {plan.capitalize()} correctamente.")
        return redirect('profile')


class EditUserView(UpdateView):
    model = Usuario
    template_name = 'user/edit.html'
    form_class = EditUserForm
    success_url = reverse_lazy('profile')

    def dispatch(self, request, *args, **kwargs):
        if 'usuario_id' not in request.session:
            return redirect('login_usuario')
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, queryset=None):
        return Usuario.objects.get(usuario_id=self.request.session["usuario_id"])


class DeleteUserView(DeleteView):
    model = Usuario
    template_name = 'user/delete.html'
    success_url = reverse_lazy('registrar_usuario')

    def dispatch(self, request, *args, **kwargs):
        if 'usuario_id' not in request.session:
            return redirect('login_usuario')
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, queryset=None):
        return Usuario.objects.get(usuario_id=self.request.session["usuario_id"])

    def form_valid(self, form):
        success_url = self.get_success_url()
        self.object.delete()
        self.request.session.flush()
        return redirect(success_url)

#endregion


#region Playlists

class ListaPlaylistsView(View):
    template_name = 'user/playlists.html'

    def dispatch(self, request, *args, **kwargs):
        if 'usuario_id' not in request.session:
            return redirect('login_usuario')
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        usuario_actual = Usuario.objects.get(usuario_id=request.session["usuario_id"])
        playlists = Playlist.objects.filter(usuario=usuario_actual)
        form = PlaylistForm()
        return render(request, self.template_name, {
            'playlists': playlists,
            'form': form,
            'usuario': usuario_actual
        })

    def post(self, request):
        usuario_actual = Usuario.objects.get(usuario_id=request.session["usuario_id"])
        form = PlaylistForm(request.POST)

        if form.is_valid():
            playlist = form.save(commit=False)
            playlist.usuario = usuario_actual

            max_id = Playlist.objects.aggregate(Max('playlist_id'))['playlist_id__max']
            playlist.playlist_id = (max_id + 1) if max_id is not None else 1
            playlist.save()
            return redirect('lista_playlists')

        playlists = Playlist.objects.filter(usuario=usuario_actual)
        return render(request, self.template_name, {
            'playlists': playlists,
            'form': form,
            'usuario': usuario_actual
        })


class ShowPlaylistdetailView(DetailView):
    model = Playlist
    template_name = 'user/playlist_detail.html'
    context_object_name = 'playlist'

    slug_field = 'playlist_id'
    slug_url_kwarg = 'pk'

    def get_object(self, queryset=None):
        return Playlist.objects.get(playlist_id=self.kwargs['pk'])

    def dispatch(self, request, *args, **kwargs):
        if 'usuario_id' not in request.session:
            return redirect('login_usuario')
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from voidsound.models import Cancion
        ids_en_playlist = self.object.canciones or []
        context['canciones'] = Cancion.objects.filter(id__in=ids_en_playlist)
        disponibles = Cancion.objects.filter(estado='activa').exclude(id__in=ids_en_playlist)
        context['form'] = AddCancionForm(canciones_disponibles=disponibles)
        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        action = request.POST.get('action')
        cancion_id = request.POST.get('cancion_id')

        if action == 'delete' and cancion_id:
            self.object.canciones = [c for c in self.object.canciones if c != cancion_id]
            self.object.save()
            messages.success(request, "Canción eliminada de la playlist.")
            return redirect('detalle_playlist', pk=self.object.playlist_id)

        ids_en_playlist = self.object.canciones or []
        disponibles = Cancion.objects.filter(estado='activa').exclude(id__in=ids_en_playlist)
        form = AddCancionForm(canciones_disponibles=disponibles, data=request.POST)
        if form.is_valid():
            cancion = form.cleaned_data['cancion']
            if cancion.id in self.object.canciones:
                messages.error(request, "Esta canción ya está en la playlist.")
            else:
                self.object.canciones.append(cancion.id)
                self.object.save()
                messages.success(request, "Canción añadida a la playlist.")
        return redirect('detalle_playlist', pk=self.object.playlist_id)

    def get_success_url(self):
        return reverse('detalle_playlist', kwargs={'pk': self.object.playlist_id})

class DeletePlaylistView(DeleteView):
    model = Playlist
    template_name = 'user/playlist_delete.html'
    success_url = reverse_lazy('lista_playlists')

    def dispatch(self, request, *args, **kwargs):
        if 'usuario_id' not in request.session:
            return redirect('login_usuario')
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, queryset=None):
        playlist = Playlist.objects.get(playlist_id=self.kwargs['pk'])
        if playlist.usuario.usuario_id != self.request.session['usuario_id']:
            raise PermissionError("No tienes permiso para borrar esta playlist.")
        return playlist

    def form_valid(self, form):
        success_url = self.get_success_url()
        self.object.delete()
        messages.success(self.request, "La playlist ha sido eliminada correctamente.")
        return redirect(success_url)

#endregion


class IndexView(View):
    template_name = 'user/index.html'

    def dispatch(self, request, *args, **kwargs):
        if 'usuario_id' not in request.session:
            return redirect('login_usuario')
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        usuario_actual = Usuario.objects.get(usuario_id=request.session["usuario_id"])

        canciones = Cancion.objects.filter(estado='activa').exclude(preview_url="").exclude(preview_url__isnull=True)

        artista_ids = [c.artista_id for c in canciones]
        artistas = {a.artista_id: a for a in Artista.objects.filter(artista_id__in=artista_ids)}

        for cancion in canciones:
            cancion.artista = artistas.get(cancion.artista_id)

        return render(request, self.template_name, {
            'canciones': canciones,
            'usuario': usuario_actual,
            'likes': usuario_actual.canciones_liked or [],
        })

    def post(self, request):
        usuario_actual = Usuario.objects.get(usuario_id=request.session["usuario_id"])

        # Leemos la acción enviada por el formulario
        accion = request.POST.get('accion')
        cancion_id = request.POST.get('cancion_id')

        #Play asíncrono
        if accion == 'reproduccion':
            if cancion_id:
                try:

                    max_id = Reproduccion.objects.all().count() + 1


                    Reproduccion.objects.create(
                        reproduccion_id=max_id,
                        usuario_id=usuario_actual.usuario_id,
                        cancion_id=cancion_id

                    )

                    print(f"🎵 Historial: Usuario {usuario_actual.usuario_id} escuchó {cancion_id} (ID: {max_id})")
                    return JsonResponse({'status': 'success', 'message': 'Reproducción registrada'})

                except Exception as e:
                    print(f"❌ Error al guardar en HistorialReproducciones: {e}")
                    return JsonResponse({'status': 'error', 'message': 'Error interno del servidor'}, status=500)

            return JsonResponse({'status': 'error', 'message': 'Falta el id de canción'}, status=400)

        # Favoritos
        elif accion == 'like':
            if cancion_id and cancion_id not in usuario_actual.canciones_liked:
                usuario_actual.canciones_liked.append(cancion_id)
                usuario_actual.save()
            return redirect('index')

        # Fallback por seguridad si mandan un POST extraño
        return redirect('index')



class LikesView(View):
    template_name = 'user/likes.html'

    def dispatch(self, request, *args, **kwargs):
        if 'usuario_id' not in request.session:
            return redirect('login_usuario')
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        usuario_actual = Usuario.objects.get(usuario_id=request.session["usuario_id"])
        likes = usuario_actual.canciones_liked
        canciones = Cancion.objects.filter(estado='activa').filter(id__in=likes)
        artista_ids = [c.artista_id for c in canciones]
        artistas = {a.artista_id: a for a in Artista.objects.filter(artista_id__in=artista_ids)}

        for cancion in canciones:
            cancion.artista = artistas.get(cancion.artista_id)
        return render(request, self.template_name,{
            'canciones': canciones,

    })

    def post(self, request):
        usuario_actual = Usuario.objects.get(usuario_id=request.session["usuario_id"])
        cancion_id = request.POST.get('cancion_id')
        if cancion_id and cancion_id in usuario_actual.canciones_liked:
            usuario_actual.canciones_liked = [c for c in usuario_actual.canciones_liked if c != cancion_id]
            usuario_actual.save()
        return redirect('likes')