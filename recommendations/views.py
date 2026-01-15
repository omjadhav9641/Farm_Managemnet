from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from django.views import View
from .utils.report import generate_soil_report
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, TemplateView
from django.contrib import messages
from django.db.models import Q
from .models import FertilizerRecommendation, CropRecommendation
from farmers.models import Land
from soil.models import SoilData
from crops.models import Crop
from datetime import date
from decimal import Decimal
from xhtml2pdf import pisa
from io import BytesIO

class RecommendationHomeView(LoginRequiredMixin, TemplateView):
    template_name = 'recommendations/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['lands'] = Land.objects.filter(farmer__user=self.request.user)
        return context

class GenerateRecommendationsView(LoginRequiredMixin, TemplateView):
    template_name = 'recommendations/results.html'

    def get(self, request, *args, **kwargs):
        land_id = request.GET.get('land')
        if not land_id:
            messages.error(request, 'Please select a land parcel.')
            return redirect('recommendations:home')

        try:
            land = Land.objects.get(id=land_id, farmer__user=request.user)
        except Land.DoesNotExist:
            messages.error(request, 'Land not found.')
            return redirect('recommendations:home')

        # Get latest soil data for the land
        soil_data = SoilData.objects.filter(land=land).order_by('-date_tested').first()
        if not soil_data:
            messages.warning(request, f'No soil data found for {land.name}. Please add soil test data first.')
            return redirect('farmers:land_list')

        # Generate recommendations
        fertilizer_recs = self.generate_fertilizer_recommendations(land, soil_data)
        crop_recs = self.generate_crop_recommendations(land, soil_data)

        context = {
            'land': land,
            'soil_data': soil_data,
            'fertilizer_recommendations': fertilizer_recs,
            'crop_recommendations': crop_recs,
        }

        return self.render_to_response(context)

    def generate_fertilizer_recommendations(self, land, soil_data):
        """Generate fertilizer recommendations based on soil data and crop requirements with AI-like analysis"""
        recommendations = []

        # Get all crops
        crops = Crop.objects.all()

        for crop in crops:
            # Calculate deficiencies with more sophisticated analysis
            n_current = soil_data.nitrogen
            p_current = soil_data.phosphorus
            k_current = soil_data.potassium

            n_required = crop.nitrogen_requirement
            p_required = crop.phosphorus_requirement
            k_required = crop.potassium_requirement

            # Calculate deficiencies (ensure non-negative)
            n_deficiency = max(Decimal('0'), n_required - n_current)
            p_deficiency = max(Decimal('0'), p_required - p_current)
            k_deficiency = max(Decimal('0'), k_required - k_current)

            # Only recommend if there are significant deficiencies (>10% of requirement)
            total_deficiency = n_deficiency + p_deficiency + k_deficiency
            if total_deficiency > (n_required + p_required + k_required) * Decimal('0.1'):
                # Calculate recommended amounts with intelligent buffering
                # Use different buffers based on deficiency severity
                if n_deficiency > n_required * Decimal('0.5'):  # Severe deficiency
                    n_buffer = Decimal('1.3')
                elif n_deficiency > n_required * Decimal('0.2'):  # Moderate deficiency
                    n_buffer = Decimal('1.2')
                else:  # Mild deficiency
                    n_buffer = Decimal('1.1')

                if p_deficiency > p_required * Decimal('0.5'):
                    p_buffer = Decimal('1.3')
                elif p_deficiency > p_required * Decimal('0.2'):
                    p_buffer = Decimal('1.2')
                else:
                    p_buffer = Decimal('1.1')

                if k_deficiency > k_required * Decimal('0.5'):
                    k_buffer = Decimal('1.3')
                elif k_deficiency > k_required * Decimal('0.2'):
                    k_buffer = Decimal('1.2')
                else:
                    k_buffer = Decimal('1.1')

                n_rec = n_deficiency * n_buffer
                p_rec = p_deficiency * p_buffer
                k_rec = k_deficiency * k_buffer

                # Determine fertilizer type recommendations
                fertilizer_suggestions = []
                if n_rec > 0:
                    fertilizer_suggestions.append(f"Urea or Ammonium Sulphate for Nitrogen ({n_rec:.1f} kg/acre)")
                if p_rec > 0:
                    fertilizer_suggestions.append(f"Single Super Phosphate or DAP for Phosphorus ({p_rec:.1f} kg/acre)")
                if k_rec > 0:
                    fertilizer_suggestions.append(f"Muriate of Potash for Potassium ({k_rec:.1f} kg/acre)")

                recommendations.append({
                    'crop': crop,
                    'nitrogen_recommended': round(n_rec, 2),
                    'phosphorus_recommended': round(p_rec, 2),
                    'potassium_recommended': round(k_rec, 2),
                    'fertilizer_suggestions': fertilizer_suggestions,
                    'notes': f"Soil Analysis: N={n_current}, P={p_current}, K={k_current} ppm. "
                           f"Crop Requirements: N={n_required}, P={p_required}, K={k_required} kg/acre. "
                           f"Deficiencies addressed with intelligent buffering based on severity."
                })

        # Sort by total fertilizer requirement (most needed first)
        recommendations.sort(key=lambda x: x['nitrogen_recommended'] + x['phosphorus_recommended'] + x['potassium_recommended'], reverse=True)
        return recommendations[:5]  # Limit to top 5 recommendations

    def generate_crop_recommendations(self, land, soil_data):
        """Generate crop recommendations based on soil conditions with advanced AI-like analysis"""
        recommendations = []

        # Get all crops
        crops = Crop.objects.all()

        for crop in crops:
            score = Decimal('0')
            reasons = []
            penalties = []

            # Advanced pH compatibility analysis
            ph_diff = abs(soil_data.ph_level - ((crop.optimal_ph_min + crop.optimal_ph_max) / 2))
            if ph_diff <= Decimal('0.2'):
                score += Decimal('4')
                reasons.append("Excellent pH match for optimal growth")
            elif ph_diff <= Decimal('0.5'):
                score += Decimal('3')
                reasons.append("Good pH compatibility")
            elif ph_diff <= Decimal('1.0'):
                score += Decimal('2')
                reasons.append("Acceptable pH range")
            else:
                score += Decimal('1')
                penalties.append("pH may require adjustment")

            # Nutrient availability analysis with weighted scoring
            n_availability = min(Decimal('1'), soil_data.nitrogen / crop.nitrogen_requirement) if crop.nitrogen_requirement > 0 else Decimal('1')
            p_availability = min(Decimal('1'), soil_data.phosphorus / crop.phosphorus_requirement) if crop.phosphorus_requirement > 0 else Decimal('1')
            k_availability = min(Decimal('1'), soil_data.potassium / crop.potassium_requirement) if crop.potassium_requirement > 0 else Decimal('1')

            nutrient_score = (n_availability + p_availability + k_availability) / 3
            score += nutrient_score * Decimal('3')

            if nutrient_score >= Decimal('0.8'):
                reasons.append("Excellent nutrient availability")
            elif nutrient_score >= Decimal('0.6'):
                reasons.append("Good nutrient levels")
            elif nutrient_score >= Decimal('0.4'):
                reasons.append("Moderate nutrient availability - may need supplementation")
            else:
                penalties.append("Significant nutrient deficiencies expected")

            # Soil type compatibility (basic analysis)
            soil_type = land.soil_type.lower()
            if 'clay' in soil_type and crop.name.lower() in ['rice', 'wheat', 'sugarcane']:
                score += Decimal('1')
                reasons.append("Well-suited for clay soil conditions")
            elif 'sandy' in soil_type and crop.name.lower() in ['groundnut', 'cotton', 'maize']:
                score += Decimal('1')
                reasons.append("Suitable for sandy soil conditions")
            elif 'loamy' in soil_type:
                score += Decimal('1')
                reasons.append("Loamy soil provides good drainage and fertility")

            # Moisture analysis
            moisture_score = Decimal('0')
            if soil_data.moisture >= 25 and soil_data.moisture <= 35:
                moisture_score = Decimal('1')
                reasons.append("Optimal soil moisture for growth")
            elif soil_data.moisture >= 20 and soil_data.moisture <= 40:
                moisture_score = Decimal('0.8')
                reasons.append("Acceptable moisture levels")
            else:
                penalties.append("Moisture levels may need monitoring")

            score += moisture_score

            # Seasonal suitability with current date awareness
            current_month = date.today().month
            season_bonus = Decimal('0')

            if crop.season == 'kharif':
                if current_month in [6, 7, 8, 9, 10]:  # Peak kharif season
                    season_bonus = Decimal('2')
                    reasons.append("Perfect timing for kharif season")
                elif current_month in [5, 11]:  # Early/late kharif
                    season_bonus = Decimal('1')
                    reasons.append("Acceptable timing for kharif crop")
                else:
                    penalties.append("Not ideal season for kharif crop")

            elif crop.season == 'rabi':
                if current_month in [11, 12, 1, 2, 3]:  # Peak rabi season
                    season_bonus = Decimal('2')
                    reasons.append("Perfect timing for rabi season")
                elif current_month in [10, 4]:  # Early/late rabi
                    season_bonus = Decimal('1')
                    reasons.append("Acceptable timing for rabi crop")
                else:
                    penalties.append("Not ideal season for rabi crop")

            elif crop.season == 'zaid':
                if current_month in [3, 4, 5]:  # Zaid season
                    season_bonus = Decimal('2')
                    reasons.append("Perfect timing for zaid season")
                else:
                    penalties.append("Not zaid season")

            score += season_bonus

            # Climate and regional considerations (simplified)
            # This could be enhanced with actual weather data
            reasons.append(f"Recommended for {crop.season} season cultivation")

            # Only recommend crops with good overall scores
            if score >= Decimal('2'):
                final_score = int(score)
                all_reasons = reasons + [f"Note: {penalty}" for penalty in penalties]

                recommendations.append({
                    'crop': crop,
                    'score': final_score,
                    'suitability': 'Excellent' if final_score >= 9 else 'Good' if final_score >= 7 else 'Fair',
                    'reason': '; '.join(all_reasons),
                    'estimated_yield': f"High potential ({crop.name} typically yields well in these conditions)" if score >= 8 else f"Moderate potential (optimize conditions for better yield)"
                })

        # Sort by score and return top recommendations
        recommendations.sort(key=lambda x: x['score'], reverse=True)
        return recommendations[:6]  # Return top 6 crop recommendations

