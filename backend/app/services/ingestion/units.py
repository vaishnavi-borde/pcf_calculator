from typing import Tuple, Optional, Dict, Set

# Standard base units for convertible physical dimensions:
DIMENSION_BASE_UNITS = {
    "mass": "kg",
    "energy": "kWh",
    "distance": "km",
    "vehicle_distance": "vehicle-km",
    "volume": "L",
    "freight_transport": "tkm",
    "passenger_transport": "pkm",
    "area": "m2",
    "item": "unit"
}

# Multiplier to convert 1 [unit] into the [standard base unit]
UNIT_TO_BASE_MULTIPLIER: Dict[str, Tuple[str, float]] = {
    # 1. Mass (base = kg)
    "kg": ("mass", 1.0),
    "kg co2e/kg": ("mass", 1.0),
    "kg_net_weight": ("mass", 1.0),
    "kg net weight": ("mass", 1.0),
    "kg_(net_weight)": ("mass", 1.0),
    "kg (net weight)": ("mass", 1.0),
    "kg_poids_net": ("mass", 1.0),
    "kg_de_poids_net": ("mass", 1.0),
    "kg de poids net": ("mass", 1.0),
    "kg_poids_vif": ("mass", 1.0),
    "kg_de_poids_vif": ("mass", 1.0),
    "kg de poids vif": ("mass", 1.0),
    "g": ("mass", 0.001),
    "gram": ("mass", 0.001),
    "grams": ("mass", 0.001),
    "tonne": ("mass", 1000.0),
    "tonnes": ("mass", 1000.0),
    "tonne_de_dechets": ("mass", 1000.0),
    "tonne de dechets": ("mass", 1000.0),
    "tonne_de_déchets": ("mass", 1000.0),
    "tonne de déchets": ("mass", 1000.0),
    "metric ton": ("mass", 1000.0),
    "metric tons": ("mass", 1000.0),
    "t": ("mass", 1000.0),
    "ton": ("mass", 907.18474),
    "tons": ("mass", 907.18474),
    "short ton": ("mass", 907.18474),
    "short tons": ("mass", 907.18474),
    "lb": ("mass", 0.45359237),
    "lbs": ("mass", 0.45359237),
    "pound": ("mass", 0.45359237),
    "pounds": ("mass", 0.45359237),
    
    # 2. Energy (base = kWh)
    "kwh": ("energy", 1.0),
    "kwh_(net_cv)": ("energy", 1.0),
    "kwh (net cv)": ("energy", 1.0),
    "kwh_(gross_cv)": ("energy", 1.0),
    "kwh (gross cv)": ("energy", 1.0),
    "kwh_pci": ("energy", 1.0),
    "kwh pci": ("energy", 1.0),
    "mwh": ("energy", 1000.0),
    "gwh": ("energy", 1000000.0),
    "mj": ("energy", 1.0 / 3.6),
    "mj_pci": ("energy", 1.0 / 3.6),
    "gj": ("energy", 1000.0 / 3.6),
    "gj_pci": ("energy", 1000.0 / 3.6),
    "gj pci": ("energy", 1000.0 / 3.6),
    "mmbtu": ("energy", 293.07107),
    "therm": ("energy", 29.307107),
    "therms": ("energy", 29.307107),
    "tep": ("energy", 11630.0),
    "tep_pci": ("energy", 11630.0),
    "tep pci": ("energy", 11630.0),
    
    # 3. Volume (base = L)
    "l": ("volume", 1.0),
    "liter": ("volume", 1.0),
    "liters": ("volume", 1.0),
    "litre": ("volume", 1.0),
    "litres": ("volume", 1.0),
    "million_litres": ("volume", 1000000.0),
    "million litres": ("volume", 1000000.0),
    "m3": ("volume", 1000.0),
    "m^3": ("volume", 1000.0),
    "cubic metres": ("volume", 1000.0),
    "cubic_metres": ("volume", 1000.0),
    "gallon": ("volume", 3.785411784),
    "gallons": ("volume", 3.785411784),
    "us gallon": ("volume", 3.785411784),
    "barrel": ("volume", 158.987295),
    "barrels": ("volume", 158.987295),
    
    # 4. Pure Distance (base = km)
    "km": ("distance", 1.0),
    "m": ("distance", 0.001),
    "mile": ("distance", 1.609344),
    "miles": ("distance", 1.609344),
    
    # 5. Vehicle Distance (base = vehicle-km)
    "vehicle-km": ("vehicle_distance", 1.0),
    "vehicle_km": ("vehicle_distance", 1.0),
    "vehicule.km": ("vehicle_distance", 1.0),
    "véhicule.km": ("vehicle_distance", 1.0),
    "vehicle-mile": ("vehicle_distance", 1.609344),
    "vehicle_mile": ("vehicle_distance", 1.609344),
    
    # 6. Freight Transport Work (base = tkm, i.e. tonne-kilometer)
    "tkm": ("freight_transport", 1.0),
    "t.km": ("freight_transport", 1.0),
    "tonne.km": ("freight_transport", 1.0),
    "tonne-km": ("freight_transport", 1.0),
    "tonne_km": ("freight_transport", 1.0),
    "ton-mile": ("freight_transport", 1.459972),
    "ton_mile": ("freight_transport", 1.459972),
    "short ton-mile": ("freight_transport", 1.459972),
    "short_ton_mile": ("freight_transport", 1.459972),
    
    # 7. Passenger Transport Work (base = pkm, i.e. passenger-kilometer)
    "pkm": ("passenger_transport", 1.0),
    "passenger.km": ("passenger_transport", 1.0),
    "passenger-km": ("passenger_transport", 1.0),
    "passenger_km": ("passenger_transport", 1.0),
    "passager.km": ("passenger_transport", 1.0),
    "passager-km": ("passenger_transport", 1.0),
    "passager_km": ("passenger_transport", 1.0),
    "passenger-mile": ("passenger_transport", 1.609344),
    "passenger_mile": ("passenger_transport", 1.609344),
    
    # 8. Area (base = m2)
    "m2": ("area", 1.0),
    "m^2": ("area", 1.0),
    "sqm": ("area", 1.0),
    "ha": ("area", 10000.0),
    "hectare": ("area", 10000.0),
    "sqft": ("area", 0.092903),
    
    # 9. Discrete Item (base = unit)
    "unit": ("item", 1.0),
    "units": ("item", 1.0),
    "unité": ("item", 1.0),
    "unite": ("item", 1.0),
    "piece": ("item", 1.0),
    "item": ("item", 1.0),
    "appareil": ("item", 1.0),
}

