import pytest
from backend.agents.validation import run_validation
from backend.agents.calculation import run_pcf_calculation

def test_validation_missing_data():
    primary_data = {}
    industry = "Textile"
    result = run_validation(primary_data, industry)
    assert result["is_valid"] is False
    assert len(result["missing_data"]) > 0

def test_validation_negative_values():
    primary_data = {"electricity_kwh": -50}
    industry = "Steel"
    result = run_validation(primary_data, industry)
    assert result["is_valid"] is False
    assert "Negative value detected" in result["anomalies"][0]

def test_validation_anomaly_detection():
    primary_data = {"electricity_kwh": 500000}
    industry = "Steel Production"
    result = run_validation(primary_data, industry)
    assert result["is_valid"] is False
    assert "unusually high" in result["anomalies"][0].lower()

def test_calculation_engine():
    primary_data = {
        "electricity_kwh": 100, # EF: 0.45
        "steel_kg": 10         # EF: 1.85
    }
    
    total, quality_flags = run_pcf_calculation(primary_data)
    
    expected_total = (100 * 0.45) + (10 * 1.85)
    assert total == expected_total
    
    # Check flags
    assert quality_flags["electricity_kwh"] == "B"
    assert quality_flags["steel_kg"] == "B"
