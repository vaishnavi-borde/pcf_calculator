import os
import json
import pytest
from app.services.lifecycle.models import ActivityDataRequirement
from app.services.ingestion.models import NormalizedEmissionFactor, ProvenanceMetadata
from app.services.ingestion.units import (
    get_physical_dimension,
    get_conversion_multiplier,
    normalize_emission_factor_value_and_unit
)
from app.services.ingestion.validator import DataQualityValidator
from app.services.ingestion.matching import FactorMatchingEngine

# ==============================================================================
# PART 1: SYNTHETIC TESTS (Isolated regression checks for units, scopes, provenance)
# ==============================================================================

def test_audit_passenger_vs_freight_transport_dimension_isolation():
    """Confirms passenger-km and tonne-km are isolated and cannot be cross-converted."""
    dim_pkm = get_physical_dimension("passenger-km")
    dim_tkm = get_physical_dimension("tonne-km")
    
    assert dim_pkm == "passenger_transport"
    assert dim_tkm == "freight_transport"
    assert dim_pkm != dim_tkm
    
    # Cross-dimensional conversion must fail
    valid, mult, formula = get_conversion_multiplier("passenger-km", "tkm")
    assert not valid
    assert mult == 0.0
    assert "Dimension mismatch" in formula

def test_audit_legitimate_service_units_review_required():
    """Legitimate service/functional units must return REVIEW_REQUIRED with UNSUPPORTED_UNIT note."""
    validator = DataQualityValidator()
    service_units = ["meal", "repas", "guest-night", "nuitée", "room per night", "page", "per fte working hour"]
    
    for u in service_units:
        dim = get_physical_dimension(u)
        assert dim.startswith("service_")
        
        # Test normalization does not alter factor value or force into kg/kWh
        norm_val, norm_unit, norm_dim, note = normalize_emission_factor_value_and_unit(2.5, u, "CO2e")
        assert norm_val == 2.5
        assert norm_dim.startswith("service_")
        assert "without physical base conversion" in note
        
        rec = NormalizedEmissionFactor(
            record_id=f"SYNTH_{u}",
            name=f"Service Factor for {u}",
            category="Services",
            activity_type="service",
            physical_dimension=norm_dim,
            factor_value=norm_val,
            factor_unit=norm_unit,
            original_value=2.5,
            original_unit=f"kg CO2e / {u}",
            source_dataset="SYNTHETIC",
            publication_version="2026",
            vintage_year=2026,
            geography="GB",
            provenance=ProvenanceMetadata(
                source_dataset="SYNTHETIC",
                source_filename="test.xlsx",
                row_number=10
            )
        )
        v_rec = validator.validate_record(rec)
        assert v_rec.validation_status == "REVIEW_REQUIRED"
        assert any("UNSUPPORTED_UNIT" in n for n in v_rec.validation_notes)

def test_audit_invalid_macro_ratios_rejected():
    """Statistical ratios and percentages are not emission factors and must be REJECTED."""
    validator = DataQualityValidator()
    invalid_units = ["%", "kwh / (m2.an)", "(tonne.km route) / (habitant.an)", "menage.an"]
    
    for inv in invalid_units:
        dim = get_physical_dimension(inv)
        assert dim == "invalid_unit"
        
        norm_val, norm_unit, norm_dim, note = normalize_emission_factor_value_and_unit(10.0, inv, "CO2e")
        assert norm_dim == "invalid_unit"
        
        rec = NormalizedEmissionFactor(
            record_id=f"SYNTH_INV_{inv}",
            name=f"Statistical ratio {inv}",
            category="Macro Ratios",
            activity_type="statistics",
            physical_dimension=norm_dim,
            factor_value=norm_val,
            factor_unit=norm_unit,
            original_value=10.0,
            original_unit=inv,
            source_dataset="SYNTHETIC",
            publication_version="2026",
            vintage_year=2026,
            geography="FR",
            provenance=ProvenanceMetadata(
                source_dataset="SYNTHETIC",
                source_filename="macro.csv",
                row_number=5
            )
        )
        v_rec = validator.validate_record(rec)
        assert v_rec.validation_status == "REJECTED"
        assert any("Statistical macro-indicator" in n for n in v_rec.validation_notes)

