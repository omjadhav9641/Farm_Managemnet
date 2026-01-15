from django.urls import path
from . import views

app_name = 'farmers'

urlpatterns = [
    path('profile/', views.FarmerProfileView.as_view(), name='profile'),
    path('profile/create/', views.FarmerProfileCreateView.as_view(), name='profile_create'),
    path('profile/update/', views.FarmerProfileUpdateView.as_view(), name='profile_update'),
    path('lands/', views.LandListView.as_view(), name='land_list'),
    path('lands/create/', views.LandCreateView.as_view(), name='land_create'),
    path('lands/<int:pk>/update/', views.LandUpdateView.as_view(), name='land_update'),
]