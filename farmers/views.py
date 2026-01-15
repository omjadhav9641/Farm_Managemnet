from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import DetailView, CreateView, UpdateView, ListView
from django.urls import reverse_lazy
from .models import FarmerProfile, Land
from .forms import LandForm

class FarmerProfileView(LoginRequiredMixin, DetailView):
    model = FarmerProfile
    template_name = 'farmers/profile.html'

    def get(self, request, *args, **kwargs):
        try:
            return super().get(request, *args, **kwargs)
        except:
            return redirect('farmers:profile_create')

    def get_object(self):
        return get_object_or_404(FarmerProfile, user=self.request.user)

class FarmerProfileCreateView(LoginRequiredMixin, CreateView):
    model = FarmerProfile
    fields = ['phone', 'address', 'farm_size']
    template_name = 'farmers/profile_form.html'
    success_url = reverse_lazy('farmers:profile')

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)

class FarmerProfileUpdateView(LoginRequiredMixin, UpdateView):
    model = FarmerProfile
    fields = ['phone', 'address', 'farm_size']
    template_name = 'farmers/profile_form.html'
    success_url = reverse_lazy('farmers:profile')

    def get_object(self):
        return get_object_or_404(FarmerProfile, user=self.request.user)

class LandListView(LoginRequiredMixin, ListView):
    model = Land
    template_name = 'farmers/land_list.html'

    def get_queryset(self):
        return Land.objects.filter(farmer__user=self.request.user)

class LandCreateView(LoginRequiredMixin, CreateView):
    model = Land
    form_class = LandForm
    template_name = 'farmers/land_form.html'
    success_url = reverse_lazy('farmers:land_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        farmer_profile = get_object_or_404(FarmerProfile, user=self.request.user)
        form.instance.farmer = farmer_profile
        return super().form_valid(form)

class LandUpdateView(LoginRequiredMixin, UpdateView):
    model = Land
    form_class = LandForm
    template_name = 'farmers/land_form.html'
    success_url = reverse_lazy('farmers:land_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def get_queryset(self):
        return Land.objects.filter(farmer__user=self.request.user)
