from pydantic import BaseModel
from typing import List, Dict, Optional

class UnitConversionError(Exception):
    pass

class CalculationError(Exception):
    pass

class EmissionFactorData(BaseModel):
    id: str
    name: str
    value: float
    unit: str # e.g., "kg CO2e / kg", "kg CO2e / kWh"
    source_type: Optional[str] = "VALIDATED"

class ActivityData(BaseModel):
    id: str
    name: str
    quantity: float
    unit: str # e.g., "kg", "tonnes", "kWh"
    factor: Optional[EmissionFactorData] = None
    data_type: str = "PRIMARY"
    lifecycle_stage: Optional[str] = "General"

class CalculationResult(BaseModel):
    activity_id: str
    calculated_co2e_kg: float
    formula_used: str
    lifecycle_stage: Optional[str] = "General"

class CalculationEngine:
    # A simple unit conversion dictionary for mass and energy
    # Base units are kg and kWh
    CONVERSIONS = {
        "mass": {
            "g": 0.001,
            "kg": 1.0,
            "tonne": 1000.0,
            "tonnes": 1000.0
        },
        "energy": {
            "wh": 0.001,
            "kwh": 1.0,
            "mwh": 1000.0,
            "gj": 277.778 # 1 GJ = 277.778 kWh
        },
        "distance": {
            "m": 0.001,
            "km": 1.0,
            "miles": 1.60934
        },
        "volume": {
            "l": 1.0,
            "m3": 1000.0,
            "gal": 3.78541
        },
        "quantity": {
            "unit": 1.0,
            "units": 1.0
        }
    }

    def _normalize_unit(self, unit: str) -> str:
        return unit.lower().strip()

    def _get_base_multiplier(self, dimension: str, unit: str) -> float:
        normalized = self._normalize_unit(unit)
        if normalized in self.CONVERSIONS[dimension]:
            return self.CONVERSIONS[dimension][normalized]
        raise UnitConversionError(f"Unsupported {dimension} unit: {unit}")

    def convert_quantity(self, quantity: float, from_unit: str, to_base: str) -> float:
        norm_from = (from_unit or "").lower().strip()
        norm_to = (to_base or "").lower().strip()

        # Direct identity match - no conversion needed
        if norm_from == norm_to:
            return quantity

        from app.services.ingestion.units import clean_unit_string
        if clean_unit_string(norm_from) == clean_unit_string(norm_to):
            return quantity

        # Dimensionless / unitless
        dimensionless_tokens = {"dimensionless", "none", "", "unitless", "ratio", "score"}
        if norm_from in dimensionless_tokens and norm_to in dimensionless_tokens:
            return quantity

        # Time units
        time_units = {
            "h": 1.0, "hr": 1.0, "hrs": 1.0, "hour": 1.0, "hours": 1.0,
            "min": 1.0 / 60.0, "minute": 1.0 / 60.0, "minutes": 1.0 / 60.0,
            "s": 1.0 / 3600.0, "sec": 1.0 / 3600.0, "second": 1.0 / 3600.0, "seconds": 1.0 / 3600.0,
            "d": 24.0, "day": 24.0, "days": 24.0,
            "yr": 8760.0, "year": 8760.0, "years": 8760.0
        }
        if norm_to in time_units:
            if norm_from in time_units:
                return quantity * (time_units[norm_from] / time_units[norm_to])
            raise UnitConversionError(f"Unsupported time unit: {from_unit}")

        # Percentage units
        pct_units = {"percentage", "percent", "%", "pct"}
        if norm_to in pct_units:
            if norm_from in pct_units:
                return quantity
            raise UnitConversionError(f"Unsupported percentage unit: {from_unit}")

        # Detect dimension based on the base unit we are targeting
        # This is a simplified deterministic approach
        if to_base.lower() in ["kg"]:
            multiplier = self._get_base_multiplier("mass", from_unit)
            return quantity * multiplier
        elif to_base.lower() in ["kwh"]:
            multiplier = self._get_base_multiplier("energy", from_unit)
            return quantity * multiplier
        elif to_base.lower() in ["km"]:
            multiplier = self._get_base_multiplier("distance", from_unit)
            return quantity * multiplier
        elif to_base.lower() in ["tkm", "tonne-km", "tonne.km"]:
            if from_unit.lower() in ["tkm", "tonne-km", "tonne.km"]:
                return quantity
            from app.services.ingestion.units import get_conversion_multiplier
            valid, mult, _ = get_conversion_multiplier(from_unit, to_base)
            if valid and mult > 0:
                return quantity * mult
            return quantity
        elif to_base.lower() in ["l", "m3"]:
            multiplier = self._get_base_multiplier("volume", from_unit)
            return quantity * multiplier
        elif to_base.lower() in ["unit", "units", "item", "piece"]:
            multiplier = self._get_base_multiplier("quantity", from_unit)
            return quantity * multiplier
        else:
            from app.services.ingestion.units import get_conversion_multiplier
            valid, mult, _ = get_conversion_multiplier(from_unit, to_base)
            if valid and mult > 0:
                return quantity * mult
            raise UnitConversionError(f"Unsupported target base unit: {to_base}")

    def calculate_activity(self, activity: ActivityData) -> CalculationResult:
        if not activity.factor:
            raise CalculationError(f"Activity {activity.id} is missing an emission factor.")
        
        if activity.quantity is None or activity.factor.value is None:
            raise CalculationError("Quantity and Factor Value must not be null.")
        
        # Parse factor unit (e.g., "kg CO2e / kg" -> numerator="kg CO2e", denominator="kg")
        factor_unit_parts = activity.factor.unit.split("/", 1)
        if len(factor_unit_parts) != 2:
            raise UnitConversionError(f"Invalid factor unit format: {activity.factor.unit}. Expected 'numerator / denominator'")
        
        target_base = factor_unit_parts[1].strip()
        
        try:
            # Convert activity quantity to the denominator unit of the emission factor
            normalized_quantity = self.convert_quantity(activity.quantity, activity.unit, target_base)
            
            # Deterministic calculation
            result_val = normalized_quantity * activity.factor.value
            formula = f"({activity.quantity} {activity.unit} -> {normalized_quantity} {target_base}) * {activity.factor.value} {activity.factor.unit}"
            
            return CalculationResult(
                activity_id=activity.id,
                calculated_co2e_kg=result_val,
                formula_used=formula,
                lifecycle_stage=activity.lifecycle_stage or "General"
            )
        except UnitConversionError as e:
            raise CalculationError(f"Failed to convert units for activity {activity.id}: {e}")

    def calculate_lifecycle(self, activities: List[ActivityData]) -> float:
        total_co2e = 0.0
        for activity in activities:
            res = self.calculate_activity(activity)
            total_co2e += res.calculated_co2e_kg
        return total_co2e
