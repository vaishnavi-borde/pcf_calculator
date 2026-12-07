import pytest
from app.services.calculation.engine import CalculationEngine, ActivityData, EmissionFactorData, CalculationError

def test_calculation_engine_mass_conversion():
    engine = CalculationEngine()
    
    # 5 tonnes of steel, EF: 1.5 kg CO2e / kg
    activity = ActivityData(
        id="act_1",
        name="Steel",
        quantity=5.0,
        unit="tonnes",
        factor=EmissionFactorData(
            id="ef_1",
            name="Steel production",
            value=1.5,
            unit="kg CO2e / kg"
        )
    )
    
    result = engine.calculate_activity(activity)
    # 5 tonnes = 5000 kg. 5000 * 1.5 = 7500 kg CO2e
    assert result.calculated_co2e_kg == 7500.0
    assert "5000.0 kg" in result.formula_used

def test_calculation_engine_energy_conversion():
    engine = CalculationEngine()
    
    # 2 MWh of electricity, EF: 0.2 kg CO2e / kWh
    activity = ActivityData(
        id="act_2",
        name="Electricity",
        quantity=2.0,
        unit="MWh",
        factor=EmissionFactorData(
            id="ef_2",
            name="Grid Electricity",
            value=0.2,
            unit="kg CO2e / kWh"
        )
    )
    
    result = engine.calculate_activity(activity)
    # 2 MWh = 2000 kWh. 2000 * 0.2 = 400.0 kg CO2e
    assert result.calculated_co2e_kg == 400.0

def test_calculation_engine_invalid_unit():
    engine = CalculationEngine()
    
    # Using 'liters' which is not in mass/energy base dictionaries
    activity = ActivityData(
        id="act_3",
        name="Fuel",
        quantity=100.0,
        unit="liters",
        factor=EmissionFactorData(
            id="ef_3",
            name="Diesel",
            value=2.6,
            unit="kg CO2e / kg"
        )
    )
    
    with pytest.raises(CalculationError, match="Unsupported mass unit: liters"):
        engine.calculate_activity(activity)

def test_calculation_engine_missing_factor():
    engine = CalculationEngine()
    activity = ActivityData(
        id="act_4",
        name="Unknown",
        quantity=10.0,
        unit="kg"
    )
    with pytest.raises(CalculationError, match="missing an emission factor"):
        engine.calculate_activity(activity)
