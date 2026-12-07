import pytest
from unittest.mock import MagicMock
from app.services.lifecycle.models import ActivityDataRequirement
from app.services.ingestion.matching import FactorMatchingEngine
from app.services.ingestion.models import NormalizedEmissionFactor, ProvenanceMetadata
from app.api.factors import get_staged_engine
from app.services.workflow.proxy_resolver import (
    AIProxyFactorResolver,
    AIProxyFactorEstimate,
    ProxyResolutionResult,
)
from app.services.llm.gemini import GeminiServiceError
from app.services.workflow.state import PCFState
from app.services.workflow.nodes import retrieve_factors, calculate_pcf, generate_report
from app.services.calculation.engine import CalculationEngine, ActivityData


@pytest.fixture
def staged_engine():
    return get_staged_engine()


# =========================================================================
# ISSUE 1: REJECT SEMANTICALLY INVALID FACTOR MATCHES (Silicon Wafer)
# =========================================================================

def test_silicon_wafer_cannot_match_confectionery_wafers(staged_engine):
    """Safeguard 5f: Semiconductor silicon wafer must never match food/confectionery wafers."""
    req = ActivityDataRequirement(
        id="req_wafer",
        label="Silicon Wafer",
        unit="kg",
        geography="GB",
        lifecycle_boundary="Cradle-to-Gate"
    )
    result = staged_engine.match_requirement(req)
    
    # If any candidate matched or appears, it must NOT be chocolate or confectionery
    if result.status == "MATCHED" and result.selected_candidate:
        name = result.selected_candidate.factor.name.lower()
        desc = (result.selected_candidate.factor.description or "").lower()
        cat = result.selected_candidate.factor.category.lower()
        assert not any(w in name or w in desc or w in cat for w in ["chocolate", "biscuit", "confectionery", "sweet", "food"]), \
            f"Silicon Wafer matched confectionery: {result.selected_candidate.factor.name}"

    # Verify that all confectionery candidates have incompatibility flags
    for cand in result.candidates:
        name = cand.factor.name.lower()
        desc = (cand.factor.description or "").lower()
        if any(w in name or w in desc for w in ["biscuit", "confectionery", "chocolate"]):
            assert any("mismatch" in f.lower() or "domain" in f.lower() for f in cand.incompatibility_flags), \
                f"Confectionery candidate {cand.factor.name} missing incompatibility flag"


def test_semiconductor_manufacturing_cannot_match_food_manufacturing(staged_engine):
    """Safeguard: Semiconductor / microchip manufacturing cannot match food manufacturing."""
    req = ActivityDataRequirement(
        id="req_chip",
        label="Integrated Circuit Semiconductor Wafer Fabrication",
        unit="kg",
        geography="GLO",
        lifecycle_boundary="Cradle-to-Gate"
    )
    result = staged_engine.match_requirement(req)
    if result.status == "MATCHED" and result.selected_candidate:
        cat = result.selected_candidate.factor.category.lower()
        assert "food" not in cat and "agriculture" not in cat, \
            f"Semiconductor matched food category: {cat}"


def test_high_similarity_score_does_not_override_domain_incompatibility():
    """Even if a candidate has the identical keyword 'wafer', domain safeguard flags and penalizes it."""
    confectionery_factor = NormalizedEmissionFactor(
        record_id="ADEME_WAFER_CHOCOLATE",
        name="Wafer biscuit filled with chocolate",
        category="Food / Bakery and Confectionery",
        activity_type="material",
        physical_dimension="mass",
        factor_value=9.72,
        factor_unit="kg CO2e / kg",
        gas_basis="CO2e",
        original_value=9.72,
        original_unit="kg CO2e / kg",
        source_dataset="ADEME_BASE_CARBONE",
        publication_version="2026",
        vintage_year=2024,
        geography="FR",
        lifecycle_scope="Cradle-to-Grave",
        description="Chocolate confectionery with crispy wafer layers",
        provenance=ProvenanceMetadata(
            source_dataset="ADEME_BASE_CARBONE",
            source_filename="ademe.xlsx",
            row_number=123
        ),
        validation_status="VALIDATED"
    )
    engine = FactorMatchingEngine([confectionery_factor])
    
    req = ActivityDataRequirement(
        id="req_semi_wafer",
        label="Silicon Wafer",
        unit="kg",
        geography="FR"
    )
    result = engine.match_requirement(req)
    # The confectionery factor must be rejected or marked with incompatibility flags
    assert result.status == "NEEDS_FACTOR"
    assert result.selected_candidate is None
    assert len(result.candidates) > 0
    assert any("Domain mismatch" in f for f in result.candidates[0].incompatibility_flags)