def test_audit_scope_conflict_penalty():
    """Matching engine must prioritize Direct Combustion (Scope 1) and penalize WTT when Scope 1 is requested."""
    f_combustion = NormalizedEmissionFactor(
        record_id="F_COMB",
        name="Diesel fuel combustion",
        category="Fuels",
        activity_type="fuel",
        physical_dimension="volume",
        factor_value=2.68,
        factor_unit="kg CO2e / L",
        original_value=2.68,
        original_unit="kg CO2e / L",
        source_dataset="SYNTHETIC",
        publication_version="2026",
        vintage_year=2026,
        geography="GB",
        lifecycle_scope="Scope 1",
        provenance=ProvenanceMetadata(source_dataset="SYNTHETIC", source_filename="f.xlsx", row_number=1)
    )
    f_wtt = NormalizedEmissionFactor(
        record_id="F_WTT",
        name="Diesel fuel upstream supply WTT",
        category="WTT- fuels",
        activity_type="fuel",
        physical_dimension="volume",
        factor_value=0.61,
        factor_unit="kg CO2e / L",
        original_value=0.61,
        original_unit="kg CO2e / L",
        source_dataset="SYNTHETIC",
        publication_version="2026",
        vintage_year=2026,
        geography="GB",
        lifecycle_scope="Scope 3",
        provenance=ProvenanceMetadata(source_dataset="SYNTHETIC", source_filename="f.xlsx", row_number=2)
    )
    engine = FactorMatchingEngine([f_combustion, f_wtt])
    
    # 1. Scope 1 explicitly requested -> combustion factor preferred
    req_s1 = ActivityDataRequirement(id="r1", label="Diesel fuel combustion", unit="L")
    res_s1 = engine.match_requirement(req_s1, target_boundary="Scope 1", target_geography="GB")
    assert res_s1.status == "MATCHED"
    assert res_s1.selected_candidate.factor.record_id == "F_COMB"
    
    # 2. WTT explicitly requested -> WTT factor preferred
    req_wtt = ActivityDataRequirement(id="r2", label="Diesel fuel upstream WTT", unit="L")
    res_wtt = engine.match_requirement(req_wtt, target_boundary="WTT", target_geography="GB")
    assert res_wtt.status == "MATCHED"
    assert res_wtt.selected_candidate.factor.record_id == "F_WTT"
    
    # 3. Ambiguous label without boundary -> REVIEW_REQUIRED flagging coexistence
    req_amb = ActivityDataRequirement(id="r3", label="Diesel fuel", unit="L")
    res_amb = engine.match_requirement(req_amb, target_geography="GB")
    assert res_amb.status == "REVIEW_REQUIRED"
    assert "Ambiguous system boundary" in res_amb.rejection_reason

def test_audit_archived_records_flagged():
    """Historical records with status 'Archivé' must be tagged REVIEW_REQUIRED."""
    validator = DataQualityValidator()
    rec = NormalizedEmissionFactor(
        record_id="SYNTH_ARCHIVE_1",
        name="Old Steel factor",
        description="Status: Archivé | Historic factor from 2018",
        category="Metals",
        activity_type="material",
        physical_dimension="mass",
        factor_value=1.5,
        factor_unit="kg CO2e / kg",
        original_value=1.5,
        original_unit="kg CO2e / kg",
        source_dataset="ADEME",
        publication_version="V20",
        vintage_year=2018,
        geography="FR",
        provenance=ProvenanceMetadata(source_dataset="ADEME", source_filename="base.csv", row_number=42)
    )
    v_rec = validator.validate_record(rec)
    assert v_rec.validation_status == "REVIEW_REQUIRED"
    assert any("Archivé" in n for n in v_rec.validation_notes)

# ==============================================================================
# PART 2: REAL STAGED RECORD MATCHING BENCHMARKS
# ==============================================================================

@pytest.fixture(scope="module")
def staged_factors():
    """Loads actual records from local staging directory."""
    staging_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../staging"))
    factors = []
    for fname in [
        "Baseline_Carbon_Dioxide_Emission_Database_Version_22.0.xlsx.json",
        "ghg-emission-factors-hub-2025.xlsx.json",
        "ghg-conversion-factors-2026-flat-format-revised.xlsx.json",
        "Base_Carbone_V23.6.csv.json"
    ]:
        fpath = os.path.join(staging_dir, fname)
        if os.path.exists(fpath):
            with open(fpath, "r", encoding="utf-8") as f:
                factors.extend([NormalizedEmissionFactor(**r) for r in json.load(f)])
    return factors

def test_audit_real_staged_indian_grid_electricity(staged_factors):
    """Benchmarks matching against real India CEA Grid factors."""
    engine = FactorMatchingEngine(staged_factors)
    req = ActivityDataRequirement(id="bench_in", label="Indian grid electricity consumption", unit="kWh")
    res = engine.match_requirement(req, target_geography="IN", target_vintage=2026)
    
    # Must identify CEA candidates with 2025-26 fiscal year
    assert len(res.candidates) > 0
    top_cand = res.candidates[0].factor
    assert top_cand.source_dataset == "INDIA_CEA"
    assert top_cand.vintage_year == 2026
    assert top_cand.geography == "IN"
    assert top_cand.factor_unit == "kg CO2 / kWh"
    assert top_cand.factor_value == pytest.approx(0.82261, rel=1e-3)
    # Review required because multiple grid variants exist (excl vs incl imports/RES)
    assert res.status == "REVIEW_REQUIRED"
    assert "Multiple plausible candidates" in res.rejection_reason

