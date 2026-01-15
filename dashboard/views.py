from django.shortcuts import render
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView
from django.db.models import Count, Sum
from farmers.models import FarmerProfile
from orders.models import Order
from inventory.models import Product

class HomeView(LoginRequiredMixin, TemplateView):
    template_name = 'dashboard/home.html'

class AdminDashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'dashboard/admin.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.role in ['admin', 'agronomist']:
            context['farmer_count'] = FarmerProfile.objects.count()
            context['order_count'] = Order.objects.count()
            context['total_sales'] = Order.objects.aggregate(Sum('total_amount'))['total_amount__sum'] or 0
            context['low_stock_products'] = Product.objects.filter(stock_quantity__lte=models.F('reorder_level'))
        return context
