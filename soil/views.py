from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, CreateView, UpdateView, DetailView
from django.urls import reverse_lazy
from django.forms import DateInput
from .models import SoilData
from farmers.models import Land

class SoilDataListView(LoginRequiredMixin, ListView):
    model = SoilData
    template_name = 'soil/soil_list.html'

    def get_queryset(self):
        return SoilData.objects.filter(land__farmer__user=self.request.user)

class SoilDataCreateView(LoginRequiredMixin, CreateView):
    model = SoilData
    fields = ['land', 'date_tested', 'ph_level', 'nitrogen', 'phosphorus', 'potassium', 'moisture', 'notes']
    template_name = 'soil/soil_form.html'
    success_url = reverse_lazy('soil:list')

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields['land'].queryset = Land.objects.filter(farmer__user=self.request.user)
        form.fields['date_tested'].widget = DateInput(attrs={'type': 'date'})
        return form

    def get(self, request, *args, **kwargs):
        # Check if user has any lands
        if not Land.objects.filter(farmer__user=self.request.user).exists():
            from django.contrib import messages
            messages.warning(request, 'You need to add land details first before adding soil data. Please visit your profile to add lands.')
            return redirect('farmers:land_list')
        return super().get(request, *args, **kwargs)

class SoilDataDetailView(LoginRequiredMixin, DetailView):
    model = SoilData
    template_name = 'soil/soil_detail.html'

    def get_queryset(self):
        return SoilData.objects.filter(land__farmer__user=self.request.user)

class SoilDataUpdateView(LoginRequiredMixin, UpdateView):
    model = SoilData
    fields = ['land', 'date_tested', 'ph_level', 'nitrogen', 'phosphorus', 'potassium', 'moisture', 'notes']
    template_name = 'soil/soil_form.html'
    success_url = reverse_lazy('soil:list')

    def get_queryset(self):
        return SoilData.objects.filter(land__farmer__user=self.request.user)

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields['land'].queryset = Land.objects.filter(farmer__user=self.request.user)
        form.fields['date_tested'].widget = DateInput(attrs={'type': 'date'})
        return form
