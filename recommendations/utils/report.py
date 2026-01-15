from decimal import Decimal, InvalidOperation
from datetime import date
from django.template.loader import render_to_string

# Production-ready, modular report generator for soil health
# Usage: call generate_soil_report(...) to get an HTML string ready to render/send

# Default ideal ranges (conservative, agriculturally common)
IDEAL_RANGES = {
    'ph': (Decimal('6.0'), Decimal('7.5')),
    'nitrogen': (Decimal('40'), Decimal('80')),   # kg/ha (conservative band)
    'phosphorus': (Decimal('20'), Decimal('40')),
    'potassium': (Decimal('25'), Decimal('50')),
    'organic_carbon': (Decimal('0.5'), Decimal('2.0')),  # %
    'moisture': (Decimal('15'), Decimal('35')),  # % volumetric (general range)
}

# Safety caps for fertilizer suggestions (per hectare)
SAFETY_CAPS = {
    'urea_kg_per_ha': Decimal('300'),
    'dap_kg_per_ha': Decimal('250'),
    'mop_kg_per_ha': Decimal('250'),
}


def _to_decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _status_for(param_key, observed):
    """Return status label and ideal range for a parameter"""
    ideal = IDEAL_RANGES.get(param_key)
    if ideal is None or observed is None:
        return 'Unknown', ('N/A', 'N/A')

    low, high = ideal
    if observed < low:
        return 'Low', (str(low), str(high))
    if observed > high:
        return 'High', (str(low), str(high))
    # within ideal: check closeness
    mid = (low + high) / 2
    delta = abs(observed - mid)
    mid_span = (high - low) / 2
    if delta <= mid_span * Decimal('0.3'):
        return 'Optimal', (str(low), str(high))
    return 'Medium', (str(low), str(high))


def _compute_fertilizer(soil):
    """
    Suggest fertilizers conservatively based on simple deficiency logic.
    Expects soil dict with Decimal values for 'nitrogen','phosphorus','potassium','ph_level'
    Returns a list of safe fertilizer suggestions (dicts).
    """
    recs = []

    target = {'nitrogen': Decimal('50'), 'phosphorus': Decimal('25'), 'potassium': Decimal('30')}

    for k in ('nitrogen', 'phosphorus', 'potassium'):
        val = soil.get(k)
        if val is None:
            continue
        deficiency = target[k] - val
        if deficiency <= Decimal('0'):
            continue
        # Apply conservative buffer based on severity
        severity = deficiency / target[k]
        if severity > Decimal('0.5'):
            buffer = Decimal('1.25')
        elif severity > Decimal('0.2'):
            buffer = Decimal('1.15')
        else:
            buffer = Decimal('1.05')
        required = (deficiency * buffer).quantize(Decimal('0.1'))

        if k == 'nitrogen':
            # Urea ~46% N => kg urea = kg N / 0.46
            urea = (required / Decimal('0.46')).quantize(Decimal('0.1'))
            if urea > 0:
                urea = min(urea, SAFETY_CAPS['urea_kg_per_ha'])
                recs.append({
                    'type': 'Urea (Nitrogen fertilizer)',
                    'amount_kg_per_ha': float(urea),
                    'note': f'Apply {float(urea):.1f} kg/ha to address nitrogen deficiency. Best applied in 2-3 splits during the growing season.'
                })
        elif k == 'phosphorus':
            # DAP provides ~46% P2O5; commonly reported as P2O5; keep conservative
            dap = (required / Decimal('0.46')).quantize(Decimal('0.1'))
            if dap > 0:
                dap = min(dap, SAFETY_CAPS['dap_kg_per_ha'])
                recs.append({
                    'type': 'DAP (Phosphorus fertilizer)',
                    'amount_kg_per_ha': float(dap),
                    'note': f'Apply {float(dap):.1f} kg/ha at sowing time to provide phosphorus for root development.'
                })
        elif k == 'potassium':
            # MOP ~60% K2O
            mop = (required / Decimal('0.60')).quantize(Decimal('0.1'))
            if mop > 0:
                mop = min(mop, SAFETY_CAPS['mop_kg_per_ha'])
                recs.append({
                    'type': 'MOP (Potassium fertilizer)',
                    'amount_kg_per_ha': float(mop),
                    'note': f'Apply {float(mop):.1f} kg/ha to improve fruit quality and disease resistance.'
                })

    # Micronutrients suggestion based on extreme pH
    ph = soil.get('ph')
    if ph is not None and (ph < Decimal('5.5') or ph > Decimal('8.0')):
        recs.append({
            'type': 'Micronutrient Mix (Zn, Fe, Mn, B, Cu)',
            'amount_kg_per_ha': 5.0,
            'note': 'Foliar application recommended to address micronutrient deficiencies caused by high pH.'
        })

    # Organic matter if organic carbon low
    oc = soil.get('organic_carbon')
    if oc is not None and oc < Decimal('0.5'):
        recs.append({
            'type': 'Organic Matter (FYM/Compost)',
            'amount_kg_per_ha': 3000,
            'note': 'Incorporate well-decomposed organic matter to improve soil structure and long-term fertility.'
        })

    return recs


