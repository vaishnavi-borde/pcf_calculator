import pytest
from app.services.workflow.graph import create_pcf_workflow
from app.services.workflow.state import PCFState
from app.services.workflow.nodes import retrieve_factors, calculate_pcf, generate_report
from app.services.lifecycle.planner import LifecyclePlanner


def test_1_manually_supplied_quantity_preserved():
    """1. Manually supplied quantity is preserved and not overwritten."""
    state: PCFState = {
        "session_id": "test_qty_preservation",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Metals & Plastics Production"],
        "lifecycle_plan": {
            "product_name": "Ceiling Fan",
            "stages": [
                {
                    "id": "mat_stage",
                    "name": "Metals & Plastics Production",
                    "applicable": True,
                    "order": 0,
                    "required_activity_data": [
                        {"id": "req_steel", "label": "Steel Weight", "unit": "kg", "data_type": "PRIMARY", "activity_type": "material", "lifecycle_boundary": "cradle-to-gate"}
                    ]
                }
            ]
        },
        "primary_data": [
            {
                "id": "act_steel",
                "requirement_id": "req_steel",
                "name": "Steel Weight",
                "quantity": 2.75,
                "unit": "kg",
                "data_type": "PRIMARY"
            }
        ],
        "secondary_factors": [],
        "use_secondary_fallback": False,
        "data_source_mode": "manual",
        "missing_data": [],
        "errors": []
    }

    result = retrieve_factors(state)
    summary = result.get("activity_summary", [])
    assert len(summary) == 1
    # Quantity must be exactly 2.75, not 1, 0, or None
    assert summary[0]["quantity"] == 2.75
    assert summary[0]["primary_quantity_accepted"] is True
    # In manual mode without supplier factor, factor is required
    assert summary[0]["factor_required"] is True
    assert summary[0]["status"] == "NEEDS_FACTOR"


def test_2_valid_primary_emissions_data_used_without_secondary_lookup():
    """2. Valid primary emissions data is used without unnecessary secondary-factor lookup."""
    state: PCFState = {
        "session_id": "test_primary_direct",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Production"],
        "primary_data": [
            {
                "id": "act_1",
                "name": "Steel Stamping",
                "quantity": 5.0,
                "unit": "kg",
                "direct_emissions": 12.5,
                "provenance": "Continuous CEMS meter ISO 14064"
            },
            {
                "id": "act_2",
                "name": "Copper Winding",
                "quantity": 2.0,
                "unit": "kg",
                "primary_ef_value": 3.10,
                "primary_ef_unit": "kg CO2e / kg",
                "provenance": "Supplier EPD ISO 14025"
            }
        ],
        "secondary_factors": [],
        "use_secondary_fallback": True,
        "data_source_mode": "combination",
        "missing_data": [],
        "errors": []
    }

    result = retrieve_factors(state)
    factors = result.get("secondary_factors", [])
    summary = result.get("activity_summary", [])

    assert len(factors) == 2
    f1 = next(f for f in factors if f["id"] == "direct_act_1")
    assert f1["source_type"] == "PRIMARY_MEASURED"
    assert f1["value"] == pytest.approx(12.5 / 5.0)

    f2 = next(f for f in factors if f["id"] in ["primary_act_2", "primary_ef_act_2"])
    assert f2["source_type"] == "PRIMARY_SUPPLIER"
    assert f2["value"] == pytest.approx(3.10)

    assert all(s["primary_quantity_accepted"] for s in summary)
    assert all(not s["factor_required"] for s in summary)
    assert all(s["status"] == "RESOLVED" for s in summary)


def test_3_quantity_only_requires_valid_factor():
    """3. Quantity-only primary data still requires a valid factor when emissions cannot otherwise be calculated."""
    state: PCFState = {
        "session_id": "test_qty_needs_factor",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Metals Production"],
        "primary_data": [
            {
                "id": "copper_act",
                "name": "Copper Weight",
                "quantity": 1.2,
                "unit": "kg"
            }
        ],
        "secondary_factors": [],
        "use_secondary_fallback": False,
        "data_source_mode": "manual",
        "missing_data": [],
        "errors": []
    }

    result = retrieve_factors(state)
    assert result["status"] == "NEEDS_FACTOR"
    summary = result.get("activity_summary", [])
    assert len(summary) == 1
    assert summary[0]["primary_quantity_accepted"] is True
    assert summary[0]["factor_required"] is True
    assert summary[0]["status"] == "NEEDS_FACTOR"
    assert "emission factor is required" in summary[0]["reason"].lower()


