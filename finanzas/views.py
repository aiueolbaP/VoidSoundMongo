from django.db.models import Max
from django.urls import reverse_lazy
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from .models import Pago
from .forms import PagoForm
import pymongo
from django.conf import settings

# === CRUD PAGOS ===
class PagoListView(ListView):
    model = Pago
    context_object_name = 'pagos'
    template_name = 'pago_list.html'

    def get(self, request, *args, **kwargs):
        self.object_list = self.get_queryset()
        pagos = list(Pago.objects.all())

        client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
        db = client[settings.DATABASES['default']['NAME']]

        for pago in pagos:
            usuario = db['Usuarios'].find_one(
                {'suscripciones.id_suscripcion': pago.suscripcion_id},
                {'nombre': 1, 'suscripciones': 1}
            )
            if usuario:
                pago.usuario_nombre = usuario['nombre']
                # En el array consigue las suscripciones que encajen con el id del pago
                suscripcion = next(
                    (s for s in usuario.get('suscripciones', []) if s['id_suscripcion'] == pago.suscripcion_id),
                    None
                )
                pago.tipo_suscripcion = suscripcion['tipo'] if suscripcion else 'Desconocido'
            else:
                pago.usuario_nombre = 'Desconocido'
                pago.tipo_suscripcion = 'Desconocido'

        context = self.get_context_data(pagos=pagos)
        return self.render_to_response(context)




class PagoDetailView(DetailView):
    model = Pago

    def get_object(self, queryset=None):
        return Pago.objects.get(pago_id=self.kwargs['pk'])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        pago = self.object

        client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
        db = client[settings.DATABASES['default']['NAME']]

        usuario = db['Usuarios'].find_one(
            {'suscripciones.id_suscripcion': pago.suscripcion_id},
            {'nombre': 1, 'suscripciones': 1}
        )
        if usuario:
            context['usuario_nombre'] = usuario['nombre']
            suscripcion = next(
                (s for s in usuario.get('suscripciones', []) if s['id_suscripcion'] == pago.suscripcion_id),
                None
            )
            context['tipo_suscripcion'] = suscripcion['tipo'] if suscripcion else 'Desconocido'
        else:
            context['usuario_nombre'] = 'Desconocido'
            context['tipo_suscripcion'] = 'Desconocido'

        client.close()
        return context


class PagoUpdateView(UpdateView):
    model = Pago
    form_class = PagoForm
    success_url = reverse_lazy('pago_list')
    def get_object(self, queryset=None):
        return Pago.objects.get(pago_id=self.kwargs['pk'])


class PagoDeleteView(DeleteView):
    model = Pago
    success_url = reverse_lazy('pago_list')
    def get_object(self, queryset=None):
        return Pago.objects.get(pago_id=self.kwargs['pk'])


# === REPORTES Y EXPORTACIÓN DE PAGOS ===
import csv
from django.http import HttpResponse
from django.views.generic import TemplateView

class ExportPagosCSVView(TemplateView):
    def get(self, request, *args, **kwargs):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="reporte_pagos.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['ID Pago', 'Monto', 'Fecha', 'Estado', 'Suscripcion ID', 'Usuario Nombre', 'Plan'])
        
        pagos = list(Pago.objects.all())
        
        client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
        db = client[settings.DATABASES['default']['NAME']]
        
        for pago in pagos:
            usuario = db['Usuarios'].find_one(
                {'suscripciones.id_suscripcion': pago.suscripcion_id},
                {'nombre': 1, 'suscripciones': 1}
            )
            if usuario:
                usuario_nombre = usuario['nombre']
                suscripcion = next(
                    (s for s in usuario.get('suscripciones', []) if s['id_suscripcion'] == pago.suscripcion_id),
                    None
                )
                tipo_suscripcion = suscripcion['tipo'] if suscripcion else 'Desconocido'
            else:
                usuario_nombre = 'Desconocido'
                tipo_suscripcion = 'Desconocido'
                
            writer.writerow([pago.pago_id, pago.monto, pago.fecha.strftime('%Y-%m-%d %H:%M') if pago.fecha else '', pago.estado, pago.suscripcion_id, usuario_nombre, tipo_suscripcion])
            
        client.close()
        return response

class PagoReportPrintView(TemplateView):
    template_name = 'finanzas/pago_report_print.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        pagos = list(Pago.objects.all())
        
        client = pymongo.MongoClient(settings.DATABASES['default']['CLIENT']['host'])
        db = client[settings.DATABASES['default']['NAME']]
        
        total_monto = 0
        for pago in pagos:
            usuario = db['Usuarios'].find_one(
                {'suscripciones.id_suscripcion': pago.suscripcion_id},
                {'nombre': 1, 'suscripciones': 1}
            )
            if usuario:
                pago.usuario_nombre = usuario['nombre']
                suscripcion = next(
                    (s for s in usuario.get('suscripciones', []) if s['id_suscripcion'] == pago.suscripcion_id),
                    None
                )
                pago.tipo_suscripcion = suscripcion['tipo'] if suscripcion else 'Desconocido'
            else:
                pago.usuario_nombre = 'Desconocido'
                pago.tipo_suscripcion = 'Desconocido'
            total_monto += float(str(pago.monto)) if hasattr(pago.monto, 'to_decimal') else float(pago.monto)
            
        client.close()
        context['pagos'] = pagos
        context['total_monto'] = total_monto
        return context


