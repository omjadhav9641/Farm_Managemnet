from django.db import models
from django.conf import settings

class FarmerProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    phone = models.CharField(max_length=15, blank=True)
    address = models.TextField(blank=True)
    farm_size = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Farm size in acres"
    )

    def __str__(self):
        return f"{self.user.username}'s Profile"


class Land(models.Model):
    SOIL_TYPE_CHOICES = [
        ('Sandy', 'Sandy'),
        ('Clay', 'Clay'),
        ('Loamy', 'Loamy'),
        ('Silty', 'Silty'),
        ('Peaty', 'Peaty'),
        ('Saline', 'Saline'),
    ]

    farmer = models.ForeignKey(FarmerProfile, on_delete=models.CASCADE, related_name='lands')
    name = models.CharField(max_length=100)
    area = models.DecimalField(max_digits=10, decimal_places=2, help_text="Area in acres")
    soil_type = models.CharField(max_length=50, choices=SOIL_TYPE_CHOICES, default='Loamy')
    location = models.CharField(max_length=100)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    def __str__(self):
        return f"{self.name} - {self.farmer.user.username}"

    def get_detected_soil_type(self):
        """Return detected soil type info based on farmer's historical data."""
        from .utils import detect_soil_type
        return detect_soil_type(farmer_profile=self.farmer)