def test_audit_real_staged_us_egrid_camx(staged_factors):
    """Benchmarks matching against real US EPA eGRID subregion factors."""
    engine = FactorMatchingEngine(staged_factors)
    req = ActivityDataRequirement(id="bench_us", label="California grid electricity", unit="kWh")
    res = engine.match_requirement(req, target_geography="US", target_subregion="CAMX")
    
    assert res.status == "MATCHED"
    assert res.selected_candidate is not None
    factor = res.selected_candidate.factor
    assert factor.record_id == "EPA_2025_EGRID_CAMX"
    assert factor.source_dataset == "US_EPA"
    assert factor.geography == "US"
    assert factor.original_unit == "lb CO2 / MWh"
    assert factor.original_value == pytest.approx(436.655)
    # 436.655 lb/MWh * 0.45359237 / 1000 = 0.19806 kg CO2/kWh
    assert factor.factor_value == pytest.approx(0.19806, rel=1e-3)

def test_audit_real_staged_freight_transport_isolation(staged_factors):
    """Benchmarks freight transport matching ensuring passenger transport is strictly rejected."""
    engine = FactorMatchingEngine(staged_factors)
    req = ActivityDataRequirement(id="bench_freight", label="Road freight transport", unit="tkm")
    res = engine.match_requirement(req, target_geography="GB")
    
    assert len(res.candidates) > 0
    for cand in res.candidates:
        assert cand.factor.physical_dimension == "freight_transport"
        assert cand.factor.factor_unit in ["kg CO2e / tkm", "kg CO2 / tkm"]
        # Ensure passenger travel is never accepted
        assert "passenger" not in cand.factor.factor_unit.lower()

def test_audit_real_staged_steel_cradle_to_gate(staged_factors):
    """Benchmarks cradle-to-gate steel material factor matching:
    1. Primary structural steel in GB must return NEEDS_FACTOR because UK DEFRA only contains steel cans.
    2. Primary steel cans packaging in GB must match DEFRA's steel cans factor.
    3. Primary steel in FR must match ADEME Base Carbone.
    """
    engine = FactorMatchingEngine(staged_factors)
    
    # 1. Structural steel in GB - cannot match steel cans
    req_struct = ActivityDataRequirement(id="bench_steel", label="Primary structural steel production", unit="kg", product_form="structural", material_origin="primary")
    res_struct = engine.match_requirement(req_struct, target_geography="GB")
    assert res_struct.status == "NEEDS_FACTOR"
    assert res_struct.selected_candidate is None
    assert any("Product form mismatch" in flag for c in res_struct.candidates for flag in c.incompatibility_flags)
    
    # 2. Steel cans packaging in GB - matches DEFRA steel cans
    req_cans = ActivityDataRequirement(id="bench_cans", label="Primary steel cans packaging", unit="kg", product_form="can_packaging", material_origin="primary")
    res_cans = engine.match_requirement(req_cans, target_geography="GB")
    assert res_cans.status == "MATCHED"
    assert res_cans.selected_candidate is not None
    assert "steel cans" in res_cans.selected_candidate.factor.name.lower()
    assert res_cans.selected_candidate.factor.provenance.source_filename == "ghg-conversion-factors-2026-flat-format-revised.xlsx"
    
    # 3. Steel in FR - matches ADEME Base Carbone
    req_fr = ActivityDataRequirement(id="bench_fr", label="Primary steel production", unit="kg", material_origin="primary")
    res_fr = engine.match_requirement(req_fr, target_geography="FR")
    assert res_fr.status == "MATCHED"
    assert res_fr.selected_candidate is not None
    assert "steel" in res_fr.selected_candidate.factor.name.lower()
    assert res_fr.selected_candidate.factor.provenance.source_filename == "Base_Carbone_V23.6.csv"

def test_audit_staging_file_reconciliation():
    """Audits backend/staging/ files and reconciles 100% of record counts with staging_summary.json."""
    staging_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../staging"))
    summary_path = os.path.join(staging_dir, "staging_summary.json")
    assert os.path.exists(summary_path), "staging_summary.json must exist"
    
    with open(summary_path, "r", encoding="utf-8") as f:
        summary = json.load(f)
        
    for ds_name, ds in summary["datasets"].items():
        fname = ds["source_file"]
        json_path = os.path.join(staging_dir, f"{fname}.json")
        assert os.path.exists(json_path), f"Staged JSON file {json_path} must exist"
        
        with open(json_path, "r", encoding="utf-8") as f:
            records = json.load(f)
            
        # Reconcile exact counts
        assert len(records) == ds["total_parsed"], f"Record count in {fname}.json ({len(records)}) does not match summary ({ds['total_parsed']})"
        
        # Verify 100% ID uniqueness
        rec_ids = [r["record_id"] for r in records]
        assert len(set(rec_ids)) == len(rec_ids), f"Duplicate record IDs found in {fname}.json"
        
        # Verify provenance completeness
        for r in records:
            prov = r.get("provenance")
            assert prov is not None
            assert prov.get("source_filename") is not None
            assert prov.get("row_number") is not None