# =========================================================================
# ISSUE 2: REJECT INVALID E-WASTE RECYCLING MATCHES
# =========================================================================

def test_ewaste_recycling_cannot_match_refrigerator_primary_production(staged_engine):
    """Safeguard 5g: E-waste recycling cannot match virgin refrigerator primary production."""
    req = ActivityDataRequirement(
        id="req_ewaste_rec",
        label="E-Waste Recycling",
        unit="kg",
        geography="GB",
        activity_type="waste",
        lifecycle_boundary="End of Life"
    )
    result = staged_engine.match_requirement(req)
    
    # Must NOT select primary material production
    if result.status == "MATCHED" and result.selected_candidate:
        f_name = result.selected_candidate.factor.name.lower()
        f_desc = (result.selected_candidate.factor.description or "").lower()
        assert "primary material production" not in f_name and "primary material production" not in f_desc, \
            f"E-waste recycling matched primary production factor: {result.selected_candidate.factor.name}"
        assert result.selected_candidate.factor.factor_value < 1.0, \
            f"E-waste recycling selected suspiciously high primary factor: {result.selected_candidate.factor.factor_value}"


def test_primary_production_vs_treatment_safeguard():
    """Unit test for Safeguard 5g: Virgin production factor penalized for recycling activity."""
    fridge_primary = NormalizedEmissionFactor(
        record_id="DEFRA_FRIDGE_PRIMARY",
        name="Electrical items - fridges and freezers - primary material production",
        category="Material use",
        activity_type="material",
        physical_dimension="mass",
        factor_value=4.363,
        factor_unit="kg CO2e / kg",
        gas_basis="CO2e",
        original_value=4.363,
        original_unit="kg CO2e / kg",
        source_dataset="UK_DEFRA",
        publication_version="2026",
        vintage_year=2024,
        geography="GB",
        lifecycle_scope="Cradle-to-Gate",
        description="Primary material extraction and manufacturing of cooling appliances",
        provenance=ProvenanceMetadata(source_dataset="UK_DEFRA", source_filename="defra.xlsx", row_number=50),
        validation_status="VALIDATED"
    )
    weee_recycling = NormalizedEmissionFactor(
        record_id="DEFRA_WEEE_OPENLOOP",
        name="Waste disposal - Electrical items - WEEE - mixed - Open-loop",
        category="Waste disposal",
        activity_type="waste",
        physical_dimension="mass",
        factor_value=0.00465,
        factor_unit="kg CO2e / kg",
        gas_basis="CO2e",
        original_value=0.00465,
        original_unit="kg CO2e / kg",
        source_dataset="UK_DEFRA",
        publication_version="2026",
        vintage_year=2024,
        geography="GB",
        lifecycle_scope="End-of-Life",
        description="Commercial e-waste collection, dismantling and open-loop recycling treatment",
        provenance=ProvenanceMetadata(source_dataset="UK_DEFRA", source_filename="defra.xlsx", row_number=99),
        validation_status="VALIDATED"
    )
    # Case 1: When only primary fridge production is available, it must be rejected for e-waste recycling
    engine_only_primary = FactorMatchingEngine([fridge_primary])
    req = ActivityDataRequirement(
        id="req_ewaste_rec",
        label="E-Waste Recycling",
        unit="kg",
        geography="GB",
        activity_type="waste"
    )
    result_primary = engine_only_primary.match_requirement(req)
    assert result_primary.status == "NEEDS_FACTOR"
    assert result_primary.selected_candidate is None

    # Case 2: When both primary and actual WEEE treatment are available, WEEE treatment is selected
    engine_both = FactorMatchingEngine([fridge_primary, weee_recycling])
    result_both = engine_both.match_requirement(req)
    assert result_both.status == "MATCHED"
    assert result_both.selected_candidate.factor.record_id == "DEFRA_WEEE_OPENLOOP"
    assert result_both.selected_candidate.factor.factor_value < 0.1


# =========================================================================
# ISSUE 3: VALIDATE LITHIUM AI PROXY RESOLUTION
# =========================================================================