# === REPORTES Y CÁLCULO DE REGALÍAS ===
from .models import Regalia
from voidsound.models import Artista, Cancion
from django.utils import timezone
from datetime import datetime
from decimal import Decimal
from django.shortcuts import redirect

class RegaliaListView(TemplateView):
    template_name = 'finanzas/regalia_list.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        regalias = list(Regalia.objects.all())
        artistas = {a.artista_id: a.nombre for a in Artista.objects.all()}
        
        for reg in regalias:
            reg.artista_nombre = artistas.get(reg.artista_id, f'Artista {reg.artista_id}')
            
        context['regalias'] = regalias
        return context
        
    def post(self, request, *args, **kwargs):
        periodo = request.POST.get('periodo') # e.g. "2026-06"
        if not periodo:
            return redirect('regalia_report_list') # Redirect to list
            
        from user.models import Reproduccion
        
        # 1. Obtener todos los artistas
        artistas = Artista.objects.all()
        
        # Tasa de pago fija por reproduccion: $0.02
        tasa = Decimal('0.02')
        
        for artista in artistas:
            # Encontrar canciones de este artista
            canciones = Cancion.objects.filter(artista_id=artista.artista_id)
            cancion_ids = [c.id for c in canciones]
            
            # Contar reproducciones en este periodo
            try:
                from datetime import datetime
                import calendar

                year, month = map(int, periodo.split('-'))
                fecha_inicio = datetime(year, month, 1)
                ultimo_dia = calendar.monthrange(year, month)[1]
                fecha_fin = datetime(year, month, ultimo_dia, 23, 59, 59)

                reproducciones = Reproduccion.objects.filter(
                    cancion_id__in=cancion_ids,
                    fecha__gte=fecha_inicio,
                    fecha__lte=fecha_fin
                )
                total_repros = reproducciones.count()
            except Exception as e:
                print(f"Error filtering plays for {artista.nombre}: {e}")
                total_repros = 0
                
            monto_pagar = Decimal(total_repros) * tasa
            
            # Buscar si ya existe una regalía para este artista en este periodo
            # Para evitar duplicados en MongoDB con Djongo
            regalia_existente = Regalia.objects.filter(artista_id=artista.artista_id, periodo=periodo).first()
            if regalia_existente:
                regalia_existente.total_reproducciones = total_repros
                regalia_existente.monto_pagar = monto_pagar
                regalia_existente.fecha_procesado = timezone.now()
                regalia_existente.save()
            else:
                # Obtener el próximo ID entero único para regalia_id si es necesario o autoincremental
                # Pero en Regalia no definimos un regalia_id como integer obligatorio, sólo _id.
                # Vamos a crear una regalia nueva
                Regalia.objects.create(
                    artista_id=artista.artista_id,
                    periodo=periodo,
                    total_reproducciones=total_repros,
                    monto_pagar=monto_pagar,
                    estado='pendiente',
                    fecha_procesado=timezone.now()
                )
            
        return redirect('regalia_report_list')

class ExportRegaliasCSVView(TemplateView):
    def get(self, request, *args, **kwargs):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="reporte_regalias.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['ID Artista', 'Nombre Artista', 'Periodo', 'Total Reproducciones', 'Monto a Pagar', 'Estado', 'Fecha Procesado'])
        
        regalias = list(Regalia.objects.all())
        artistas = {a.artista_id: a.nombre for a in Artista.objects.all()}
        
        for reg in regalias:
            artista_nombre = artistas.get(reg.artista_id, 'Desconocido')
            writer.writerow([
                reg.artista_id,
                artista_nombre,
                reg.periodo,
                reg.total_reproducciones,
                reg.monto_pagar,
                reg.estado,
                reg.fecha_procesado.strftime('%Y-%m-%d %H:%M') if reg.fecha_procesado else ''
            ])
            
        return response

class RegaliaReportPrintView(TemplateView):
    template_name = 'finanzas/regalia_report_print.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        regalias = list(Regalia.objects.all())
        artistas = {a.artista_id: a.nombre for a in Artista.objects.all()}
        
        total_monto = 0
        for reg in regalias:
            reg.artista_nombre = artistas.get(reg.artista_id, f'Artista {reg.artista_id}')

            total_monto += float(str(reg.monto_pagar)) if hasattr(reg.monto_pagar, 'to_decimal') else float(reg.monto_pagar)
            
        context['regalias'] = regalias
        context['total_monto'] = total_monto
        return context