def test_4_secondary_factors_retrieved_only_for_requirements_that_need_them():
    """4. Secondary factors are retrieved only for requirements that need them."""
    state: PCFState = {
        "session_id": "test_selective_secondary",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Raw Materials"],
        "primary_data": [
            {
                "id": "act_copper",
                "name": "Copper Weight",
                "quantity": 0.8,
                "unit": "kg",
                "primary_ef_value": 3.45,
                "provenance": "Supplier Certified EPD"
            },
            {
                "id": "act_steel",
                "name": "Steel Weight",
                "quantity": 2.5,
                "unit": "kg",
                "material_origin": "primary"
            }
        ],
        "secondary_factors": [],
        "use_secondary_fallback": True,
        "data_source_mode": "combination",
        "missing_data": [],
        "errors": []
    }

    result = retrieve_factors(state)
    summary = result.get("activity_summary", [])
    assert len(summary) == 2

    # Copper used primary supplier EF
    copper_sum = next(s for s in summary if "copper" in s["activity_name"].lower())
    assert copper_sum["factor_source"] == "PRIMARY_SUPPLIER"
    assert copper_sum["status"] == "RESOLVED"

    # Steel retrieved secondary staged factor because material_origin was specified as primary
    steel_sum = next(s for s in summary if "steel" in s["activity_name"].lower())
    assert steel_sum["status"] == "MATCHED"
    assert steel_sum["factor_source"] == "UK_DEFRA"


def test_5_mixed_primary_and_secondary_provenance():
    """5. Mixed primary and secondary data works with clear provenance."""
    state: PCFState = {
        "session_id": "test_provenance",
        "messages": [],
        "status": "CALCULATING",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Metals", "Plastics"],
        "primary_data": [
            {
                "id": "act_1",
                "name": "Steel Components",
                "quantity": 3.0,
                "unit": "kg",
                "ef_id": "primary_ef_1",
                "data_type": "PRIMARY"
            },
            {
                "id": "act_2",
                "name": "Plastic Housing",
                "quantity": 1.0,
                "unit": "kg",
                "ef_id": "sec_ef_2",
                "data_type": "SECONDARY"
            }
        ],
        "secondary_factors": [
            {
                "id": "primary_ef_1",
                "name": "Supplier Primary Steel EF",
                "value": 2.5,
                "unit": "kg CO2e / kg",
                "source_type": "PRIMARY_SUPPLIER"
            },
            {
                "id": "sec_ef_2",
                "name": "UK DEFRA Plastics HDPE",
                "value": 1.768,
                "unit": "kg CO2e / kg",
                "source_type": "UK_DEFRA"
            }
        ],
        "use_secondary_fallback": True,
        "data_source_mode": "combination",
        "missing_data": [],
        "errors": []
    }

    calc_res = calculate_pcf(state)
    assert calc_res["status"] == "REPORTING"
    state["total_co2e"] = calc_res["total_co2e"]

    rep_res = generate_report(state)
    report = rep_res["report_data"]
    breakdown = report["data_sources"]

    # 50% primary activity data (1 PRIMARY, 1 SECONDARY activity)
    assert breakdown["Primary activity data"] == "50%"
    assert breakdown["Primary emission factors"] == "50%"
    assert breakdown["Secondary benchmark data"] == "50%"
    assert "UK_DEFRA" in breakdown["Secondary factor sources"]
    assert report["calculation_mode"] == "VALIDATED"


def test_6_missing_factors_block_calculation_not_zero():
    """6. Missing factors block calculation rather than silently becoming zero."""
    app = create_pcf_workflow()
    state = PCFState(
        session_id="test_missing_factor_blocks",
        messages=[],
        status="RETRIEVAL",
        product_name="Ceiling Fan",
        system_boundary="Cradle-to-Grave",
        functional_unit="1 unit",
        lifecycle_stages=["Raw Materials"],
        primary_data=[
            {
                "id": "copper_act",
                "name": "Copper Weight",
                "quantity": 1.5,
                "unit": "kg"
            }
        ],
        secondary_factors=[],
        use_secondary_fallback=False,
        data_source_mode="manual",
        missing_data=[],
        total_co2e=None,
        report_data=None,
        errors=[]
    )

    final_state = app.invoke(state)
    # Calculation MUST be blocked with NEEDS_FACTOR status, total_co2e must NOT be computed or zero
    assert final_state["status"] == "NEEDS_FACTOR"
    assert final_state.get("total_co2e") is None


