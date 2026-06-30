from django import forms

from voidsound.models import Cancion
from .models import Usuario, Playlist


#region Usuario y Perfil
class RegistroUsuarioForm(forms.ModelForm):
    contraseña = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        label="Contraseña")

    class Meta:
        model = Usuario
        fields = ['nombre', 'email', 'contraseña']


class LoginForm(forms.Form):
    email = forms.EmailField(help_text=False, label=False, widget=forms.TextInput(
        attrs={'class': 'form-control', 'placeholder': 'Email'}))
    contraseña = forms.CharField(help_text=False, label=False, widget=forms.PasswordInput(
        attrs={'class': 'form-control', 'placeholder': 'Contraseña'}))

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get('email')
        contraseña = cleaned_data.get('contraseña')
        if email and contraseña:
            try:
                usuario = Usuario.objects.get(email=email, contraseña=contraseña)
                self.user = usuario
            except Usuario.DoesNotExist:
                raise forms.ValidationError("Correo o contraseña incorrectos")
        return cleaned_data


class EditUserForm(forms.ModelForm):
    nombre = forms.CharField(help_text=False, label=False, widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'Nombre'}))
    email = forms.EmailField(help_text=False, label=False, widget=forms.TextInput(
        attrs={'class': 'form-control', 'placeholder': 'Email'}))

    class Meta:
        model = Usuario
        fields = ['nombre', 'email']
#endregion


#region Playlists
class PlaylistForm(forms.ModelForm):
    nombre = forms.CharField(help_text=False, label=False, widget=forms.TextInput(
        attrs={'placeholder': 'Nombre de la playlist'}))

    class Meta:
        model = Playlist
        fields = ['nombre']


class AddCancionForm(forms.Form):
    cancion = forms.ModelChoiceField(
        queryset=Cancion.objects.none(),
        label='Canción',
        widget=forms.Select(attrs={'class': 'form-control'})
    )

    def __init__(self, canciones_disponibles=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if canciones_disponibles is not None:
            self.fields['cancion'].queryset = canciones_disponibles
#endregion
