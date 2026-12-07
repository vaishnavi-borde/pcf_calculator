import os
import json
from typing import Optional
import pytest
from app.services.lifecycle.models import ActivityDataRequirement
from app.services.ingestion.models import NormalizedEmissionFactor, ProvenanceMetadata
from app.services.ingestion.matching import FactorMatchingEngine

def make_factor(
    record_id: str,
    name: str,
    unit: str,
    dim: str,
    val: float,
    geo: str = "GB",
    year: int = 2026,
    category: Optional[str] = None,
    source_dataset: str = "TEST_DATASET",
    gas_basis: str = "CO2e",
    lifecycle_scope: str = "Cradle-to-Gate",
    description: str = ""
) -> NormalizedEmissionFactor:
    if category is None:
        category = "Materials" if dim == "mass" else ("Energy" if dim == "energy" else "Transport")
    return NormalizedEmissionFactor(
        record_id=record_id,
        name=name,
        category=category,
        activity_type="material" if dim == "mass" else ("electricity" if dim == "energy" else "transport"),
        physical_dimension=dim,
        factor_value=val,
        factor_unit=unit,
        gas_basis=gas_basis,
        original_value=val,
        original_unit=unit,
        source_dataset=source_dataset,
        publication_version="1.0",
        vintage_year=year,
        geography=geo,
        lifecycle_scope=lifecycle_scope,
        description=description,
        provenance=ProvenanceMetadata(
            source_dataset=source_dataset,
            source_filename="test_source.xlsx",
            row_number=101
        ),
        validation_status="VALIDATED"
    )

# 1. Regression Test 1: Steel-can production cannot match structural steel production
def test_steel_can_cannot_match_structural_steel():
    f_cans = make_factor(
        record_id="DEFRA_STEEL_CANS",
        name="Metal: steel cans",
        unit="kg CO2e / kg",
        dim="mass",
        val=2.54,
        category="Material use",
        description="Tinplate steel cans packaging"
    )
    engine = FactorMatchingEngine([f_cans])
    
    req_structural = ActivityDataRequirement(
        id="req_structural_1",
        label="Primary structural steel production",
        unit="kg",
        product_form="structural",
        material_origin="primary"
    )
    
    result = engine.match_requirement(req_structural)
    
    assert result.status == "NEEDS_FACTOR"
    assert result.selected_candidate is None
    assert result.rejection_reason is not None
    # Verify incompatibility flag was attached to the candidate
    assert len(result.candidates) > 0
    can_candidate = result.candidates[0]
    assert any("Product form mismatch" in flag for flag in can_candidate.incompatibility_flags)

# 2. Regression Test 2: Legitimate structural-steel factor matches when scope and form align
def test_legitimate_structural_steel_matches():
    f_cans = make_factor(
        record_id="DEFRA_STEEL_CANS",
        name="Metal: steel cans",
        unit="kg CO2e / kg",
        dim="mass",
        val=2.54,
        category="Material use",
        description="Tinplate steel cans packaging"
    )
    f_structural = make_factor(
        record_id="ADEME_STRUCTURAL_STEEL",
        name="Primary structural steel sections",
        unit="kg CO2e / kg",
        dim="mass",
        val=2.15,
        category="Construction materials",
        description="Heavy structural steel beam and section production from virgin iron ore",
        geo="GB",
        year=2026
    )
    engine = FactorMatchingEngine([f_cans, f_structural])
    
    req_structural = ActivityDataRequirement(
        id="req_structural_2",
        label="Primary structural steel beam",
        unit="kg",
        geography="GB",
        product_form="structural",
        material_origin="primary"
    )
    
    result = engine.match_requirement(req_structural, target_geography="GB")
    
    assert result.status == "MATCHED"
    assert result.selected_candidate is not None
    assert result.selected_candidate.factor.record_id == "ADEME_STRUCTURAL_STEEL"
    assert any("product form match" in r.lower() for r in result.selected_candidate.compatibility_reasons)
    assert not result.selected_candidate.incompatibility_flags