def test_7_ambiguous_factors_require_review():
    """7. Ambiguous factors require review."""
    state: PCFState = {
        "session_id": "test_ambiguous_review",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Metals"],
        "primary_data": [
            {
                "id": "act_steel",
                "name": "Steel Weight",
                "quantity": 3.0,
                "unit": "kg"
                # origin not specified -> both virgin and recycled exist in UK DEFRA
            }
        ],
        "secondary_factors": [],
        "use_secondary_fallback": True,
        "data_source_mode": "combination",
        "missing_data": [],
        "errors": []
    }

    result = retrieve_factors(state)
    assert result["status"] == "REVIEW_REQUIRED"
    summary = result.get("activity_summary", [])
    assert len(summary) == 1
    assert summary[0]["status"] == "REVIEW_REQUIRED"
    assert "material origin" in summary[0]["reason"].lower()
    assert len(summary[0]["candidates"]) >= 2


def test_8_manual_mode_not_switched_to_secondary():
    """8. A user selecting manual data entry is not automatically switched to secondary-data mode."""
    state: PCFState = {
        "session_id": "test_manual_mode_strict",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Metals"],
        "primary_data": [
            {
                "id": "act_steel",
                "name": "Steel Weight",
                "quantity": 3.0,
                "unit": "kg"
            }
        ],
        "secondary_factors": [],
        "use_secondary_fallback": False,
        "data_source_mode": "manual",
        "missing_data": [],
        "errors": []
    }

    result = retrieve_factors(state)
    assert result["status"] == "NEEDS_FACTOR"
    # No secondary factors should be attached
    assert len(result.get("secondary_factors", [])) == 0


def test_9_no_synthetic_factor_in_validated_calculation():
    """9. No synthetic factor or demo result enters a validated calculation."""
    state: PCFState = {
        "session_id": "test_synthetic_factor_gate",
        "messages": [],
        "status": "CALCULATING",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Manufacturing"],
        "primary_data": [
            {
                "id": "act_1",
                "name": "Manufacturing Energy",
                "quantity": 10.0,
                "unit": "kWh",
                "ef_id": "ef_mock_1",
                "data_type": "PRIMARY"
            }
        ],
        "secondary_factors": [
            {
                "id": "ef_mock_1",
                "name": "Mock Test Factor",
                "value": 0.5,
                "unit": "kg CO2e / kWh",
                "source_type": "TEST_MOCK"
            }
        ],
        "use_secondary_fallback": True,
        "data_source_mode": "combination",
        "missing_data": [],
        "errors": []
    }

    from app.core.config import settings
    from unittest.mock import patch

    # 1. Under strict production mode (ALLOW_MOCK_FACTORS=False), mock factors are strictly rejected
    with patch.object(settings, "ALLOW_MOCK_FACTORS", False):
        calc_res_blocked = calculate_pcf(state)
        assert calc_res_blocked["status"] == "ERROR"
        assert any("Mock emission factors are strictly forbidden" in e for e in calc_res_blocked.get("errors", []))

    # 2. When mock factors are explicitly permitted in test mode, the calculation is labelled DEMO
    with patch.object(settings, "ALLOW_MOCK_FACTORS", True):
        calc_res = calculate_pcf(state)
        state["total_co2e"] = calc_res["total_co2e"]
        rep_res = generate_report(state)

        # Any calculation with TEST_MOCK factors MUST be labelled DEMO_CALCULATED, never CALCULATED/VALIDATED
        assert rep_res["status"] == "DEMO_CALCULATED"
        assert rep_res["report_data"]["calculation_mode"] == "DEMO"


