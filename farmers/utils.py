from decimal import Decimal
from django.db.models import Avg

# Deterministic soil classification based on soil parameters.
# Supports 6 soil types: Sandy, Clay, Loamy, Silty, Peaty, Saline

SOIL_TYPES = ['Sandy', 'Clay', 'Loamy', 'Silty', 'Peaty', 'Saline']


def _to_dec(v):
    try:
        return Decimal(str(v))
    except Exception:
        return None


def detect_soil_type(soil_data=None, farmer_profile=None):
    """
    Determine soil type from soil parameters or farmer's historical averages.

    Inputs:
    - soil_data: dict with keys 'ph', 'nitrogen', 'phosphorus', 'potassium', 'moisture', 'organic_carbon'
    - farmer_profile: FarmerProfile instance to infer from historical soil data

    Returns a dict:
    {
      'soil_type': str (one of SOIL_TYPES),
      'confidence': 'High' | 'Medium' | 'Low',
      'reason': str (short explanation)
    }

    Logic:
    - If soil_data provided, use it directly.
    - Else, compute averages from farmer's soil records.
    - If no data, default to Loamy with Low confidence.
    - Uses deterministic, weighted rules.
    """
    # Get parameters
    if soil_data:
        ph = _to_dec(soil_data.get('ph'))
        n = _to_dec(soil_data.get('nitrogen'))
        p = _to_dec(soil_data.get('phosphorus'))
        k = _to_dec(soil_data.get('potassium'))
        moisture = _to_dec(soil_data.get('moisture'))
        oc = _to_dec(soil_data.get('organic_carbon'))
    elif farmer_profile:
        # Compute averages from farmer's soil data
        from soil.models import SoilData
        avg_data = SoilData.objects.filter(land__farmer=farmer_profile).aggregate(
            ph=Avg('ph_level'),
            nitrogen=Avg('nitrogen'),
            phosphorus=Avg('phosphorus'),
            potassium=Avg('potassium'),
            moisture=Avg('moisture'),
            organic_carbon=Avg('organic_carbon')
        )
        ph = _to_dec(avg_data.get('ph'))
        n = _to_dec(avg_data.get('nitrogen'))
        p = _to_dec(avg_data.get('phosphorus'))
        k = _to_dec(avg_data.get('potassium'))
        moisture = _to_dec(avg_data.get('moisture'))
        oc = _to_dec(avg_data.get('organic_carbon'))
    else:
        # No data: default
        return {
            'soil_type': 'Loamy',
            'confidence': 'Low',
            'reason': 'No soil data available; defaulting to common soil type.'
        }

    # Normalize nulls
    n = n if n is not None else Decimal('0')
    p = p if p is not None else Decimal('0')
    k = k if k is not None else Decimal('0')
    moisture = moisture if moisture is not None else Decimal('0')
    oc = oc if oc is not None else Decimal('0')

    nutrient_sum = n + p + k

    # Scoring weights for each soil type
    scores = {st: Decimal('0') for st in SOIL_TYPES}

    # 1) Moisture influence
    if moisture < Decimal('15'):
        scores['Sandy'] += Decimal('2.5')
    elif moisture < Decimal('25'):
        scores['Loamy'] += Decimal('1.5')
        scores['Silty'] += Decimal('1.0')
    elif moisture < Decimal('40'):
        scores['Clay'] += Decimal('1.5')
        scores['Silty'] += Decimal('1.5')
    else:
        scores['Peaty'] += Decimal('2.5')
        scores['Clay'] += Decimal('1.0')

    # 2) Nutrient holding (higher sum suggests clay/peaty/loamy)
    if nutrient_sum < Decimal('60'):
        scores['Sandy'] += Decimal('2.0')
    elif nutrient_sum < Decimal('120'):
        scores['Loamy'] += Decimal('1.5')
        scores['Silty'] += Decimal('1.0')
    else:
        scores['Clay'] += Decimal('1.5')
        scores['Peaty'] += Decimal('1.5')

    # 3) Organic carbon (OC) strong for peaty
    if oc >= Decimal('2.0'):
        scores['Peaty'] += Decimal('3.0')
    elif oc >= Decimal('0.8'):
        scores['Loamy'] += Decimal('1.5')
        scores['Silty'] += Decimal('0.8')
    else:
        scores['Sandy'] += Decimal('0.8')

    # 4) pH influence
    if ph is not None:
        if ph < Decimal('5.5'):
            scores['Peaty'] += Decimal('0.8')
            scores['Clay'] += Decimal('0.6')
        elif ph > Decimal('8.5'):
            scores['Saline'] += Decimal('2.0')  # Saline soils often alkaline
            scores['Sandy'] += Decimal('1.0')
        elif ph > Decimal('8.0'):
            scores['Sandy'] += Decimal('1.0')
        else:
            scores['Loamy'] += Decimal('0.8')

    # 5) Saline detection: if high pH and low OC, or specific indicators (simplified)
    if ph is not None and ph > Decimal('8.5') and oc < Decimal('0.5'):
        scores['Saline'] += Decimal('2.5')

    # Determine winner
    total = sum(scores.values())
    if total == 0:
        chosen = 'Loamy'
        confidence = 'Low'
        reason = 'Insufficient data for classification.'
    else:
        chosen = max(scores, key=lambda k: scores[k])
        top = scores[chosen]
        # Confidence based on score relative to total
        if top / total >= Decimal('0.6'):
            confidence = 'High'
        elif top / total >= Decimal('0.4'):
            confidence = 'Medium'
        else:
            confidence = 'Low'
        reason = f'Based on moisture ({moisture}%), nutrients (N+P+K={nutrient_sum}), OC ({oc}%), pH ({ph or "N/A"}).'

    return {
        'soil_type': chosen,
        'confidence': confidence,
        'reason': reason,
    }