from django import forms
from .models import Artista, Cancion



class ArtistaForm(forms.ModelForm):
    class Meta:
        model = Artista
        fields = ['nombre', 'pais']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'pais': forms.TextInput(attrs={'class': 'form-control'}),
        }


class CancionForm(forms.ModelForm):
    genero = forms.CharField(
        required=False,
        widget=forms.HiddenInput(),
        initial='[]'
    )

    class Meta:
        model = Cancion
        fields = ['id', 'nombre', 'duracion', 'estado', 'genero']
        widgets = {
            'id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'ID Spotify (ej. 4iV5W9uYEdYUVa79Axb7Rh)'}),
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'duracion': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Duración en segundos'}),
            'estado': forms.Select(attrs={'class': 'form-control'}),
        }

    def clean_genero(self):
        import json
        valor = self.cleaned_data.get('genero', '[]')
        try:
            parsed = json.loads(valor)
            if not isinstance(parsed, list):
                raise forms.ValidationError("Formato inválido.")
            return parsed
        except json.JSONDecodeError:
            raise forms.ValidationError("Formato inválido.")