def test_10_known_and_new_products_follow_workflow():
    """10. A known product and a genuinely new product both follow the correct workflow."""
    planner = LifecyclePlanner()

    # Known product: Ceiling Fan
    clf_fan = planner._fallback_classification("Ceiling Fan")
    plan_fan = planner._fallback_plan(clf_fan, "1 unit", "Cradle-to-Grave")
    assert plan_fan.product_name == "Ceiling Fan"
    assert len(plan_fan.stages) >= 3
    req_labels_fan = [r.label for s in plan_fan.stages for r in s.required_activity_data]
    assert any("Steel" in l for l in req_labels_fan)
    assert any("Plastic" in l for l in req_labels_fan)

    # Genuinely new industrial product: Industrial Water Pump
    from app.services.lifecycle.models import ProductClassification
    clf_pump = ProductClassification(
        product_name="Industrial Water Pump",
        category="Machinery",
        subcategory="Pumps",
        product_type="industrial_equipment",
        material_profile=["cast iron", "steel", "copper"],
        manufacturing_profile=["casting", "machining", "motor winding", "assembly"],
        use_profile=["electricity consumption"],
        end_of_life_profile=["recycling"],
        resolution="IDENTIFIED"
    )
    plan_pump = planner._fallback_plan(clf_pump, "1 unit", "Cradle-to-Gate")
    assert plan_pump.product_name == "Industrial Water Pump"
    assert len(plan_pump.stages) >= 2
    # Ensure stages contain physical dimensioned activity data requirements
    for s in plan_pump.stages:
        for r in s.required_activity_data:
            assert r.unit is not None
            assert r.data_type is not None


def test_11_primary_data_with_none_ef_id_does_not_crash():
    """11. Primary data payload with ef_id=None (as sent by frontend) does not throw AttributeError."""
    state: PCFState = {
        "session_id": "test_none_ef_id",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Metals & Plastics Production"],
        "lifecycle_plan": {
            "product_name": "Ceiling Fan",
            "stages": [
                {
                    "id": "mat_stage",
                    "name": "Metals & Plastics Production",
                    "applicable": True,
                    "order": 0,
                    "required_activity_data": [
                        {"id": "req_steel", "label": "Steel Weight", "unit": "kg", "data_type": "PRIMARY", "activity_type": "material", "lifecycle_boundary": "cradle-to-gate"}
                    ]
                }
            ]
        },
        "primary_data": [
            {
                "id": "act_steel",
                "requirement_id": "req_steel",
                "name": "Steel Weight",
                "quantity": 3.0,
                "unit": "kg",
                "ef_id": None,
                "primary_ef_value": None,
                "direct_emissions": None,
                "data_type": "PRIMARY"
            }
        ],
        "secondary_factors": [],
        "use_secondary_fallback": True,
        "data_source_mode": "secondary",
        "missing_data": [],
        "errors": []
    }

    # Should execute cleanly without raising AttributeError: 'NoneType' object has no attribute 'startswith'
    result = retrieve_factors(state)
    assert result is not None
    summary = result.get("activity_summary", [])
    assert len(summary) == 1
    assert summary[0]["quantity"] == 3.0


def test_12_mode_switch_manual_to_combination_reruns_matching():
    """12. Switching from Manual Primary Only to Combination mode reruns factor retrieval cleanly."""
    state: PCFState = {
        "session_id": "test_mode_switch_man_to_comb",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Metals Production"],
        "primary_data": [
            {
                "id": "act_steel",
                "name": "Steel Weight",
                "quantity": 1.5,
                "unit": "kg",
                "material_origin": "primary"
            }
        ],
        "secondary_factors": [],
        "use_secondary_fallback": False,
        "data_source_mode": "manual",
        "missing_data": [],
        "errors": []
    }

    # In manual mode: needs factor, no secondary factors
    res_manual = retrieve_factors(state)
    assert res_manual["status"] == "NEEDS_FACTOR"
    assert len(res_manual.get("secondary_factors", [])) == 0
    assert res_manual["activity_summary"][0]["factor_source"] == "Secondary Lookup Disabled (Manual Mode)"

    # User switches to Combination mode
    state["data_source_mode"] = "combination"
    state["use_secondary_fallback"] = True
    state["secondary_factors"] = res_manual.get("secondary_factors", [])

    res_comb = retrieve_factors(state)
    # Staged dataset should match Steel
    assert res_comb["status"] in ["MATCHED", "CALCULATION", "REPORTING"]
    assert len(res_comb.get("secondary_factors", [])) == 1
    assert res_comb["activity_summary"][0]["status"] == "MATCHED"
    assert res_comb["activity_summary"][0]["factor_source"] == "UK_DEFRA"
    assert res_comb["activity_summary"][0]["quantity"] == 1.5  # Preserved quantity!


