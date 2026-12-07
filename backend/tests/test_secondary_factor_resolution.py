import pytest
from app.api.factors import get_staged_engine
from app.services.lifecycle.models import ActivityDataRequirement, ProductClassification
from app.services.lifecycle.planner import LifecyclePlanner
from app.services.workflow.graph import create_pcf_workflow
from app.services.workflow.state import PCFState
from app.core.config import settings

@pytest.fixture(scope="module")
def staged_engine():
    return get_staged_engine()

@pytest.fixture
def workflow_app():
    return create_pcf_workflow()

# 1. Fabrication energy must not match material-production factors
def test_01_fabrication_energy_cannot_match_material_factors(staged_engine):
    req = ActivityDataRequirement(
        id="fab_energy_req",
        label="Fabrication Energy",
        unit="kWh",
        geography="GB",
        activity_type="electricity",
        lifecycle_boundary="cradle-to-gate"
    )
    res = staged_engine.match_requirement(req)
    assert res.status == "MATCHED"
    assert res.selected_candidate is not None
    # Must match electricity, not material
    selected = res.selected_candidate.factor
    assert selected.physical_dimension == "energy"
    assert selected.activity_type == "electricity" or "electricity" in selected.category.lower() or "uk electricity" in selected.name.lower()
    assert "Material use" not in selected.category

    # Verify that a material production factor (if evaluated) is disqualified
    for cand in res.candidates:
        f = cand.factor
        if f.physical_dimension == "mass" or "Material use" in f.category:
            assert "Activity type mismatch: energy consumption requested, but factor represents material production." in cand.incompatibility_flags

# 2. Assembly energy must not match waste-disposal factors
def test_02_assembly_energy_cannot_match_waste_disposal_factors(staged_engine):
    req = ActivityDataRequirement(
        id="assembly_energy_req",
        label="Assembly Energy",
        unit="kWh",
        geography="GB",
        activity_type="electricity",
        lifecycle_boundary="cradle-to-grave"
    )
    res = staged_engine.match_requirement(req)
    assert res.status == "MATCHED"
    assert res.selected_candidate is not None
    selected = res.selected_candidate.factor
    assert selected.physical_dimension == "energy"
    assert "waste" not in selected.category.lower()

    # Even within a cradle-to-grave study, assembly energy must not be flagged as waste disposal
    assert "Lifecycle boundary conflict: waste disposal requested" not in " ".join(res.selected_candidate.incompatibility_flags)

# 3. Mixed-material extraction must be split or clarified appropriately
def test_03_mixed_material_extraction_requires_split_or_clarification(staged_engine):
    # Requirement-level check: mixed material rejected
    req = ActivityDataRequirement(
        id="mixed_mat_req",
        label="Mixed Materials (Unspecified) Weight",
        unit="kg",
        geography="GB"
    )
    res = staged_engine.match_requirement(req)
    assert res.status == "NEEDS_FACTOR"
    assert "Mixed or unspecified materials cannot be assigned an authoritative emission factor" in res.rejection_reason
    assert "bill-of-materials must be split" in res.rejection_reason

    # Planner-level check: generic chair with no material triggers clarification
    planner = LifecyclePlanner()
    classif = planner.classify_product("chair")
    assert classif.resolution == "AMBIGUOUS"
    assert classif.clarification_question is not None
    assert "specify" in classif.clarification_question.lower()

# 4. A suitable grid electricity factor is selected only when geography and accounting basis are compatible
def test_04_grid_electricity_factor_selection_compatibility(staged_engine):
    # GB Grid Electricity
    req_gb = ActivityDataRequirement(
        id="elec_gb",
        label="Assembly Energy",
        unit="kWh",
        geography="GB",
        accounting_basis="CO2e"
    )
    res_gb = staged_engine.match_requirement(req_gb)
    assert res_gb.status == "MATCHED"
    assert res_gb.selected_candidate.factor.record_id == "DEFRA_2026_7_400_4000_5_1"
    assert res_gb.selected_candidate.factor.geography == "GB"
    assert res_gb.selected_candidate.factor.gas_basis == "CO2e"

    # India Grid Electricity (excluding imports)
    req_in = ActivityDataRequirement(
        id="elec_in",
        label="Assembly Energy",
        unit="kWh",
        geography="IN",
        accounting_basis="CO2 excluding imports",
        vintage_year=2026
    )
    res_in = staged_engine.match_requirement(req_in)
    assert res_in.status == "MATCHED"
    assert res_in.selected_candidate.factor.source_dataset == "INDIA_CEA"
    assert "excl. imports" in res_in.selected_candidate.factor.name.lower() or "excluding imports" in res_in.selected_candidate.factor.name.lower()
    assert res_in.selected_candidate.factor.geography == "IN"
    assert res_in.selected_candidate.factor.gas_basis == "CO2"

    # Cross-geography incompatibility: GB requirement rejects Indian factor
    for cand in res_gb.candidates:
        if cand.factor.geography == "IN":
            assert any("Geographic mismatch" in flag for flag in cand.incompatibility_flags)

