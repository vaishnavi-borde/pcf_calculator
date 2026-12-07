import pytest
from app.services.lifecycle.models import ActivityDataRequirement
from app.services.ingestion.models import NormalizedEmissionFactor, ProvenanceMetadata
from app.services.ingestion.matching import FactorMatchingEngine

def create_factor(record_id: str, name: str, unit: str, dim: str, val: float, geo: str = "GB", year: int = 2026) -> NormalizedEmissionFactor:
    return NormalizedEmissionFactor(
        record_id=record_id,
        name=name,
        category="Test Category",
        activity_type="material" if dim == "mass" else ("electricity" if dim == "energy" else "transport"),
        physical_dimension=dim,
        factor_value=val,
        factor_unit=unit,
        gas_basis="CO2e",
        original_value=val,
        original_unit=unit,
        source_dataset="TEST_SOURCE",
        publication_version="1.0",
        vintage_year=year,
        geography=geo,
        provenance=ProvenanceMetadata(
            source_dataset="TEST_SOURCE",
            source_filename="test.xlsx",
            row_number=1
        ),
        validation_status="VALIDATED"
    )

def test_factor_matching_compatible_dimension():
    f_steel = create_factor("F_STEEL", "Primary Steel Production", "kg CO2e / kg", "mass", 2.1)
    f_elec = create_factor("F_ELEC", "Grid Electricity Mix", "kg CO2e / kWh", "energy", 0.25)
    
    engine = FactorMatchingEngine([f_steel, f_elec])
    
    req_mass = ActivityDataRequirement(id="req_1", label="Steel Weight", unit="kg")
    result = engine.match_requirement(req_mass, target_geography="GB")
    
    assert result.status == "MATCHED"
    assert result.selected_candidate is not None
    assert result.selected_candidate.factor.record_id == "F_STEEL"
    assert result.selected_candidate.dimension_compatible is True
    assert result.selected_candidate.conversion_multiplier == 1.0

def test_factor_matching_incompatible_dimension_rejected():
    f_elec = create_factor("F_ELEC", "Grid Electricity Mix", "kg CO2e / kWh", "energy", 0.25)
    engine = FactorMatchingEngine([f_elec])
    
    req_mass = ActivityDataRequirement(id="req_1", label="Steel Weight", unit="kg")
    result = engine.match_requirement(req_mass)
    
    assert result.status == "NEEDS_FACTOR"
    assert result.selected_candidate is None

def test_factor_matching_unit_conversion_multiplier():
    f_steel = create_factor("F_STEEL", "Primary Steel Production", "kg CO2e / kg", "mass", 2.1)
    engine = FactorMatchingEngine([f_steel])
    
    # Requirement in tonnes
    req_tonnes = ActivityDataRequirement(id="req_2", label="Steel Production", unit="tonnes")
    result = engine.match_requirement(req_tonnes)
    
    assert result.status == "MATCHED"
    assert result.selected_candidate is not None
    # 1 tonne = 1000 kg
    assert result.selected_candidate.conversion_multiplier == 1000.0
    assert "1 tonnes = 1000.0 kg" in result.selected_candidate.conversion_formula

def test_factor_matching_ambiguous_candidates_review_required():
    f1 = create_factor("F1", "Steel Hot Rolled Coil", "kg CO2e / kg", "mass", 2.2, geo="GB", year=2026)
    f2 = create_factor("F2", "Steel Cold Rolled Coil", "kg CO2e / kg", "mass", 2.4, geo="GB", year=2026)
    engine = FactorMatchingEngine([f1, f2])
    
    req = ActivityDataRequirement(id="req_3", label="Steel Coil Weight", unit="kg")
    result = engine.match_requirement(req, target_geography="GB")
    
    assert result.status == "REVIEW_REQUIRED"
    assert result.selected_candidate is None
    assert len(result.candidates) >= 2

def test_factor_matching_no_match_returns_needs_factor():
    f_steel = create_factor("F_STEEL", "Primary Steel Production", "kg CO2e / kg", "mass", 2.1)
    engine = FactorMatchingEngine([f_steel])
    
    req_unknown = ActivityDataRequirement(id="req_4", label="Unobtainium Widget", unit="kg")
    result = engine.match_requirement(req_unknown)
    
    assert result.status == "NEEDS_FACTOR"
    assert result.selected_candidate is None
    assert "No validated candidate factor met minimum score threshold" in (result.rejection_reason or "")