def test_13_mode_switch_combination_to_manual_resets_factors():
    """13. Switching from Combination back to Manual mode clears secondary factors and prompts for supplier data."""
    state: PCFState = {
        "session_id": "test_mode_switch_comb_to_man",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Metals Production"],
        "primary_data": [
            {
                "id": "act_steel",
                "name": "Steel Weight",
                "quantity": 1.5,
                "unit": "kg",
                "material_origin": "primary"
            }
        ],
        "secondary_factors": [
            {
                "id": "sec_old_ef",
                "name": "Old Secondary Factor",
                "value": 3.81,
                "unit": "kg CO2e / kg",
                "source_type": "UK_DEFRA"
            }
        ],
        "use_secondary_fallback": False,
        "data_source_mode": "manual",
        "missing_data": [],
        "errors": []
    }

    res = retrieve_factors(state)
    assert res["status"] == "NEEDS_FACTOR"
    # Secondary factors MUST be cleared; stale factors from prior mode must not survive
    assert len(res.get("secondary_factors", [])) == 0
    assert res["activity_summary"][0]["status"] == "NEEDS_FACTOR"
    assert res["activity_summary"][0]["factor_source"] == "Secondary Lookup Disabled (Manual Mode)"


def test_14_direct_emissions_not_double_counted():
    """14. Direct emissions are not double-counted or multiplied by another factor."""
    state: PCFState = {
        "session_id": "test_direct_emissions_no_double_count",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Ceiling Fan",
        "system_boundary": "Cradle-to-Grave",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Manufacturing"],
        "primary_data": [
            {
                "id": "act_furnace",
                "name": "Gas Furnace Heating",
                "quantity": 100.0,
                "unit": "kWh",
                "direct_emissions": 20.5,  # Exactly 20.5 kg CO2e measured directly
                "provenance": "Calibrated stack gas analyzer ISO 14064-1"
            }
        ],
        "secondary_factors": [],
        "use_secondary_fallback": True,
        "data_source_mode": "combination",
        "missing_data": [],
        "errors": []
    }

    res_ret = retrieve_factors(state)
    assert res_ret["status"] in ["MATCHED", "CALCULATION", "REPORTING"]
    state["secondary_factors"] = res_ret["secondary_factors"]
    state["status"] = "CALCULATING"

    res_calc = calculate_pcf(state)
    assert res_calc["status"] == "REPORTING"
    # Total emissions must equal exactly the 20.5 kg CO2e direct measured amount, not multiplied by 100
    assert res_calc["total_co2e"] == pytest.approx(20.5)


def test_15_candidate_factor_selection_and_recalculation():
    """15. User selects a candidate factor from review, which is accepted and used in recalculation."""
    from app.api.factors import get_staged_engine
    from app.services.lifecycle.models import ActivityDataRequirement
    engine = get_staged_engine()
    req = ActivityDataRequirement(id="req_glue", label="Glue", unit="kg", geography="GB")
    match_res = engine.match_requirement(req)
    assert len(match_res.candidates) > 0
    selected_cand = match_res.candidates[0]

    state: PCFState = {
        "session_id": "test_candidate_selection",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Wooden Chair",
        "system_boundary": "Cradle-to-Gate",
        "functional_unit": "1 unit",
        "lifecycle_stages": ["Assembly"],
        "primary_data": [
            {
                "id": "act_glue",
                "name": "Glue",
                "quantity": 0.5,
                "unit": "kg",
                "ef_id": selected_cand.factor.record_id  # Selected by user from candidate table
            }
        ],
        "secondary_factors": [],
        "use_secondary_fallback": True,
        "data_source_mode": "combination",
        "missing_data": [],
        "errors": []
    }

    res_ret = retrieve_factors(state)
    assert res_ret["status"] in ["MATCHED", "CALCULATION", "REPORTING"]
    assert len(res_ret["secondary_factors"]) == 1
    selected_ef = res_ret["secondary_factors"][0]
    assert selected_ef["id"] == selected_cand.factor.record_id

    # Recalculate
    state["secondary_factors"] = res_ret["secondary_factors"]
    state["status"] = "CALCULATING"
    res_calc = calculate_pcf(state)
    assert res_calc["status"] == "REPORTING"
    expected_co2e = 0.5 * selected_cand.factor.factor_value
    assert res_calc["total_co2e"] == pytest.approx(expected_co2e)