# Legitimate service / functional units in LCA and EPDs.
# These have clear domain meaning, but cannot be arbitrarily scaled to a physical base unit.
LEGITIMATE_SERVICE_UNITS: Dict[str, Tuple[str, str]] = {
    # Accommodation
    "guest-night": ("service_accommodation", "guest-night"),
    "guest_night": ("service_accommodation", "guest-night"),
    "nuitee": ("service_accommodation", "guest-night"),
    "nuitée": ("service_accommodation", "guest-night"),
    "room per night": ("service_accommodation", "room-night"),
    "room_per_night": ("service_accommodation", "room-night"),
    "room-night": ("service_accommodation", "room-night"),
    
    # Catering / Food service
    "meal": ("service_catering", "meal"),
    "repas": ("service_catering", "meal"),
    "portion": ("service_catering", "portion"),
    "couvert": ("service_catering", "meal"),
    
    # Office / IT / Labor
    "page": ("service_office", "page"),
    "document": ("service_office", "document"),
    "license": ("service_software", "license"),
    "licence": ("service_software", "license"),
    "per fte working hour": ("service_labor", "fte-hour"),
    "fte working hour": ("service_labor", "fte-hour"),
    "fte-hour": ("service_labor", "fte-hour"),
    "fte_hour": ("service_labor", "fte-hour"),
    "fte hour": ("service_labor", "fte-hour"),
    
    # General service / Per capita
    "person": ("service_general", "person"),
    "personne": ("service_general", "person"),
    "visitor": ("service_general", "visitor"),
    "subscriber": ("service_general", "subscriber"),
    
    # Economic input-output
    "keuro": ("economic", "keuro"),
    "keuro (2019) ht": ("economic", "keuro (2019) HT"),
    "keuro (2020) ht": ("economic", "keuro (2020) HT"),
    "keur": ("economic", "keuro"),
    "eur": ("economic", "eur"),
    "usd": ("economic", "usd"),
    "gbp": ("economic", "gbp")
}

# Tokens that indicate statistical ratios, percentages, or non-GHG indicators
INVALID_RATIO_TOKENS: Set[str] = {
    "%",
    "percent",
    "percentage",
    "habitant.an",
    "habitant",
    "ménage.an",
    "menage.an",
    "logement.an",
    "kwh / (m².an)",
    "kwh / (m2.an)",
    "kwh/(m2.an)",
    "(tonne.km route) / (habitant.an)"
}

def clean_unit_string(unit_str: str) -> str:
    if not unit_str:
        return ""
    u = unit_str.lower().strip()
    u = u.replace(" ", "_").replace(".", "_").replace("-", "_")
    return u

def decompose_unit(raw_unit: str) -> Tuple[str, str]:
    """Decomposes a unit string into numerator and denominator parts."""
    if not raw_unit:
        return ("", "")
    raw = raw_unit.strip()
    if "/" in raw:
        parts = raw.split("/", 1)
        return (parts[0].strip(), parts[1].strip())
    return (raw, "")