class FertilizerRecommendationListView(LoginRequiredMixin, ListView):
    model = FertilizerRecommendation
    template_name = 'recommendations/fertilizer_list.html'

    def get_queryset(self):
        return FertilizerRecommendation.objects.filter(land__farmer__user=self.request.user)


class GenerateReportView(LoginRequiredMixin, View):
    """Generates a downloadable HTML soil report for a selected land parcel."""

    def get(self, request, *args, **kwargs):
        land_id = request.GET.get('land')
        if not land_id:
            messages.error(request, 'Please select a land parcel to generate report.')
            return redirect('recommendations:home')

        try:
            land = Land.objects.get(id=land_id, farmer__user=request.user)
        except Land.DoesNotExist:
            messages.error(request, 'Land not found.')
            return redirect('recommendations:home')

        soil_data = SoilData.objects.filter(land=land).order_by('-date_tested').first()
        if not soil_data:
            messages.warning(request, f'No soil data found for {land.name}. Please add soil test data first.')
            return redirect('farmers:land_list')

        # Prepare soil params for the report generator
        soil_params = {
            'ph': getattr(soil_data, 'ph_level', None),
            'nitrogen': getattr(soil_data, 'nitrogen', None),
            'phosphorus': getattr(soil_data, 'phosphorus', None),
            'potassium': getattr(soil_data, 'potassium', None),
            'organic_carbon': getattr(soil_data, 'organic_carbon', None),
            'moisture': getattr(soil_data, 'moisture', None),
        }

        # Use existing crop recommendation logic to populate predicted crops
        # Instantiate the recommendations generator to reuse its method
        generator = GenerateRecommendationsView()
        crop_recs = generator.generate_crop_recommendations(land, soil_data)

        predicted_crops = []
        for rec in crop_recs:
            crop_obj = rec.get('crop')
            if crop_obj:
                predicted_crops.append({
                    'name': crop_obj.name,
                    'season': getattr(crop_obj, 'season', 'N/A'),
                    'requirements': {
                        'nitrogen': getattr(crop_obj, 'nitrogen_requirement', None),
                        'phosphorus': getattr(crop_obj, 'phosphorus_requirement', None),
                        'potassium': getattr(crop_obj, 'potassium_requirement', None),
                    }
                })
            else:
                # fallback if structure differs
                predicted_crops.append({'name': rec.get('name', 'Unknown'), 'season': rec.get('season', 'N/A')})

        # Generate HTML report
        farmer_id = getattr(land.farmer.user, 'username', getattr(land.farmer, 'id', 'Unknown'))
        farm_id = land.id
        html_content = generate_soil_report(farmer_id=farmer_id, farm_id=farm_id, soil_params=soil_params, predicted_crops=predicted_crops)

        # Convert HTML to PDF
        try:
            # Create PDF buffer
            pdf_buffer = BytesIO()

            # Convert HTML to PDF using xhtml2pdf
            pisa_status = pisa.CreatePDF(
                html_content,           # HTML content
                dest=pdf_buffer,        # PDF buffer
                encoding='utf-8'        # Encoding
            )

            # Check for errors
            if pisa_status.err:
                raise Exception("PDF generation failed with errors")

            # Get PDF content
            pdf_bytes = pdf_buffer.getvalue()
            pdf_buffer.close()

            # Return PDF response
            filename = f"soil_report_{farm_id}.pdf"
            response = HttpResponse(pdf_bytes, content_type='application/pdf')
            response["Content-Disposition"] = f'attachment; filename="{filename}"'
            return response

        except Exception as e:
            # If PDF generation fails, return HTML with error message
            error_message = f"""
            <div style="color: red; padding: 20px; border: 2px solid red; margin: 20px; border-radius: 5px;">
                <h3>PDF Generation Error</h3>
                <p>Unable to generate PDF report. Error: {str(e)}</p>
                <p>Please try again or contact support.</p>
                <hr>
                <p><strong>Alternative:</strong> The report data is available below in HTML format.</p>
            </div>
            {html_content}
            """
            filename = f"soil_report_{farm_id}.html"
            response = HttpResponse(error_message, content_type='text/html; charset=utf-8')
            response["Content-Disposition"] = f'attachment; filename="{filename}"'
            return response

class CropRecommendationListView(LoginRequiredMixin, ListView):
    model = CropRecommendation
    template_name = 'recommendations/crop_list.html'

    def get_queryset(self):
        return CropRecommendation.objects.filter(land__farmer__user=self.request.user)