def test_16_ingestion_validator_safe_null_dimension():
    """16. Ingestion validator safely handles None, empty strings, and unknown dimensions without crashing."""
    from app.services.ingestion.validator import DataQualityValidator
    from app.services.ingestion.models import NormalizedEmissionFactor

    validator = DataQualityValidator()

    from app.services.ingestion.models import ProvenanceMetadata

    prov = ProvenanceMetadata(
        source_dataset="TEST",
        source_filename="test.csv",
        row_number=1
    )

    # Record with None physical dimension and unknown unit
    rec1 = NormalizedEmissionFactor(
        record_id="rec_null_dim",
        source_dataset="TEST",
        category="materials",
        activity_type="material",
        name="Test Material",
        factor_value=1.5,
        factor_unit="unknown_non_standard_unit",
        physical_dimension=None,
        geography="GB",
        publication_version="2026.1",
        provenance=prov,
        gas_basis="CO2e"
    )

    # Record with None factor value
    rec2 = NormalizedEmissionFactor(
        record_id="rec_none_val",
        source_dataset="TEST",
        category="materials",
        activity_type="material",
        name="Test Material 2",
        factor_value=None,
        factor_unit="kg CO2e/kg",
        physical_dimension="mass",
        geography="GB",
        publication_version="2026.1",
        provenance=prov,
        gas_basis="CO2e"
    )

    v1 = validator.validate_record(rec1)
    assert v1.validation_status == "REJECTED"
    assert any("dimension" in note.lower() for note in v1.validation_notes)

    v2 = validator.validate_record(rec2)
    assert v2.validation_status == "REJECTED"
    assert any("none" in note.lower() for note in v2.validation_notes)


def test_17_format_activity_resolution_message_no_nameerror():
    """17. format_activity_resolution_message cleanly formats activity table without primary_acc NameError."""
    from app.api.workflow import format_activity_resolution_message

    test_state = {
        "status": "NEEDS_FACTOR",
        "errors": ["[NEEDS_FACTOR] Emission factor unresolved for 'Wood Weight' (kg)"],
        "activity_summary": [
            {
                "requirement_id": "req_wood",
                "activity_name": "Wood Weight",
                "lifecycle_stage": "Raw Materials",
                "quantity": 2.0,
                "unit": "kg",
                "primary_quantity_accepted": True,
                "factor_required": True,
                "factor_source": "Secondary Lookup Disabled (Manual Mode)",
                "status": "NEEDS_FACTOR",
                "reason": "An emission factor is required to calculate emissions.",
                "action_needed": "Provide primary supplier factor."
            },
            {
                "requirement_id": "req_glue",
                "activity_name": "Glue",
                "lifecycle_stage": "Assembly",
                "quantity": 0.5,
                "unit": "kg",
                "primary_quantity_accepted": True,
                "factor_required": True,
                "factor_source": "Ambiguous Candidates (Review Required)",
                "status": "REVIEW_REQUIRED",
                "reason": "Multiple plausible candidates exist.",
                "action_needed": "Review and confirm factor variant."
            },
            {
                "requirement_id": "req_energy",
                "activity_name": "Sawmilling Energy",
                "lifecycle_stage": "Processing",
                "quantity": None,
                "unit": "kWh",
                "primary_quantity_accepted": False,
                "factor_required": True,
                "factor_source": "Quantity Required First",
                "status": "MISSING_QUANTITY",
                "reason": "Activity quantity not provided.",
                "action_needed": "Provide quantity in kWh."
            }
        ]
    }

    # Must execute cleanly without raising NameError: name 'primary_acc' is not defined
    msg = format_activity_resolution_message(test_state)
    assert msg is not None
    assert "Activity Data & Emission Factor Resolution Summary" in msg
    assert "| Lifecycle Stage | Activity | Quantity & Unit | Primary Data Accepted |" in msg
    assert "| Raw Materials | Wood Weight | 2.0 kg | Yes | NEEDS_FACTOR |" in msg
    assert "| Assembly | Glue | 0.5 kg | Yes | REVIEW_REQUIRED |" in msg
    assert "| Processing | Sawmilling Energy | Missing (kWh) | Missing | MISSING_QUANTITY |" in msg


def _setup_test_session(conv_id: str, initial_state: dict):
    import json
    from app.db.database import get_db
    from app.db.models import User, Conversation, CalculationSession

    db = next(get_db())
    user = db.query(User).filter(User.id == "test_user").first()
    if not user:
        user = User(id="test_user", email="test@pcf.org", role="user")
        db.add(user)
        db.commit()

    existing_calc = db.query(CalculationSession).filter(CalculationSession.conversation_id == conv_id).first()
    if existing_calc:
        db.delete(existing_calc)
        db.commit()

    existing_conv = db.query(Conversation).filter(Conversation.id == conv_id).first()
    if existing_conv:
        db.delete(existing_conv)
        db.commit()

    conv = Conversation(id=conv_id, title="Test Conversation", user_id="test_user")
    db.add(conv)
    db.commit()

    calc_sess = CalculationSession(
        id="calc_" + conv_id,
        conversation_id=conv_id,
        status=initial_state.get("status", "DATA_COLLECTION"),
        current_state_json=json.dumps(initial_state),
        product_name=initial_state.get("product_name", "Wooden Chair")
    )
    db.add(calc_sess)
    db.commit()