def get_physical_dimension(unit_str: str) -> Optional[str]:
    """
    Returns the physical dimension string for a unit, distinguishing:
    - Physical dimensions: mass, energy, distance, vehicle_distance, volume, freight_transport, passenger_transport, area, item
    - Service dimensions: service_accommodation, service_catering, service_office, service_labor, service_general, economic
    - Invalid units: invalid_unit
    - Unknown: unknown
    """
    if not unit_str:
        return "unknown"
        
    raw = unit_str.lower().strip()
    
    # Check invalid ratio tokens
    for token in INVALID_RATIO_TOKENS:
        if token in raw:
            return "invalid_unit"
            
    # Check denominator if compound
    num, denom = decompose_unit(raw)
    target = denom if denom else num
    target_clean = clean_unit_string(target)
    
    # Check physical dimensions
    if target_clean in UNIT_TO_BASE_MULTIPLIER:
        return UNIT_TO_BASE_MULTIPLIER[target_clean][0]
    if target in UNIT_TO_BASE_MULTIPLIER:
        return UNIT_TO_BASE_MULTIPLIER[target][0]
        
    # Check legitimate service units
    if target_clean in LEGITIMATE_SERVICE_UNITS:
        return LEGITIMATE_SERVICE_UNITS[target_clean][0]
    if target in LEGITIMATE_SERVICE_UNITS:
        return LEGITIMATE_SERVICE_UNITS[target][0]
        
    return "unknown"

def normalize_emission_factor_value_and_unit(
    val: float,
    raw_unit: str,
    gas_basis: str = "CO2e"
) -> Tuple[float, str, str, str]:
    """
    Normalizes a factor's denominator to standard base units where safely possible.
    If the unit is a legitimate service unit (e.g. meal, guest-night), retains it as-is without
    silent conversion.
    If the unit is a statistical ratio or percentage, marks dimension as invalid_unit.
    
    Returns: (normalized_value, normalized_unit, dimension, note)
    """
    if val is None:
        return 0.0, raw_unit, "unknown", "Factor value is None"
        
    u_lower = raw_unit.lower().strip()
    
    # Check invalid ratio tokens
    for token in INVALID_RATIO_TOKENS:
        if token in u_lower:
            return val, raw_unit, "invalid_unit", f"Statistical macro-indicator or non-emission factor unit: {raw_unit}"
            
    num, denom = decompose_unit(u_lower)
    target = denom if denom else u_lower
    target_clean = clean_unit_string(target)
    
    # 1. Check physical dimensions with safe conversion paths
    info = UNIT_TO_BASE_MULTIPLIER.get(target_clean) or UNIT_TO_BASE_MULTIPLIER.get(target)
    if info:
        dimension, mult_to_base = info
        base_unit = DIMENSION_BASE_UNITS[dimension]
        normalized_val = val / mult_to_base
        normalized_unit = f"kg {gas_basis} / {base_unit}"
        note = f"Normalized from {raw_unit} using divisor {mult_to_base}"
        return normalized_val, normalized_unit, dimension, note
        
    # 2. Check legitimate service / functional units
    service_info = LEGITIMATE_SERVICE_UNITS.get(target_clean) or LEGITIMATE_SERVICE_UNITS.get(target)
    if service_info:
        dimension, std_service_unit = service_info
        normalized_unit = f"kg {gas_basis} / {std_service_unit}"
        note = f"Legitimate service/functional unit preserved without physical base conversion: {std_service_unit}"
        return val, normalized_unit, dimension, note
        
    # 3. Truly unknown or unsupported unit
    return val, raw_unit, "unknown", f"Unsupported denominator unit: {target}"

def get_conversion_multiplier(
    activity_unit: str,
    factor_denominator_unit: str
) -> Tuple[bool, float, str]:
    """
    Computes multiplier to apply to activity data quantity so that:
    activity_quantity * multiplier matches the factor's denominator unit.
    Strictly forbids cross-dimensional conversions (e.g. passenger_transport vs freight_transport).
    """
    dim_act = get_physical_dimension(activity_unit)
    dim_fact = get_physical_dimension(factor_denominator_unit)
    
    if not dim_act or not dim_fact or dim_act != dim_fact or dim_act in ["unknown", "invalid_unit"]:
        return False, 0.0, f"Dimension mismatch: '{activity_unit}' ({dim_act}) vs '{factor_denominator_unit}' ({dim_fact})"
        
    info_act = UNIT_TO_BASE_MULTIPLIER.get(clean_unit_string(activity_unit)) or UNIT_TO_BASE_MULTIPLIER.get(activity_unit.lower().strip())
    info_fact = UNIT_TO_BASE_MULTIPLIER.get(clean_unit_string(factor_denominator_unit)) or UNIT_TO_BASE_MULTIPLIER.get(factor_denominator_unit.lower().strip())
    
    if not info_act or not info_fact:
        # If both belong to the same legitimate service dimension with identical units
        if dim_act.startswith("service_") and clean_unit_string(activity_unit) == clean_unit_string(factor_denominator_unit):
            return True, 1.0, f"1 {activity_unit} = 1.0 {factor_denominator_unit} (service unit direct match)"
        return False, 0.0, f"Could not determine base multiplier for units: {activity_unit}, {factor_denominator_unit}"
        
    mult_act_to_base = info_act[1]
    mult_fact_to_base = info_fact[1]
    
    multiplier = mult_act_to_base / mult_fact_to_base
    formula = f"1 {activity_unit} = {multiplier} {factor_denominator_unit}"
    
    return True, multiplier, formula
