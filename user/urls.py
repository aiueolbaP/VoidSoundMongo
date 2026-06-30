from django.urls import path
from . import views

urlpatterns = [
    path('registro/', views.RegistroUserView.as_view(), name='registrar_usuario'),
    path('login/', views.LoginView.as_view(), name='login_usuario'),
    path('profile/', views.UserProfileView.as_view(), name='profile'),
    path('editprofile/', views.EditUserView.as_view(), name='edit_profile'),
    path('deleteprofile/', views.DeleteUserView.as_view(), name='delete_profile'),
    path('playlists/', views.ListaPlaylistsView.as_view(), name='lista_playlists'),
    path('playlists/<str:pk>/', views.ShowPlaylistdetailView.as_view(), name='detalle_playlist'),
    path('playlist/delete/<str:pk>/', views.DeletePlaylistView.as_view(), name='delete_playlist'),
    path('inicio/', views.IndexView.as_view(), name='index'),

    path('likes/', views.LikesView.as_view(), name='likes'),
]