def test_18_api_continue_workflow_manual_mode_no_nameerror():
    """18. API /continue endpoint processes Manual Primary Only activity submission without NameError."""
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    conv_id = "test_conv_manual_submission"

    initial_state = {
        "session_id": conv_id,
        "messages": [{"role": "user", "content": "Wooden Chair"}],
        "status": "DATA_COLLECTION",
        "product_name": "Wooden Chair",
        "functional_unit": "1 unit",
        "system_boundary": "Cradle-to-Gate",
        "lifecycle_stages": ["Raw Materials", "Processing", "Assembly"],
        "lifecycle_plan": {
            "product_name": "Wooden Chair",
            "stages": [
                {
                    "id": "s_mat",
                    "name": "Raw Materials",
                    "applicable": True,
                    "order": 0,
                    "required_activity_data": [
                        {"id": "req_wood", "label": "Wood Weight", "unit": "kg", "data_type": "PRIMARY"}
                    ]
                },
                {
                    "id": "s_ass",
                    "name": "Assembly",
                    "applicable": True,
                    "order": 1,
                    "required_activity_data": [
                        {"id": "req_glue", "label": "Glue", "unit": "kg", "data_type": "PRIMARY"}
                    ]
                }
            ]
        },
        "primary_data": [],
        "secondary_factors": [],
        "use_secondary_fallback": False,
        "data_source_mode": "manual",
        "missing_data": [],
        "errors": []
    }

    _setup_test_session(conv_id, initial_state)

    payload = {
        "activities": [
            {
                "id": "act_wood",
                "requirement_id": "req_wood",
                "name": "Wood Weight",
                "quantity": 2.0,
                "unit": "kg",
                "data_type": "PRIMARY"
            },
            {
                "id": "act_glue",
                "requirement_id": "req_glue",
                "name": "Glue",
                "quantity": 0.5,
                "unit": "kg",
                "data_type": "PRIMARY"
            }
        ],
        "use_secondary_fallback": False,
        "data_source_mode": "manual"
    }

    response = client.post(f"/api/v1/workflow/continue/{conv_id}", json=payload)
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
    data = response.json()
    assert data["status"] == "NEEDS_FACTOR"
    # Preserved quantities
    wood_act = next(a for a in data["primary_data"] if a["name"] == "Wood Weight")
    assert wood_act["quantity"] == 2.0
    glue_act = next(a for a in data["primary_data"] if a["name"] == "Glue")
    assert glue_act["quantity"] == 0.5
    # Assistant message does not report NameError
    last_msg = data["messages"][-1]["content"]
    assert "name 'primary_acc' is not defined" not in last_msg
    assert "Activity Data & Emission Factor Resolution Summary" in last_msg