# 3. Regression Test 3: Ambiguous CEA electricity variants require review; explicit variant matches
def test_ambiguous_cea_grid_requires_review():
    f_cea_excl = make_factor(
        record_id="CEA_EXCL_RES",
        name="Grid Electricity (excl. imports)",
        unit="kg CO2 / kWh",
        dim="energy",
        val=0.715,
        geo="IN",
        year=2025,
        category="Electricity Grid",
        source_dataset="INDIA_CEA",
        gas_basis="CO2",
        description="Thermal generation basis excluding cross-border imports without RES"
    )
    f_cea_res = make_factor(
        record_id="CEA_INCL_RES",
        name="Grid Electricity (incl. imports & RES)",
        unit="kg CO2 / kWh",
        dim="energy",
        val=0.580,
        geo="IN",
        year=2025,
        category="Electricity Grid",
        source_dataset="INDIA_CEA",
        gas_basis="CO2",
        description="Grid generation including cross-border electricity imports and renewable energy sources"
    )
    engine = FactorMatchingEngine([f_cea_excl, f_cea_res])
    
    # Ambiguous requirement without specified accounting basis
    req_ambiguous = ActivityDataRequirement(
        id="req_cea_ambiguous",
        label="Grid electricity",
        unit="kWh",
        geography="IN"
    )
    res_ambiguous = engine.match_requirement(req_ambiguous, target_geography="IN")
    
    assert res_ambiguous.status == "REVIEW_REQUIRED"
    assert res_ambiguous.selected_candidate is None
    assert "Ambiguous grid accounting basis" in res_ambiguous.rejection_reason
    assert len(res_ambiguous.candidates) >= 2
    
    # Explicit accounting basis requirement
    req_explicit = ActivityDataRequirement(
        id="req_cea_explicit",
        label="Grid electricity (incl. imports & RES)",
        unit="kWh",
        geography="IN",
        accounting_basis="incl. RES"
    )
    res_explicit = engine.match_requirement(req_explicit, target_geography="IN", target_accounting_basis="incl. RES")
    
    assert res_explicit.status == "MATCHED"
    assert res_explicit.selected_candidate is not None
    assert res_explicit.selected_candidate.factor.record_id == "CEA_INCL_RES"

# 4. Regression Test 4: Mineral-diesel and biofuel-blend factors remain distinguishable
def test_mineral_diesel_vs_biofuel_blend_distinguishable():
    f_mineral = make_factor(
        record_id="DEFRA_DIESEL_MINERAL",
        name="Diesel (100% mineral diesel)",
        unit="kg CO2e / L",
        dim="volume",
        val=2.705,
        category="Liquid fuels",
        lifecycle_scope="Scope 1",
        description="100% mineral fossil diesel fuel combustion without biofuel addition"
    )
    f_bioblend = make_factor(
        record_id="DEFRA_DIESEL_BIOBLEND",
        name="Diesel (average biofuel blend)",
        unit="kg CO2e / L",
        dim="volume",
        val=2.680,
        category="Liquid fuels",
        lifecycle_scope="Scope 1",
        description="Commercial diesel containing average biofuel blend (B7)"
    )
    engine = FactorMatchingEngine([f_mineral, f_bioblend])
    
    # Requirement specifying 100% mineral diesel
    req_mineral = ActivityDataRequirement(
        id="req_diesel_mineral",
        label="100% mineral diesel fuel",
        unit="L",
        lifecycle_boundary="Scope 1"
    )
    res_mineral = engine.match_requirement(req_mineral)
    assert res_mineral.status == "MATCHED"
    assert res_mineral.selected_candidate.factor.record_id == "DEFRA_DIESEL_MINERAL"
    
    # Requirement specifying commercial average biofuel blend
    req_bioblend = ActivityDataRequirement(
        id="req_diesel_blend",
        label="Diesel (average biofuel blend)",
        unit="L",
        lifecycle_boundary="Scope 1"
    )
    res_bioblend = engine.match_requirement(req_bioblend)
    assert res_bioblend.status == "MATCHED"
    assert res_bioblend.selected_candidate.factor.record_id == "DEFRA_DIESEL_BIOBLEND"

