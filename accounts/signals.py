from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import CustomUser
from farmers.models import FarmerProfile

@receiver(post_save, sender=CustomUser)
def create_farmer_profile(sender, instance, created, **kwargs):
    if created and instance.role == 'farmer':
        FarmerProfile.objects.create(user=instance, farm_size=instance.farm_size)