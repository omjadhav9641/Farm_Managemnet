from django import forms
from .models import Land

class LandForm(forms.ModelForm):
    override_soil_type = forms.ChoiceField(
        choices=Land.SOIL_TYPE_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-control', 'id': 'id_override_soil_type'}),
        help_text="Advanced users only: Override the auto-detected soil type."
    )

    class Meta:
        model = Land
        fields = ['name', 'area', 'soil_type', 'location', 'latitude', 'longitude']
        widgets = {
            'soil_type': forms.TextInput(attrs={'readonly': 'readonly', 'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user and hasattr(self.user, 'farmerprofile'):
            detected = self.instance.get_detected_soil_type() if self.instance.pk else self.user.farmerprofile.lands.first().get_detected_soil_type() if self.user.farmerprofile.lands.exists() else {'soil_type': 'Loamy', 'confidence': 'Low', 'reason': 'Default'}
            self.fields['soil_type'].initial = detected['soil_type']
            self.fields['soil_type'].help_text = f"Auto-detected ({detected['confidence']} confidence): {detected['reason']}"
        else:
            self.fields['soil_type'].initial = 'Loamy'
            self.fields['soil_type'].help_text = "Default soil type (no data available)"

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.cleaned_data.get('override_soil_type'):
            instance.soil_type = self.cleaned_data['override_soil_type']
        if commit:
            instance.save()
        return instance