# 5. Regression Test 5: Scope 1 combustion cannot be substituted for Scope 3 WTT, or vice versa
def test_scope1_combustion_cannot_substitute_wtt():
    f_combust = make_factor(
        record_id="DIESEL_SCOPE1",
        name="Diesel - Direct Combustion",
        unit="kg CO2e / L",
        dim="volume",
        val=2.68,
        category="Liquid fuels",
        lifecycle_scope="Scope 1",
        description="Direct combustion of diesel in internal combustion engine"
    )
    f_wtt = make_factor(
        record_id="DIESEL_SCOPE3_WTT",
        name="Diesel - Well-to-tank (WTT)",
        unit="kg CO2e / L",
        dim="volume",
        val=0.611,
        category="WTT - fuels",
        lifecycle_scope="Scope 3",
        description="Upstream well-to-tank refining and distribution of diesel fuel"
    )
    engine = FactorMatchingEngine([f_combust, f_wtt])
    
    # Request Scope 1 combustion
    req_combust = ActivityDataRequirement(
        id="req_combust",
        label="Diesel fuel combustion emissions",
        unit="L",
        lifecycle_boundary="Scope 1"
    )
    res_combust = engine.match_requirement(req_combust, target_boundary="Scope 1")
    assert res_combust.status == "MATCHED"
    assert res_combust.selected_candidate.factor.record_id == "DIESEL_SCOPE1"
    assert res_combust.selected_candidate.boundary_fit == "EXACT_SCOPE_1"
    
    # Request Scope 3 upstream WTT
    req_wtt = ActivityDataRequirement(
        id="req_wtt",
        label="Diesel fuel upstream well-to-tank supply",
        unit="L",
        lifecycle_boundary="Scope 3 WTT"
    )
    res_wtt = engine.match_requirement(req_wtt, target_boundary="Scope 3 WTT")
    assert res_wtt.status == "MATCHED"
    assert res_wtt.selected_candidate.factor.record_id == "DIESEL_SCOPE3_WTT"
    assert res_wtt.selected_candidate.boundary_fit == "EXACT_SCOPE_3_WTT"

# 6. Regression Test 6: CO2 and CO2e remain distinguishable in data models and matching decisions
def test_co2_vs_co2e_distinguishable():
    f_co2e = make_factor(
        record_id="HEAT_CO2E",
        name="Industrial Heat Generation",
        unit="kg CO2e / kWh",
        dim="energy",
        val=0.32,
        gas_basis="CO2e",
        description="Comprehensive greenhouse gas assessment including CO2, CH4, and N2O"
    )
    f_co2 = make_factor(
        record_id="HEAT_CO2_ONLY",
        name="Industrial Heat Generation",
        unit="kg CO2 / kWh",
        dim="energy",
        val=0.29,
        gas_basis="CO2",
        description="Carbon dioxide emissions only, excluding non-CO2 GHGs"
    )
    engine = FactorMatchingEngine([f_co2e, f_co2])
    
    # Requirement explicitly asking for CO2e
    req = ActivityDataRequirement(
        id="req_heat",
        label="Industrial Heat Generation CO2e",
        unit="kWh"
    )
    res = engine.match_requirement(req)
    
    # CO2e candidate receives EXACT_CO2e and no flag; CO2 candidate receives PORTION_CO2
    assert res.status == "MATCHED"
    assert res.selected_candidate.factor.record_id == "HEAT_CO2E"
    assert res.selected_candidate.gas_basis_match == "EXACT_CO2e"

# 7. Regression Test 7: Incompatible geography, vintage, or lifecycle scope is rejected or flagged
def test_incompatible_geography_rejected():
    f_us = make_factor(
        record_id="US_GRID",
        name="Electricity Grid Mix US",
        unit="kg CO2e / kWh",
        dim="energy",
        val=0.45,
        geo="US",
        year=2026
    )
    engine = FactorMatchingEngine([f_us])
    
    req_india = ActivityDataRequirement(
        id="req_grid_in",
        label="Electricity Grid Mix India",
        unit="kWh",
        geography="IN"
    )
    res = engine.match_requirement(req_india, target_geography="IN")
    
    # Geographically incompatible factor without alternatives must not match as preferred
    assert res.status == "NEEDS_FACTOR"
    assert res.selected_candidate is None
    assert len(res.candidates) > 0
    candidate = res.candidates[0]
    assert candidate.geographic_fit == "PROXY"
    assert any("Geographic mismatch" in flag for flag in candidate.incompatibility_flags)

# 8. Regression Test 8: Compatible factors continue to match cleanly
def test_compatible_factors_continue_to_match():
    f_timber = make_factor(
        record_id="TIMBER_01",
        name="Sawn Timber softwood raw material",
        unit="kg CO2e / kg",
        dim="mass",
        val=0.45,
        geo="GB",
        year=2026,
        category="Timber"
    )
    engine = FactorMatchingEngine([f_timber])
    
    req = ActivityDataRequirement(
        id="req_wood",
        label="Sawn Timber softwood",
        unit="kg",
        geography="GB"
    )
    res = engine.match_requirement(req, target_geography="GB")
    
    assert res.status == "MATCHED"
    assert res.selected_candidate is not None
    assert res.selected_candidate.factor.record_id == "TIMBER_01"
    assert res.selected_candidate.match_score >= 0.70
    assert res.selected_candidate.recommendation == "PREFERRED"