def generate_soil_report(farmer_id, farm_id, soil_params, predicted_crops, fertilizer_recs=None, tips=None, report_date=None):
    """
    Generate an HTML soil health & recommendation report.

    Inputs:
    - farmer_id, farm_id: identifiers
    - soil_params: dict with keys: ph, nitrogen, phosphorus, potassium, organic_carbon, moisture
      values can be numbers or Decimals
    - predicted_crops: list of dicts or strings. If dict, allowed keys: name, season, notes, requirements(optional)
    - fertilizer_recs: optional list of fertilizer dicts (if provided, used; else computed)
    - tips: optional list of yield improvement tips (strings)
    - report_date: date object or ISO string; defaults to today

    Returns HTML string rendered from `recommendations/report.html` template.
    """
    # Normalize inputs to Decimal where applicable
    soil = {}
    for k in ('ph', 'nitrogen', 'phosphorus', 'potassium', 'organic_carbon', 'moisture'):
        soil[k] = _to_decimal(soil_params.get(k)) if soil_params and k in soil_params else None

    # Build analysis table entries
    table = []
    mapping = [
        ('ph', 'pH'),
        ('nitrogen', 'Nitrogen (N) kg/ha'),
        ('phosphorus', 'Phosphorus (P) kg/ha'),
        ('potassium', 'Potassium (K) kg/ha'),
        ('organic_carbon', 'Organic Carbon (%)'),
        ('moisture', 'Soil Moisture (%)'),
    ]

    for key, label in mapping:
        observed = soil.get(key)
        status, ideal = _status_for(key, observed) if observed is not None else ('Unknown', ('N/A','N/A'))
        table.append({
            'parameter': label,
            'observed': str(observed) if observed is not None else 'N/A',
            'ideal_range': f"{ideal[0]} - {ideal[1]}",
            'status': status,
        })

    # Soil health plain-language summary
    summary_lines = []
    ph_val = soil.get('ph')
    if ph_val is not None:
        if ph_val < Decimal('6.0'):
            summary_lines.append('Your soil is acidic (pH below 6.0). Consider adding lime to raise the pH for better nutrient availability.')
        elif ph_val > Decimal('7.5'):
            summary_lines.append('Your soil is alkaline (pH above 7.5). This may reduce phosphorus availability. Consider soil amendments if needed.')
        else:
            summary_lines.append('Soil pH is in the optimal range (6.0-7.5) for most crops.')

    # Nutrient assessment
    for nut_key, name in (('nitrogen','Nitrogen'), ('phosphorus','Phosphorus'), ('potassium','Potassium')):
        val = soil.get(nut_key)
        if val is None:
            summary_lines.append(f'{name}: data not available.')
            continue
        low, high = IDEAL_RANGES[nut_key]
        if val < low:
            summary_lines.append(f'{name} levels are low and may limit crop growth. Fertilizer application recommended.')
        elif val > high:
            summary_lines.append(f'{name} levels are adequate. Monitor to avoid excess application.')
        else:
            summary_lines.append(f'{name} levels are within the optimal range for crop production.')

    oc = soil.get('organic_carbon')
    if oc is not None:
        if oc < IDEAL_RANGES['organic_carbon'][0]:
            summary_lines.append('Organic matter content is low. Regular addition of organic materials will improve soil health.')
        else:
            summary_lines.append('Organic matter content is adequate for good soil structure and fertility.')

    # Crop recommendations: explain WHY based on available inputs
    crop_blocks = []
    for c in predicted_crops or []:
        if isinstance(c, str):
            crop_name = c
            crop_season = None
            crop_reasons = []
        else:
            crop_name = c.get('name')
            crop_season = c.get('season')
            crop_reasons = []
            # If crop requirements provided, compare nutrient availability
            req = c.get('requirements') or {}
            nutrient_notes = []
            for nk in ('nitrogen', 'phosphorus', 'potassium'):
                if nk in req and soil.get(nk) is not None:
                    req_val = _to_decimal(req[nk])
                    if req_val is not None:
                        available = soil.get(nk)
                        if available >= req_val:
                            nutrient_notes.append(f"Has adequate {nk}")
                        else:
                            deficiency = req_val - available
                            nutrient_notes.append(f"May need additional {nk} ({deficiency:.1f} kg/ha short)")
            if nutrient_notes:
                crop_reasons.extend(nutrient_notes)
        # Generic reasons using pH and nutrients
        if ph_val is not None:
            if Decimal('6.0') <= ph_val <= Decimal('7.5'):
                crop_reasons.append('Well-suited for the current soil pH conditions')
            else:
                crop_reasons.append('Can tolerate current soil pH with proper management')

        # Nutrient balance quick check
        nutrient_ok = 0
        total_checked = 0
        for nk in ('nitrogen','phosphorus','potassium'):
            val = soil.get(nk)
            if val is None:
                continue
            total_checked += 1
            low, high = IDEAL_RANGES[nk]
            if low <= val <= high:
                nutrient_ok += 1
        if total_checked > 0:
            if nutrient_ok == total_checked:
                crop_reasons.append('Good nutrient balance for healthy growth')
            else:
                crop_reasons.append('May benefit from targeted nutrient supplementation')

        season_note = f"Recommended season: {crop_season}." if crop_season else ''
        crop_blocks.append({
            'name': crop_name,
            'season': crop_season or 'N/A',
            'why': crop_reasons,
            'season_note': season_note,
        })

    # If no crops were recommended, add a general recommendation
    if not crop_blocks:
        crop_blocks.append({
            'name': 'General Recommendation',
            'season': 'Year-round',
            'why': ['Soil conditions require improvement before optimal crop selection. Focus on soil amendments and pH correction.'],
            'season_note': 'Consult local agricultural extension for season-specific recommendations.',
        })

    # Fertilizer recommendations: use provided or compute conservatively
    fert = fertilizer_recs if fertilizer_recs is not None else _compute_fertilizer(soil)

    # Advisory / remarks
    advisories = []
    advisories.append('Test your soil every 2-3 years to monitor changes and adjust fertilizer applications accordingly.')
    if ph_val is not None and ph_val < Decimal('5.5'):
        advisories.append('For strongly acidic soils, apply lime 2-3 months before planting to allow proper reaction with soil.')
    if oc is not None and oc < Decimal('0.5'):
        advisories.append('Build organic matter through crop residues, green manuring, and regular compost application.')
    advisories.append('Follow recommended fertilizer dosages and split applications to maximize nutrient use efficiency.')
    advisories.append('Maintain proper irrigation practices to avoid nutrient leaching, especially nitrogen.')
    if tips:
        advisories.extend(tips)

    context = {
        'report_date': (report_date if report_date else date.today()).strftime('%B %d, %Y'),
        'farmer_id': farmer_id,
        'farm_id': farm_id,
        'soil': {
            'ph': soil.get('ph'),
            'n': soil.get('nitrogen'),
            'p': soil.get('phosphorus'),
            'k': soil.get('potassium'),
            'organic_carbon': soil.get('organic_carbon'),
            'moisture': soil.get('moisture'),
            'status': {
                'ph': _status_for('ph', soil.get('ph'))[0],
                'n': _status_for('nitrogen', soil.get('nitrogen'))[0],
                'p': _status_for('phosphorus', soil.get('phosphorus'))[0],
                'k': _status_for('potassium', soil.get('potassium'))[0],
                'organic_carbon': _status_for('organic_carbon', soil.get('organic_carbon'))[0],
                'moisture': _status_for('moisture', soil.get('moisture'))[0],
            }
        },
        'ideal_ranges': {
            'ph': f"{IDEAL_RANGES['ph'][0]} - {IDEAL_RANGES['ph'][1]}",
            'n': f"{IDEAL_RANGES['nitrogen'][0]} - {IDEAL_RANGES['nitrogen'][1]} kg/ha",
            'p': f"{IDEAL_RANGES['phosphorus'][0]} - {IDEAL_RANGES['phosphorus'][1]} kg/ha",
            'k': f"{IDEAL_RANGES['potassium'][0]} - {IDEAL_RANGES['potassium'][1]} kg/ha",
            'organic_carbon': f"{IDEAL_RANGES['organic_carbon'][0]} - {IDEAL_RANGES['organic_carbon'][1]} %",
            'moisture': f"{IDEAL_RANGES['moisture'][0]} - {IDEAL_RANGES['moisture'][1]} %",
        },
        'soil_health_summary': summary_lines,
        'recommended_crops': [
            {
                'name': block['name'],
                'reasons': block['why'],
                'season': block['season']
            }
            for block in crop_blocks
        ],
        'fertilizer': fert if fert else None,
        'advisory': advisories,
        'yield_tips': tips,
    }

    # Render HTML using Django template
    html = render_to_string('recommendations/soil_report.html', context)
    return html