def test_19_api_continue_workflow_combination_mode_no_nameerror():
    """19. API /continue endpoint processes Combination mode submission without NameError."""
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    conv_id = "test_conv_comb_submission"

    initial_state = {
        "session_id": conv_id,
        "messages": [{"role": "user", "content": "Wooden Chair"}],
        "status": "DATA_COLLECTION",
        "product_name": "Wooden Chair",
        "functional_unit": "1 unit",
        "system_boundary": "Cradle-to-Gate",
        "lifecycle_stages": ["Raw Materials", "Assembly"],
        "lifecycle_plan": {
            "product_name": "Wooden Chair",
            "stages": [
                {
                    "id": "s_mat",
                    "name": "Raw Materials",
                    "applicable": True,
                    "order": 0,
                    "required_activity_data": [
                        {"id": "req_wood", "label": "Wood Weight", "unit": "kg", "data_type": "PRIMARY", "material_origin": "primary"}
                    ]
                },
                {
                    "id": "s_ass",
                    "name": "Assembly",
                    "applicable": True,
                    "order": 1,
                    "required_activity_data": [
                        {"id": "req_glue", "label": "Glue", "unit": "kg", "data_type": "PRIMARY"}
                    ]
                }
            ]
        },
        "primary_data": [],
        "secondary_factors": [],
        "use_secondary_fallback": True,
        "data_source_mode": "combination",
        "missing_data": [],
        "errors": []
    }

    _setup_test_session(conv_id, initial_state)

    payload = {
        "activities": [
            {
                "id": "act_wood",
                "requirement_id": "req_wood",
                "name": "Wood Weight",
                "quantity": 2.0,
                "unit": "kg",
                "material_origin": "primary",
                "data_type": "PRIMARY"
            },
            {
                "id": "act_glue",
                "requirement_id": "req_glue",
                "name": "Glue",
                "quantity": 0.5,
                "unit": "kg",
                "data_type": "PRIMARY"
            }
        ],
        "use_secondary_fallback": True,
        "data_source_mode": "combination"
    }

    response = client.post(f"/api/v1/workflow/continue/{conv_id}", json=payload)
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
    data = response.json()
    # Wood matches UK DEFRA, Glue gives REVIEW_REQUIRED
    assert data["status"] in ["REVIEW_REQUIRED", "CALCULATING", "REPORTING", "CALCULATED"]
    wood_act = next(a for a in data["primary_data"] if a["name"] == "Wood Weight")
    assert wood_act["quantity"] == 2.0
    last_msg = data["messages"][-1]["content"]
    assert "name 'primary_acc' is not defined" not in last_msg


def test_20_api_continue_workflow_omitted_optional_fields():
    """20. API /continue endpoint safely handles activities with all optional fields omitted or None."""
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    conv_id = "test_conv_null_fields"

    initial_state = {
        "session_id": conv_id,
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Wooden Chair",
        "primary_data": [],
        "secondary_factors": [],
        "errors": []
    }

    _setup_test_session(conv_id, initial_state)

    payload = {
        "activities": [
            {
                "id": "act_null_opts",
                "name": "Wood Component",
                "quantity": 3.5,
                "unit": "kg",
                "ef_id": None,
                "primary_ef_value": None,
                "primary_ef_unit": None,
                "direct_emissions": None,
                "provenance": None,
                "material_origin": None,
                "transport_mode": None
            }
        ],
        "use_secondary_fallback": True,
        "data_source_mode": "combination"
    }

    response = client.post(f"/api/v1/workflow/continue/{conv_id}", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["primary_data"][0]["quantity"] == 3.5
    last_msg = data["messages"][-1]["content"]
    assert "name 'primary_acc' is not defined" not in last_msg


def test_21_mode_switch_from_manual_to_combination_via_api():
    """21. Switching data-source mode from manual to combination via API recalculates factors and preserves quantities."""
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    conv_id = "test_conv_mode_switch_api"

    initial_state = {
        "session_id": conv_id,
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Wooden Chair",
        "functional_unit": "1 unit",
        "system_boundary": "Cradle-to-Gate",
        "lifecycle_stages": ["Raw Materials"],
        "primary_data": [],
        "secondary_factors": [],
        "errors": []
    }

    _setup_test_session(conv_id, initial_state)

    activities_payload = [
        {
            "id": "act_wood",
            "name": "Wood Weight",
            "quantity": 2.5,
            "unit": "kg",
            "material_origin": "primary",
            "data_type": "PRIMARY"
        }
    ]

    # Step 1: Submit in Manual mode
    resp_manual = client.post(
        f"/api/v1/workflow/continue/{conv_id}",
        json={
            "activities": activities_payload,
            "use_secondary_fallback": False,
            "data_source_mode": "manual"
        }
    )
    assert resp_manual.status_code == 200
    data_manual = resp_manual.json()
    assert data_manual["status"] == "NEEDS_FACTOR"
    assert len(data_manual["secondary_factors"]) == 0

    # Step 2: Switch to Combination mode
    resp_comb = client.post(
        f"/api/v1/workflow/continue/{conv_id}",
        json={
            "activities": activities_payload,
            "use_secondary_fallback": True,
            "data_source_mode": "combination"
        }
    )
    assert resp_comb.status_code == 200
    data_comb = resp_comb.json()
    assert data_comb["status"] in ["MATCHED", "CALCULATION", "REPORTING", "CALCULATED"]
    assert len(data_comb["secondary_factors"]) >= 1
    # Preserved quantity
    assert data_comb["primary_data"][0]["quantity"] == 2.5
    assert "name 'primary_acc' is not defined" not in data_comb["messages"][-1]["content"]