# 9. Regression Test 9: Missing or ambiguous factors never result in fabricated values or silent zeroes
def test_missing_factor_never_fabricates_zero():
    f_timber = make_factor(
        record_id="TIMBER_01",
        name="Sawn Timber softwood",
        unit="kg CO2e / kg",
        dim="mass",
        val=0.45
    )
    engine = FactorMatchingEngine([f_timber])
    
    # Completely unmatched activity
    req_unknown = ActivityDataRequirement(
        id="req_mysterious",
        label="Xenon Hyperdrive Propellant",
        unit="kg"
    )
    res = engine.match_requirement(req_unknown)
    
    assert res.status == "NEEDS_FACTOR"
    assert res.selected_candidate is None
    assert res.rejection_reason is not None
    # Verify no synthetic or fabricated factor value is injected
    assert not hasattr(res, "factor_value") or getattr(res, "factor_value", None) is None

# 10. Regression Test 10: Matching results retain complete source provenance and explain decisions
def test_matching_retains_provenance_and_audit_explanation():
    f_elec = make_factor(
        record_id="UK_GRID_2026",
        name="Grid Electricity UK",
        unit="kg CO2e / kWh",
        dim="energy",
        val=0.21,
        geo="GB",
        year=2026,
        source_dataset="UK_DEFRA",
        category="UK Electricity"
    )
    engine = FactorMatchingEngine([f_elec])
    
    req = ActivityDataRequirement(
        id="req_uk_elec",
        label="Grid Electricity UK",
        unit="kWh",
        geography="GB"
    )
    res = engine.match_requirement(req, target_geography="GB")
    
    assert res.status == "MATCHED"
    selected = res.selected_candidate
    assert selected is not None
    
    # Provenance fields must be fully populated
    prov = selected.factor.provenance
    assert prov is not None
    assert prov.source_dataset == "UK_DEFRA"
    assert prov.source_filename == "test_source.xlsx"
    assert prov.row_number == 101
    
    # Audit explanation and compatibility reasons must explain the decision
    assert res.audit_explanation is not None
    assert len(res.audit_explanation) > 20
    assert len(selected.compatibility_reasons) > 0
    assert any("exact country 'GB'" in r for r in selected.compatibility_reasons)

# ==============================================================================
# PART 2: REGRESSION TESTS FOR PRODUCT-FORM CANONICALIZATION (PHASE 10.6 BUGFIX)
# ==============================================================================

@pytest.fixture(scope="module")
def staged_defra_factors():
    staging_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "../staging/ghg-conversion-factors-2026-flat-format-revised.xlsx.json"))
    with open(staging_file, "r", encoding="utf-8") as f:
        return [NormalizedEmissionFactor(**r) for r in json.load(f)]

# Test A — Natural-language steel cans
def test_product_form_canonicalization_steel_cans(staged_defra_factors):
    """
    Test A — Natural-language steel cans
    Request product_form="steel cans".
    Label: steel cans - primary material production.
    Geography: GB.
    Unit: kg.
    Material origin: primary.
    Vintage: 2026.
    Expected status: MATCHED.
    Expected factor ID: DEFRA_2026_19_504_5116_15_1.
    Assert that the selected candidate has no incompatibility flags.
    """
    engine = FactorMatchingEngine(staged_defra_factors)
    req = ActivityDataRequirement(
        id="test_nl_steel_cans",
        label="steel cans - primary material production",
        unit="kg",
        geography="GB",
        lifecycle_boundary="cradle-to-gate",
        accounting_basis="CO2e",
        product_form="steel cans",
        material_origin="primary"
    )
    res = engine.match_requirement(req, target_geography="GB", target_vintage=2026)
    assert res.status == "MATCHED", f"Expected MATCHED, got {res.status}: {res.rejection_reason}"
    assert res.selected_candidate is not None
    assert res.selected_candidate.factor.record_id == "DEFRA_2026_19_504_5116_15_1"
    assert not res.selected_candidate.incompatibility_flags

