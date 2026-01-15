from django.urls import path
from . import views

app_name = 'recommendations'

urlpatterns = [
    path('', views.RecommendationHomeView.as_view(), name='home'),
    path('generate/', views.GenerateRecommendationsView.as_view(), name='generate'),
    path('report/', views.GenerateReportView.as_view(), name='report'),
    path('fertilizer/', views.FertilizerRecommendationListView.as_view(), name='fertilizer_list'),
    path('crop/', views.CropRecommendationListView.as_view(), name='crop_list'),
]