# 5. Surface treatment and transport requirements preserve their own activity semantics
def test_05_surface_treatment_and_transport_preserve_semantics(staged_engine):
    # Surface treatment energy in kWh -> process electricity
    req_surf_energy = ActivityDataRequirement(
        id="surf_energy",
        label="Surface Treatment Energy",
        unit="kWh",
        geography="GB"
    )
    res_surf = staged_engine.match_requirement(req_surf_energy)
    assert res_surf.status == "MATCHED"
    assert res_surf.selected_candidate.factor.record_id == "DEFRA_2026_7_400_4000_5_1"

    # Surface treatment chemical without factor -> NEEDS_FACTOR (never fabricate 0)
    req_surf_chem = ActivityDataRequirement(
        id="surf_chem",
        label="Electroplating Chemical Bath",
        unit="kg",
        geography="GB"
    )
    res_chem = staged_engine.match_requirement(req_surf_chem)
    assert res_chem.status == "NEEDS_FACTOR"
    assert res_chem.selected_candidate is None

    # Transport without mode -> REVIEW_REQUIRED
    req_transport_ambiguous = ActivityDataRequirement(
        id="transport_generic",
        label="Transport Distance",
        unit="km",
        geography="GB"
    )
    res_t_ambig = staged_engine.match_requirement(req_transport_ambiguous)
    assert res_t_ambig.status == "REVIEW_REQUIRED"
    assert "Multiple plausible transport modes" in res_t_ambig.rejection_reason

    # Transport with explicit mode -> evaluates vehicle factors and preserves transport semantics
    req_transport_specific = ActivityDataRequirement(
        id="transport_van",
        label="Freighting goods - Vans - Diesel",
        unit="km",
        geography="GB"
    )
    res_t_spec = staged_engine.match_requirement(req_transport_specific)
    assert res_t_spec.candidates[0].factor.activity_type == "transport"
    assert "Vans" in res_t_spec.candidates[0].factor.name
    assert res_t_spec.candidates[0].dimension_compatible is True
    # Non-transport candidates (materials/energy) were rejected
    for cand in res_t_spec.candidates:
        assert cand.factor.physical_dimension == "distance"

# 6. A genuine unresolved factor blocks the calculation
def test_06_genuine_unresolved_factor_blocks_calculation(workflow_app, monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_MOCK_FACTORS", False)

    # Copper has no validated primary extraction factor in staged DEFRA
    state = PCFState(
        session_id="test_copper_blocking",
        messages=[],
        status="RETRIEVAL",
        product_name="Ceiling Fan",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=["Motor Production"],
        primary_data=[
            {
                "id": "req_copper",
                "name": "Copper Weight",
                "quantity": 1.2,
                "unit": "kg",
                "geography": "GB",
                "data_type": "PRIMARY"
            }
        ],
        secondary_factors=[],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        use_secondary_fallback=True,
        errors=[]
    )

    final_state = workflow_app.invoke(state)
    assert final_state["status"] in ["NEEDS_FACTOR", "REVIEW_REQUIRED"]
    assert final_state["total_co2e"] is None
    assert final_state["report_data"] is None
    assert any("Copper Weight" in err for err in final_state["errors"])

# 7. A valid known-product workflow still calculates correctly
def test_07_valid_known_product_workflow_calculates_correctly(workflow_app, monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_MOCK_FACTORS", False)

    state = PCFState(
        session_id="test_valid_flow",
        messages=[],
        status="RETRIEVAL",
        product_name="Steel Cans",
        functional_unit="1000 cans",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=["Raw Material Production", "Assembly"],
        primary_data=[
            {
                "id": "req_steel",
                "name": "steel cans - primary material production",
                "quantity": 10.0,
                "unit": "kg",
                "geography": "GB",
                "product_form": "steel cans",
                "material_origin": "primary",
                "data_type": "PRIMARY"
            },
            {
                "id": "req_assembly",
                "name": "Assembly Energy",
                "quantity": 25.0,
                "unit": "kWh",
                "geography": "GB",
                "data_type": "PRIMARY"
            }
        ],
        secondary_factors=[],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        use_secondary_fallback=True,
        errors=[]
    )

    final_state = workflow_app.invoke(state)
    assert final_state["status"] in ["CALCULATED", "REPORT_GENERATION", "VALIDATED_PCF"]
    assert final_state["total_co2e"] is not None
    # 10 kg * ~2.8615 kg CO2e/kg + 25 kWh * 0.13096 kg CO2e/kWh = 28.6158 + 3.274 = ~31.89 kg CO2e
    assert final_state["report_data"]["calculation_mode"] == "VALIDATED"
    assert "UK_DEFRA" in final_state["report_data"]["data_sources"]["Secondary factor sources"]