# Test B — Structural steel safety
def test_product_form_structural_steel_safety(staged_defra_factors):
    """
    Test B — Structural steel safety
    Request product_form="structural steel".
    Label: structural steel beam - primary material production.
    Geography: GB.
    Unit: kg.
    Material origin: primary.
    Expected status: NEEDS_FACTOR.
    Expected selected candidate: None.
    Ensure a steel-cans factor cannot be selected for structural steel.
    """
    engine = FactorMatchingEngine(staged_defra_factors)
    req = ActivityDataRequirement(
        id="test_nl_structural_steel",
        label="structural steel beam - primary material production",
        unit="kg",
        geography="GB",
        lifecycle_boundary="cradle-to-gate",
        accounting_basis="CO2e",
        product_form="structural steel",
        material_origin="primary"
    )
    res = engine.match_requirement(req, target_geography="GB", target_vintage=2026)
    assert res.status == "NEEDS_FACTOR", f"Expected NEEDS_FACTOR, got {res.status}"
    assert res.selected_candidate is None
    # Ensure steel-cans factors in candidates carry product form mismatch flag
    assert len(res.candidates) > 0
    assert any("Product form mismatch" in flag for c in res.candidates for flag in c.incompatibility_flags)

# Test C — Existing canonical form
def test_product_form_existing_canonical_form(staged_defra_factors):
    """
    Test C — Existing canonical form
    Confirm that product_form="can_packaging" continues to work.
    """
    engine = FactorMatchingEngine(staged_defra_factors)
    req = ActivityDataRequirement(
        id="test_canonical_cans",
        label="steel cans - primary material production",
        unit="kg",
        geography="GB",
        lifecycle_boundary="cradle-to-gate",
        accounting_basis="CO2e",
        product_form="can_packaging",
        material_origin="primary"
    )
    res = engine.match_requirement(req, target_geography="GB", target_vintage=2026)
    assert res.status == "MATCHED", f"Expected MATCHED, got {res.status}: {res.rejection_reason}"
    assert res.selected_candidate is not None
    assert res.selected_candidate.factor.record_id == "DEFRA_2026_19_504_5116_15_1"
    assert not res.selected_candidate.incompatibility_flags

# ==============================================================================
# PART 3: REGRESSION TESTS FOR INDIAN CEA GRID ACCOUNTING VARIANTS
# ==============================================================================

@pytest.fixture(scope="module")
def staged_cea_factors():
    staging_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "../staging/Baseline_Carbon_Dioxide_Emission_Database_Version_22.0.xlsx.json"))
    with open(staging_file, "r", encoding="utf-8") as f:
        return [NormalizedEmissionFactor(**r) for r in json.load(f)]

# Test A — Explicitly excluding imports
def test_explicit_cea_excluding_imports(staged_cea_factors):
    """
    Test A — Explicitly excluding imports
    Request:
    - Label: India grid electricity weighted average emission rate excluding imports
    - Unit: kWh
    - Geography: IN
    - Lifecycle boundary: electricity generation
    - Accounting basis: CO2
    - Target vintage: 2025
    Expected:
    - Status: MATCHED
    - Selected factor ID: CEA_V22_EXCL_Weighted_Average_Emission_Rate_2025
    - Selected factor name identifies the excluding-imports variant.
    - No incompatibility flags on the selected candidate.
    - The selected factor remains identified as CO2-only, not CO2e.
    """
    engine = FactorMatchingEngine(staged_cea_factors)
    req = ActivityDataRequirement(
        id="test_cea_excl_imports_explicit",
        label="India grid electricity weighted average emission rate excluding imports",
        unit="kWh",
        geography="IN",
        lifecycle_boundary="electricity generation",
        accounting_basis="CO2"
    )
    res = engine.match_requirement(req, target_geography="IN", target_vintage=2025)
    assert res.status == "MATCHED", f"Expected MATCHED, got {res.status}: {res.rejection_reason}"
    assert res.selected_candidate is not None
    assert res.selected_candidate.factor.record_id == "CEA_V22_EXCL_Weighted_Average_Emission_Rate_2025"
    assert "excl. imports" in res.selected_candidate.factor.name.lower()
    assert not res.selected_candidate.incompatibility_flags
    assert res.selected_candidate.factor.gas_basis == "CO2"
    assert res.selected_candidate.gas_basis_match == "PORTION_CO2"