def test_valid_lithium_ai_proxy_resolution():
    """Valid Lithium resolution produces structured provenance and PROVISIONAL eligibility."""
    mock_adapter = MagicMock()
    mock_adapter.generate_structured.return_value = AIProxyFactorEstimate(
        factor_value=12.5,
        factor_unit="kg CO2e / kg",
        gas_basis="CO2e",
        source_name="USGS / Ecoinvent 3.9 Benchmark Proxy",
        source_reference="Table 4.2 Battery Grade Lithium Carbonate",
        estimation_method="Equivalent material process average",
        rationale="Representative global average for battery-grade lithium carbonate extraction and refining.",
        uncertainty_confidence="MEDIUM",
        assumptions=["Global production weighted average", "Battery grade purity > 99.5%"],
        is_defensible=True
    )
    resolver = AIProxyFactorResolver(llm_adapter=mock_adapter)
    res = resolver.resolve_unresolved_activity(
        product_name="Laptop",
        activity_name="Lithium",
        stage_name="Raw Material Acquisition",
        unit="kg",
        quantity=0.08,
        target_geography="GB"
    )
    assert res.resolved is True
    assert res.factor_value == 12.5
    assert res.factor_unit == "kg CO2e / kg"
    assert res.factor_origin == "AI_ESTIMATED"
    assert res.calculation_eligibility == "PROVISIONAL"
    assert res.confidence == "MEDIUM"
    assert "Battery Grade Lithium Carbonate" in res.source_reference


def test_incompatible_lithium_factor_rejected():
    """Incompatible lithium factor (e.g. lawnmower consumer product) is rejected."""
    mock_adapter = MagicMock()
    mock_adapter.generate_structured.return_value = AIProxyFactorEstimate(
        factor_value=450.0,
        factor_unit="kg CO2e / unit",
        gas_basis="CO2e",
        source_name="Consumer Goods Database",
        source_reference="Lawnmower with lithium battery",
        estimation_method="Finished consumer product",
        rationale="Finished product used instead of raw lithium material.",
        uncertainty_confidence="LOW",
        assumptions=["Includes motor and chassis"],
        is_defensible=False
    )
    resolver = AIProxyFactorResolver(llm_adapter=mock_adapter)
    res = resolver.resolve_unresolved_activity(
        product_name="Laptop",
        activity_name="Lithium",
        stage_name="Raw Material Acquisition",
        unit="kg",
        quantity=0.08,
        target_geography="GB"
    )
    # Because is_defensible=False and unit mismatch, it must not resolve
    assert res.resolved is False
    assert res.resolution_status == "NEEDS_FACTOR"


def test_gemini_quota_exhaustion_cleanly_returns_needs_factor():
    """When Gemini hits 429 quota exhaustion, returns clean NEEDS_FACTOR without inventing fake values."""
    mock_adapter = MagicMock()
    mock_adapter.generate_structured.side_effect = GeminiServiceError("Gemini API quota exceeded (429: ResourceExhausted)")
    resolver = AIProxyFactorResolver(llm_adapter=mock_adapter)
    res = resolver.resolve_unresolved_activity(
        product_name="Laptop",
        activity_name="Lithium",
        stage_name="Raw Material Acquisition",
        unit="kg",
        quantity=0.08,
        target_geography="GB"
    )
    assert res.resolved is False
    assert res.factor_value is None
    assert res.resolution_status == "NEEDS_FACTOR"
    assert res.factor_origin == "UNRESOLVED"
    assert "Provide a primary supplier emission factor" in res.action_needed


def test_ai_response_with_incompatible_units_rejected():
    """AI response returning energy units (per kWh) for a mass requirement (kg) is rejected."""
    mock_adapter = MagicMock()
    mock_adapter.generate_structured.return_value = AIProxyFactorEstimate(
        factor_value=0.25,
        factor_unit="kg CO2e / kWh",  # Dimensional mismatch!
        gas_basis="CO2e",
        source_name="Energy Grid Factor",
        source_reference="Grid mix",
        estimation_method="Energy proxy",
        rationale="Energy factor used by mistake",
        uncertainty_confidence="LOW",
        assumptions=[],
        is_defensible=True
    )
    resolver = AIProxyFactorResolver(llm_adapter=mock_adapter)
    res = resolver.resolve_unresolved_activity(
        product_name="Laptop",
        activity_name="Lithium",
        stage_name="Raw Material Acquisition",
        unit="kg",
        quantity=0.08,
        target_geography="GB"
    )
    assert res.resolved is False
    assert res.resolution_status == "NEEDS_FACTOR"


# =========================================================================
# ISSUE 4 & 5: PROVENANCE AND CALCULATION ELIGIBILITY ENFORCEMENT
# =========================================================================