# Test B — Unspecified accounting variant
def test_unspecified_cea_variant_requires_review(staged_cea_factors):
    """
    Test B — Unspecified accounting variant
    Request:
    - Label: Indian grid electricity consumption
    - Unit: kWh
    - Geography: IN
    - Accounting basis: CO2
    - Target vintage: 2025
    Expected:
    - Status: REVIEW_REQUIRED
    - Selected candidate: None
    - Rejection reason explains the ambiguous CEA accounting variants.
    """
    engine = FactorMatchingEngine(staged_cea_factors)
    req = ActivityDataRequirement(
        id="test_cea_unspecified",
        label="Indian grid electricity consumption",
        unit="kWh",
        geography="IN",
        lifecycle_boundary="electricity generation",
        accounting_basis="CO2"
    )
    res = engine.match_requirement(req, target_geography="IN", target_vintage=2025)
    assert res.status == "REVIEW_REQUIRED"
    assert res.selected_candidate is None
    assert "Ambiguous grid accounting basis" in res.rejection_reason
    assert "Multiple India CEA variants exist" in res.rejection_reason

# Test C — Explicitly including imports
def test_explicit_cea_including_imports(staged_cea_factors):
    """
    Test C — Explicitly including imports
    Confirm that a request explicitly specifying including imports cannot select
    an excluding-imports factor, and selects the matching including-imports variant.
    """
    engine = FactorMatchingEngine(staged_cea_factors)
    req = ActivityDataRequirement(
        id="test_cea_incl_imports_explicit",
        label="India grid electricity weighted average emission rate including imports",
        unit="kWh",
        geography="IN",
        lifecycle_boundary="electricity generation",
        accounting_basis="CO2"
    )
    res = engine.match_requirement(req, target_geography="IN", target_vintage=2025)
    assert res.status == "MATCHED", f"Expected MATCHED, got {res.status}: {res.rejection_reason}"
    assert res.selected_candidate is not None
    assert res.selected_candidate.factor.record_id == "CEA_V22_INCL_Weighted_Average_Emission_Rate_(2)_2025"
    assert "incl. imports" in res.selected_candidate.factor.name.lower()
    assert "excl. imports" not in res.selected_candidate.factor.name.lower()
    assert not res.selected_candidate.incompatibility_flags

# Test D — Renewable-energy variant
def test_explicit_cea_renewable_energy_variants(staged_cea_factors):
    """
    Test D — Renewable-energy variant
    Verify that explicitly requesting inclusion of RES distinguishes RES-inclusive factors
    from non-RES variants. Also ensure that explicit RES exclusion is not accidentally treated as RES inclusion.
    """
    engine = FactorMatchingEngine(staged_cea_factors)
    
    # 1. Explicitly requesting RES (with excluding imports)
    req_res = ActivityDataRequirement(
        id="test_cea_res_incl",
        label="India grid electricity weighted average emission rate including RES excluding imports",
        unit="kWh",
        geography="IN",
        lifecycle_boundary="electricity generation",
        accounting_basis="CO2"
    )
    res_res = engine.match_requirement(req_res, target_geography="IN", target_vintage=2025)
    assert res_res.status == "MATCHED", f"Expected MATCHED, got {res_res.status}: {res_res.rejection_reason}"
    assert res_res.selected_candidate is not None
    assert res_res.selected_candidate.factor.record_id == "CEA_V22_EXCL_Weighted_Average_Grid_Emission_Rate_(Incl._RES,Captive)_2025"
    assert "incl. res" in res_res.selected_candidate.factor.name.lower()
    assert not res_res.selected_candidate.incompatibility_flags

    # 2. Explicitly excluding RES (without RES / thermal) must select non-RES factor, NOT RES-inclusive
    req_no_res = ActivityDataRequirement(
        id="test_cea_res_excl",
        label="India grid electricity weighted average emission rate excluding RES excluding imports",
        unit="kWh",
        geography="IN",
        lifecycle_boundary="electricity generation",
        accounting_basis="CO2"
    )
    res_no_res = engine.match_requirement(req_no_res, target_geography="IN", target_vintage=2025)
    assert res_no_res.status == "MATCHED", f"Expected MATCHED, got {res_no_res.status}: {res_no_res.rejection_reason}"
    assert res_no_res.selected_candidate is not None
    assert res_no_res.selected_candidate.factor.record_id == "CEA_V22_EXCL_Weighted_Average_Emission_Rate_2025"
    assert "incl. res" not in res_no_res.selected_candidate.factor.name.lower()
    assert not res_no_res.selected_candidate.incompatibility_flags