def test_calculation_blocked_when_one_factor_unresolved():
    """PCF calculation is blocked when a required activity has an unresolved factor."""
    state: PCFState = {
        "session_id": "test_block_1",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Laptop",
        "functional_unit": "1 laptop",
        "system_boundary": "Cradle-to-Grave",
        "lifecycle_stages": ["Raw Material Acquisition"],
        "lifecycle_plan": {"stages": [{"name": "Raw Material Acquisition", "order": 0, "required_activity_data": []}]},
        "primary_data": [
            {"id": "act_lithium", "requirement_id": "act_lithium", "name": "Lithium", "quantity": 0.08, "unit": "kg", "lifecycle_stage": "Raw Material Acquisition", "ef_id": None}
        ],
        "secondary_factors": [],
        "missing_data": [],
        "activity_summary": [
            {"id": "act_lithium", "name": "Lithium", "status": "NEEDS_FACTOR", "quantity": 0.08, "unit": "kg", "factor_id": None}
        ],
        "errors": []
    }
    res = calculate_pcf(state)
    assert res["status"] in ["DATA_COLLECTION", "NEEDS_FACTOR"]
    assert res.get("total_co2e") is None
    assert res.get("report_data") is None


def test_calculation_blocked_when_quantity_is_missing():
    """PCF calculation is blocked when an activity quantity is missing."""
    state: PCFState = {
        "session_id": "test_block_2",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Laptop",
        "functional_unit": "1 laptop",
        "system_boundary": "Cradle-to-Grave",
        "lifecycle_stages": ["Production"],
        "lifecycle_plan": {"stages": []},
        "primary_data": [
            {"id": "act_assembly", "name": "Assembly", "quantity": None, "unit": "kWh", "lifecycle_stage": "Production", "ef_id": "ef_grid"}
        ],
        "secondary_factors": [
            {"id": "ef_grid", "name": "Grid Electricity", "value": 0.2, "unit": "kg CO2e / kWh"}
        ],
        "missing_data": [],
        "activity_summary": [
            {"id": "act_assembly", "name": "Assembly", "status": "MATCHED", "quantity": None, "unit": "kWh"}
        ],
        "errors": []
    }
    res = calculate_pcf(state)
    assert res["status"] == "DATA_COLLECTION"
    assert res.get("total_co2e") is None


def test_provisional_pcf_when_proxy_factor_present():
    """When calculation includes an AI proxy or benchmark proxy, outcome is PROVISIONAL_PCF and not ISO compliant."""
    state: PCFState = {
        "session_id": "test_prov_1",
        "messages": [],
        "status": "CALCULATED",
        "product_name": "Laptop",
        "functional_unit": "1 laptop",
        "system_boundary": "Cradle-to-Grave",
        "lifecycle_stages": ["Raw Material Acquisition"],
        "lifecycle_plan": {"stages": []},
        "primary_data": [
            {"id": "act_al", "name": "Aluminum", "quantity": 1.2, "unit": "kg", "lifecycle_stage": "Raw Material Acquisition", "ef_id": "ef_al"},
            {"id": "act_li", "name": "Lithium", "quantity": 0.08, "unit": "kg", "lifecycle_stage": "Raw Material Acquisition", "ef_id": "ef_li_proxy"}
        ],
        "secondary_factors": [
            {"id": "ef_al", "name": "Primary Aluminum", "value": 8.0, "unit": "kg CO2e / kg", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"},
            {"id": "ef_li_proxy", "name": "Lithium Proxy", "value": 12.5, "unit": "kg CO2e / kg", "factor_origin": "AI_ESTIMATED", "source_dataset": "AI_PROXY"}
        ],
        "total_co2e": 10.6,
        "activity_summary": [],
        "stage_totals": {"Raw Material Acquisition": 10.6},
        "errors": []
    }
    res = generate_report(state)
    assert res["status"] == "PROVISIONAL_PCF"
    rep = res["report_data"]
    assert rep["calculation_mode"] == "PROVISIONAL"
    assert rep["is_iso_compliant"] is False
    assert "Provisional" in rep.get("compliance_statement", "")


def test_validated_pcf_when_all_primary_or_validated_secondary():
    """When all factors are validated primary or published national datasets, outcome is VALIDATED_PCF and ISO compliant."""
    state: PCFState = {
        "session_id": "test_val_1",
        "messages": [],
        "status": "CALCULATED",
        "product_name": "Laptop",
        "functional_unit": "1 laptop",
        "system_boundary": "Cradle-to-Grave",
        "lifecycle_stages": ["Raw Material Acquisition", "Production"],
        "lifecycle_plan": {"stages": []},
        "primary_data": [
            {"id": "act_al", "name": "Aluminum", "quantity": 1.0, "unit": "kg", "lifecycle_stage": "Raw Material Acquisition", "ef_id": "ef_al"},
            {"id": "act_elec", "name": "Electricity", "quantity": 5.0, "unit": "kWh", "lifecycle_stage": "Production", "ef_id": "ef_elec"}
        ],
        "secondary_factors": [
            {"id": "ef_al", "name": "Aluminum sheet", "value": 6.5, "unit": "kg CO2e / kg", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"},
            {"id": "ef_elec", "name": "UK Grid Electricity", "value": 0.207, "unit": "kg CO2e / kWh", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"}
        ],
        "total_co2e": 7.535,
        "activity_summary": [],
        "stage_totals": {"Raw Material Acquisition": 6.5, "Production": 1.035},
        "errors": []
    }
    res = generate_report(state)
    assert res["status"] == "VALIDATED_PCF"
    rep = res["report_data"]
    assert rep["calculation_mode"] == "VALIDATED"
    assert rep["is_iso_compliant"] is True


def test_demo_calculated_when_demo_mode_used():
    """When in demo mode, status is DEMO_CALCULATED and not ISO compliant."""
    state: PCFState = {
        "session_id": "test_demo_1",
        "messages": [],
        "status": "CALCULATED",
        "product_name": "Laptop",
        "functional_unit": "1 laptop",
        "system_boundary": "Cradle-to-Grave",
        "lifecycle_stages": ["Production"],
        "lifecycle_plan": {"stages": []},
        "is_demo_mode": True,
        "primary_data": [
            {"id": "act_demo", "name": "Demo Material", "quantity": 1.0, "unit": "kg", "lifecycle_stage": "Production", "primary_ef_value": 2.0}
        ],
        "secondary_factors": [],
        "total_co2e": 2.0,
        "activity_summary": [],
        "stage_totals": {"Production": 2.0},
        "errors": []
    }
    res = generate_report(state)
    assert res["status"] == "DEMO_CALCULATED"
    assert res["report_data"]["is_iso_compliant"] is False


# =========================================================================
# ISSUE 6: LIFECYCLE-STAGE AGGREGATION
# =========================================================================

def test_lifecycle_stage_aggregation_correctly_groups_all_stages():
    """All 5 distinct lifecycle stages aggregate separately in calculate_pcf and generate_report and sum to overall total."""
    state: PCFState = {
        "session_id": "test_stages_5",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Laptop",
        "functional_unit": "1 laptop",
        "system_boundary": "Cradle-to-Grave",
        "lifecycle_stages": [
            "Raw Material Acquisition",
            "Production",
            "Distribution",
            "Use Phase",
            "End of Life"
        ],
        "lifecycle_plan": {"stages": []},
        "primary_data": [
            {"id": "act_al", "name": "Aluminum", "quantity": 2.0, "unit": "kg", "lifecycle_stage": "Raw Material Acquisition", "ef_id": "ef_al"},
            {"id": "act_cu", "name": "Copper", "quantity": 0.5, "unit": "kg", "lifecycle_stage": "Raw Material Acquisition", "ef_id": "ef_cu"},
            {"id": "act_prod", "name": "Assembly", "quantity": 10.0, "unit": "kWh", "lifecycle_stage": "Production", "ef_id": "ef_grid"},
            {"id": "act_trans", "name": "Air Freight", "quantity": 100.0, "unit": "tkm", "lifecycle_stage": "Distribution", "ef_id": "ef_freight"},
            {"id": "act_use", "name": "Usage Electricity", "quantity": 50.0, "unit": "kWh", "lifecycle_stage": "Use Phase", "ef_id": "ef_grid"},
            {"id": "act_eol", "name": "WEEE Recycling", "quantity": 2.5, "unit": "kg", "lifecycle_stage": "End of Life", "ef_id": "ef_weee"},
        ],
        "secondary_factors": [
            {"id": "ef_al", "name": "Aluminum", "value": 8.0, "unit": "kg CO2e / kg", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"},
            {"id": "ef_cu", "name": "Copper", "value": 4.0, "unit": "kg CO2e / kg", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"},
            {"id": "ef_grid", "name": "Electricity", "value": 0.2, "unit": "kg CO2e / kWh", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"},
            {"id": "ef_freight", "name": "Freight", "value": 0.6, "unit": "kg CO2e / tkm", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"},
            {"id": "ef_weee", "name": "WEEE Recycling", "value": 0.005, "unit": "kg CO2e / kg", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"},
        ],
        "activity_summary": [
            {"id": "act_al", "name": "Aluminum", "status": "MATCHED", "quantity": 2.0, "unit": "kg", "factor_id": "ef_al"},
            {"id": "act_cu", "name": "Copper", "status": "MATCHED", "quantity": 0.5, "unit": "kg", "factor_id": "ef_cu"},
            {"id": "act_prod", "name": "Assembly", "status": "MATCHED", "quantity": 10.0, "unit": "kWh", "factor_id": "ef_grid"},
            {"id": "act_trans", "name": "Air Freight", "status": "MATCHED", "quantity": 100.0, "unit": "tkm", "factor_id": "ef_freight"},
            {"id": "act_use", "name": "Usage Electricity", "status": "MATCHED", "quantity": 50.0, "unit": "kWh", "factor_id": "ef_grid"},
            {"id": "act_eol", "name": "WEEE Recycling", "status": "MATCHED", "quantity": 2.5, "unit": "kg", "factor_id": "ef_weee"},
        ],
        "missing_data": [],
        "errors": []
    }
    
    # 1. Calculation
    calc_state = calculate_pcf(state)
    assert calc_state["status"] in ["CALCULATED", "REPORTING"]
    expected_total = (2.0*8.0 + 0.5*4.0) + (10.0*0.2) + (100.0*0.6) + (50.0*0.2) + (2.5*0.005)
    assert abs(calc_state["total_co2e"] - expected_total) < 1e-4

    # 2. Stage totals verification
    stage_totals = calc_state["stage_totals"]
    assert len(stage_totals) == 5
    assert "Raw Material Acquisition" in stage_totals
    assert "Production" in stage_totals
    assert "Distribution" in stage_totals
    assert "Use Phase" in stage_totals
    assert "End of Life" in stage_totals
    assert "General" not in stage_totals
    assert abs(stage_totals["Raw Material Acquisition"]["emissions"] - 18.0) < 1e-4
    assert abs(sum(s["emissions"] for s in stage_totals.values()) - calc_state["total_co2e"]) < 1e-4

    # 3. Report generation and breakdown
    rep_state = generate_report(calc_state)
    assert rep_state["status"] == "VALIDATED_PCF"
    rep_breakdown = rep_state["report_data"]["stage_breakdown"]
    assert len(rep_breakdown) == 5
    sum_breakdown_emissions = sum(s["emissions"] for s in rep_breakdown)
    assert abs(sum_breakdown_emissions - calc_state["total_co2e"]) < 1e-4


# =========================================================================
# ISSUE 7: UNIT DIMENSIONAL COMPATIBILITY
# =========================================================================

def test_unit_dimensional_compatibility_mass_vs_energy():
    """Requirement for mass (kg) cannot match an energy factor (kWh), and CalculationEngine raises error."""
    energy_factor = NormalizedEmissionFactor(
        record_id="DEFRA_ELEC",
        name="UK Electricity Grid",
        category="Energy",
        activity_type="electricity",
        physical_dimension="energy",
        factor_value=0.207,
        factor_unit="kg CO2e / kWh",
        gas_basis="CO2e",
        original_value=0.207,
        original_unit="kg CO2e / kWh",
        source_dataset="UK_DEFRA",
        publication_version="2026",
        vintage_year=2024,
        geography="GB",
        lifecycle_scope="Cradle-to-Gate",
        description="Electricity generation emissions",
        provenance=ProvenanceMetadata(source_dataset="UK_DEFRA", source_filename="defra.xlsx", row_number=1),
        validation_status="VALIDATED"
    )
    engine = FactorMatchingEngine([energy_factor])
    req = ActivityDataRequirement(id="req_plastic", label="Plastic Material", unit="kg", geography="GB")
    res = engine.match_requirement(req)
    assert res.status == "NEEDS_FACTOR"
    assert res.selected_candidate is None

    # Verify CalculationEngine also rejects calculating mass with kWh factor
    from app.services.calculation.engine import EmissionFactorData, CalculationError
    calc_eng = CalculationEngine()
    incompatible_act = ActivityData(
        id="act_bad_unit",
        name="Plastic Material",
        quantity=5.0,
        unit="kg",
        factor=EmissionFactorData(id="ef_bad", name="Grid Mix", value=0.2, unit="kg CO2e / kWh")
    )
    with pytest.raises(CalculationError) as exc_info:
        calc_eng.calculate_activity(incompatible_act)
    assert "Failed to convert units" in str(exc_info.value)


# =========================================================================
# COMPREHENSIVE E2E REGRESSION TEST: LAPTOP SCENARIO
# =========================================================================

def test_e2e_laptop_scenario_all_requirements(staged_engine):
    """
    End-to-End Laptop scenario test verifying:
    1. Silicon Wafer does not accept the chocolate-wafer factor.
    2. E-Waste Recycling does not accept the primary refrigerator production factor.
    3. Lithium resolution reports an honest result (NEEDS_FACTOR on unconfigured/error, PROVISIONAL on mock).
    4. The total cannot be labelled validated while required factors remain unresolved.
    5. Lifecycle stages are represented correctly across all stages (never collapsed into General).
    6. Provenance and calculation status remain consistent after recalculation.
    7. The system does not show an unjustified ISO compliance claim when proxies are present.
    """
    # Step 1: Verify matching safeguards for Silicon Wafer and E-Waste Recycling
    req_wafer = ActivityDataRequirement(id="req_wafer", label="Silicon Wafer", unit="kg", geography="GB")
    res_wafer = staged_engine.match_requirement(req_wafer)
    if res_wafer.status == "MATCHED":
        f_name = res_wafer.selected_candidate.factor.name.lower()
        assert not any(w in f_name for w in ["chocolate", "biscuit", "confectionery", "food"]), \
            f"Silicon wafer matched confectionery factor: {f_name}"

    req_ewaste = ActivityDataRequirement(id="req_ewaste", label="E-Waste Recycling", unit="kg", geography="GB", activity_type="waste")
    res_ewaste = staged_engine.match_requirement(req_ewaste)
    if res_ewaste.status == "MATCHED":
        f_name = res_ewaste.selected_candidate.factor.name.lower()
        assert "primary material production" not in f_name, \
            f"E-waste recycling matched primary production factor: {f_name}"

    # Step 2: Unresolved Lithium factor blocks PCF calculation
    state_blocked: PCFState = {
        "session_id": "test_e2e_laptop_1",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Laptop",
        "functional_unit": "1 laptop",
        "system_boundary": "Cradle-to-Grave",
        "lifecycle_stages": [
            "Raw Material Acquisition",
            "Production",
            "Distribution",
            "Use Phase",
            "End of Life"
        ],
        "lifecycle_plan": {"stages": []},
        "primary_data": [
            {"id": "act_wafer", "name": "Silicon Wafer", "quantity": 2.0, "unit": "kg", "lifecycle_stage": "Raw Material Acquisition", "ef_id": "ef_semi"},
            {"id": "act_lithium", "name": "Lithium", "quantity": 5.0, "unit": "kg", "lifecycle_stage": "Raw Material Acquisition", "ef_id": None}, # Unresolved!
            {"id": "act_aluminum", "name": "Aluminum Chassis", "quantity": 1.5, "unit": "kg", "lifecycle_stage": "Raw Material Acquisition", "ef_id": "ef_al"},
            {"id": "act_assembly", "name": "Laptop Assembly", "quantity": 15.0, "unit": "kWh", "lifecycle_stage": "Production", "ef_id": "ef_grid"},
            {"id": "act_freight", "name": "Air Freight Transport", "quantity": 50.0, "unit": "tkm", "lifecycle_stage": "Distribution", "ef_id": "ef_freight"},
            {"id": "act_use", "name": "Laptop Use Phase", "quantity": 120.0, "unit": "kWh", "lifecycle_stage": "Use Phase", "ef_id": "ef_grid"},
            {"id": "act_ewaste", "name": "E-Waste Recycling", "quantity": 3.0, "unit": "kg", "lifecycle_stage": "End of Life", "ef_id": "ef_weee"}
        ],
        "secondary_factors": [
            {"id": "ef_semi", "name": "Semiconductor Silicon Benchmark", "value": 35.0, "unit": "kg CO2e / kg", "factor_origin": "BENCHMARK_PROXY", "source_dataset": "EPA"},
            {"id": "ef_al", "name": "Primary Aluminum", "value": 8.0, "unit": "kg CO2e / kg", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"},
            {"id": "ef_grid", "name": "UK Grid Electricity", "value": 0.207, "unit": "kg CO2e / kWh", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"},
            {"id": "ef_freight", "name": "Air Freight Freight", "value": 0.602, "unit": "kg CO2e / tkm", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"},
            {"id": "ef_weee", "name": "WEEE Open-loop Treatment", "value": 0.00465, "unit": "kg CO2e / kg", "factor_origin": "STAGED_DATASET", "source_dataset": "UK_DEFRA"}
        ],
        "activity_summary": [
            {"id": "act_wafer", "name": "Silicon Wafer", "status": "MATCHED", "quantity": 2.0, "unit": "kg", "factor_id": "ef_semi"},
            {"id": "act_lithium", "name": "Lithium", "status": "NEEDS_FACTOR", "quantity": 5.0, "unit": "kg", "factor_id": None}, # Unresolved
            {"id": "act_aluminum", "name": "Aluminum Chassis", "status": "MATCHED", "quantity": 1.5, "unit": "kg", "factor_id": "ef_al"},
            {"id": "act_assembly", "name": "Laptop Assembly", "status": "MATCHED", "quantity": 15.0, "unit": "kWh", "factor_id": "ef_grid"},
            {"id": "act_freight", "name": "Air Freight Transport", "status": "MATCHED", "quantity": 50.0, "unit": "tkm", "factor_id": "ef_freight"},
            {"id": "act_use", "name": "Laptop Use Phase", "status": "MATCHED", "quantity": 120.0, "unit": "kWh", "factor_id": "ef_grid"},
            {"id": "act_ewaste", "name": "E-Waste Recycling", "status": "MATCHED", "quantity": 3.0, "unit": "kg", "factor_id": "ef_weee"}
        ],
        "missing_data": [],
        "errors": []
    }

    # Calculation must be BLOCKED
    blocked_result = calculate_pcf(state_blocked)
    assert blocked_result["status"] in ["DATA_COLLECTION", "NEEDS_FACTOR"]
    assert blocked_result.get("total_co2e") is None, "Total CO2e must be None when Lithium factor is unresolved"
    assert blocked_result.get("report_data") is None

    # Step 3: Provide a defended Lithium proxy factor (PROVISIONAL) and calculate
    state_resolved = dict(state_blocked)
    state_resolved["primary_data"] = [
        dict(act) if act["id"] != "act_lithium" else {**act, "ef_id": "ef_li_proxy"}
        for act in state_blocked["primary_data"]
    ]
    state_resolved["secondary_factors"] = list(state_blocked["secondary_factors"]) + [
        {
            "id": "ef_li_proxy",
            "name": "Battery Grade Lithium Carbonate Proxy",
            "value": 12.5,
            "unit": "kg CO2e / kg",
            "factor_origin": "AI_ESTIMATED",
            "source_dataset": "USGS_ECOINVENT",
            "calculation_eligibility": "PROVISIONAL"
        }
    ]
    state_resolved["activity_summary"] = [
        dict(s) if s["id"] != "act_lithium" else {**s, "status": "MATCHED", "factor_id": "ef_li_proxy"}
        for s in state_blocked["activity_summary"]
    ]

    calc_resolved = calculate_pcf(state_resolved)
    assert calc_resolved["status"] in ["CALCULATED", "REPORTING"]
    assert calc_resolved["total_co2e"] is not None

    # Expected emission sums:
    # Wafer: 2.0 * 35.0 = 70.0
    # Lithium: 5.0 * 12.5 = 62.5
    # Aluminum: 1.5 * 8.0 = 12.0
    # Assembly: 15.0 * 0.207 = 3.105
    # Freight: 50.0 * 0.602 = 30.1
    # Use: 120.0 * 0.207 = 24.84
    # E-Waste: 3.0 * 0.00465 = 0.01395
    # Total = 70 + 62.5 + 12 + 3.105 + 30.1 + 24.84 + 0.01395 = 202.55895 kg CO2e
    expected_total = 70.0 + 62.5 + 12.0 + 3.105 + 30.1 + 24.84 + 0.01395
    assert abs(calc_resolved["total_co2e"] - expected_total) < 0.01

    # Step 4: Verify Report Status and ISO 14067 Enforcement
    state_resolved.update(calc_resolved)
    report_resolved = generate_report(state_resolved)
    assert report_resolved["status"] == "PROVISIONAL_PCF", "Outcome must be PROVISIONAL_PCF due to AI proxy and benchmark proxy"
    rep_data = report_resolved["report_data"]
    assert rep_data["calculation_mode"] == "PROVISIONAL"
    assert rep_data["is_iso_compliant"] is False, "Must NOT claim ISO 14067 compliant with proxy factors"

    # Step 5: Verify Lifecycle Stages Representation (NO General collapse)
    stage_breakdown = rep_data["stage_breakdown"]
    assert len(stage_breakdown) == 5
    stage_names = [s["stageName"] for s in stage_breakdown]
    assert "Raw Material Acquisition" in stage_names
    assert "Production" in stage_names
    assert "Distribution" in stage_names
    assert "Use Phase" in stage_names
    assert "End of Life" in stage_names
    assert "General" not in stage_names

    # Check stage sum equals overall total
    sum_stages = sum(s["emissions"] for s in stage_breakdown)
    assert abs(sum_stages - calc_resolved["total_co2e"]) < 1e-4

    # Step 6: Recalculation after modifying an activity quantity
    state_recalc = dict(state_resolved)
    state_recalc["primary_data"] = [
        dict(act) if act["id"] != "act_aluminum" else {**act, "quantity": 2.5}  # Increase Aluminum from 1.5 to 2.5 kg (+8.0 kg CO2e)
        for act in state_resolved["primary_data"]
    ]
    recalc_result = calculate_pcf(state_recalc)
    assert abs(recalc_result["total_co2e"] - (expected_total + 8.0)) < 0.01
    state_recalc.update(recalc_result)
    rep_recalc = generate_report(state_recalc)
    assert rep_recalc["status"] == "PROVISIONAL_PCF"
    assert rep_recalc["report_data"]["is_iso_compliant"] is False

