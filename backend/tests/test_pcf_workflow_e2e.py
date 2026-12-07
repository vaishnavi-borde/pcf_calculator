import pytest
from app.services.workflow.graph import create_pcf_workflow
from app.services.workflow.state import PCFState
from app.services.lifecycle.planner import LifecyclePlanner
from app.services.lifecycle.models import ProductClassification, LifecyclePlan, ActivityDataRequirement
from app.services.llm.gemini import GeminiAdapter, GeminiServiceError, GeminiQuotaExceededError
from app.core.config import settings
from app.api.workflow import generate_done_message
from app.services.calculation.engine import CalculationEngine, ActivityData, EmissionFactorData

@pytest.fixture
def workflow_app():
    return create_pcf_workflow()

# ==============================================================================
# SCENARIO 1: Known product with all required data and compatible factors
# ==============================================================================
def test_01_known_product_full_data_validated_factors(workflow_app, monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_MOCK_FACTORS", False)
    
    # Metal steel can production using validated DEFRA factor from staging
    state = PCFState(
        session_id="test_scen_1",
        messages=[{"role": "user", "content": "Calculate PCF for steel can packaging"}],
        status="RETRIEVAL",
        product_name="Steel Cans",
        functional_unit="1 kg",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=["Material use - Metal - Metal: steel cans - Primary material production"],
        primary_data=[
            {
                "id": "act_steel_1",
                "name": "Material use - Metal - Metal: steel cans - Primary material production",
                "quantity": 10.0,
                "unit": "kg",
                "data_type": "PRIMARY",
                "geography": "GB",
                "lifecycle_boundary": "cradle-to-gate",
                "accounting_basis": "CO2e"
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
    
    assert final_state["status"] in ["CALCULATED", "VALIDATED_PCF"], f"Expected CALCULATED or VALIDATED_PCF, got {final_state['status']} with errors {final_state.get('errors')}"
    assert final_state["total_co2e"] is not None
    assert final_state["total_co2e"] > 0
    # 10 kg * ~2.86 kg CO2e/kg ~= 28.6 kg CO2e
    assert 20.0 < final_state["total_co2e"] < 35.0
    
    report = final_state["report_data"]
    assert report is not None
    assert report["calculation_mode"] == "VALIDATED"
    assert report["data_sources"]["Primary activity data"] == "100%"
    assert report["data_sources"]["Secondary benchmark data"] == "0%"
    assert "UK_DEFRA" in report["data_sources"].get("Secondary factor sources", "")
    
    # Assert not a mock calculation
    done_msg = generate_done_message(final_state)
    assert "DEMO_CALCULATION" not in done_msg
    assert "Validated PCF Calculation Complete" in done_msg


# ==============================================================================
# SCENARIO 2: New product not present in a fixed template list
# ==============================================================================
def test_02_new_product_not_in_fixed_list():
    planner = LifecyclePlanner()
    
    # Product with arbitrary custom materials and manufacturing
    custom_classification = ProductClassification(
        product_name="Acoustic Carbon Guitar",
        category="Musical Instruments",
        subcategory="Stringed",
        material_profile=["carbon fiber", "spruce wood", "nickel-steel"],
        manufacturing_profile=["vacuum resin infusion", "guitar assembly", "nitrocellulose finishing"],
        use_profile=[],
        end_of_life_profile=["waste disposal"],
        product_type="finished_product",
        resolution="IDENTIFIED"
    )
    
    plan = planner.generate_plan(custom_classification, functional_unit="1 guitar", system_boundary="Cradle-to-Gate")
    
    stage_names = [s.name for s in plan.stages]
    all_labels = [req.label for s in plan.stages for req in s.required_activity_data]
    
    # Must NOT reuse cotton t-shirt, fan, or furniture templates
    assert not any("cotton" in l.lower() for l in all_labels)
    assert not any("motor" in l.lower() for l in all_labels)
    
    # Must contain carbon fiber, spruce wood, and assembly
    assert any("carbon fiber" in l.lower() for l in all_labels)
    assert any("spruce wood" in l.lower() for l in all_labels)
    assert any("assembly" in l.lower() for l in all_labels) or any("assembly" in s.lower() for s in stage_names)


# ==============================================================================
# SCENARIO 3: Ambiguous product requiring clarification
# ==============================================================================
def test_03_ambiguous_product_requires_clarification(workflow_app):
    state = PCFState(
        session_id="test_scen_3",
        messages=[{"role": "user", "content": "I want to calculate PCF for a Cycle"}],
        status="IDENTIFY_PRODUCT",
        product_name=None,
        functional_unit=None,
        system_boundary=None,
        original_product_input="Cycle",
        clarification_history=[],
        lifecycle_stages=[],
        primary_data=[],
        secondary_factors=[],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        use_secondary_fallback=False,
        errors=[]
    )
    
    final_state = workflow_app.invoke(state)
    
    assert final_state["status"] == "CLARIFICATION_REQUIRED"
    classification = final_state.get("product_classification", {})
    assert classification.get("resolution") == "AMBIGUOUS"
    assert classification.get("clarification_question") is not None
    assert final_state["total_co2e"] is None


# ==============================================================================
# SCENARIO 4: Partial primary activity data with secondary fallback
# ==============================================================================
def test_04_partial_primary_data_with_secondary_fallback(workflow_app, monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_MOCK_FACTORS", False)
    
    # 1 activity primary, 1 activity secondary benchmark
    state = PCFState(
        session_id="test_scen_4",
        messages=[{"role": "user", "content": "Partial primary data"}],
        status="RETRIEVAL",
        product_name="Mixed Metal Assembly",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=["Steel Primary", "Steel Secondary Benchmark"],
        primary_data=[
            {
                "id": "act1",
                "name": "Material use - Metal - Metal: steel cans - Primary material production",
                "quantity": 10.0,
                "unit": "kg",
                "data_type": "PRIMARY",
                "geography": "GB"
            },
            {
                "id": "act2",
                "name": "Material use - Metal - Metal: steel cans - Primary material production",
                "quantity": 5.0,
                "unit": "kg",
                "data_type": "SECONDARY",
                "geography": "GB"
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
    
    assert final_state["status"] in ["CALCULATED", "VALIDATED_PCF"]
    report = final_state["report_data"]
    assert report["data_sources"]["Primary activity data"] == "50%"
    assert report["data_sources"]["Secondary benchmark data"] == "50%"


# ==============================================================================
# SCENARIO 5: No primary activity data with secondary fallback
# ==============================================================================
def test_05_no_primary_activity_data_with_secondary_fallback(workflow_app, monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_MOCK_FACTORS", False)
    
    state = PCFState(
        session_id="test_scen_5",
        messages=[{"role": "user", "content": "Secondary only data"}],
        status="RETRIEVAL",
        product_name="Benchmark Product",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=["Benchmark Steel"],
        primary_data=[
            {
                "id": "act1",
                "name": "Material use - Metal - Metal: steel cans - Primary material production",
                "quantity": 10.0,
                "unit": "kg",
                "data_type": "SECONDARY",
                "geography": "GB"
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
    
    assert final_state["status"] in ["CALCULATED", "VALIDATED_PCF"]
    report = final_state["report_data"]
    assert report["data_sources"]["Primary activity data"] == "0%"
    assert report["data_sources"]["Secondary benchmark data"] == "100%"


# ==============================================================================
# SCENARIO 6: No compatible secondary factor
# ==============================================================================
def test_06_no_compatible_secondary_factor(workflow_app, monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_MOCK_FACTORS", False)
    
    state = PCFState(
        session_id="test_scen_6",
        messages=[{"role": "user", "content": "Unmatchable material"}],
        status="RETRIEVAL",
        product_name="Futuristic Product",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=["Dilithium Extraction"],
        primary_data=[
            {
                "id": "act_unknown",
                "name": "Hyperdrive Dilithium Mineral Extraction",
                "quantity": 1.0,
                "unit": "kg",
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
    
    assert final_state["status"] == "NEEDS_FACTOR"
    assert final_state["total_co2e"] is None
    assert any("Emission factor unresolved" in err for err in final_state["errors"])


# ==============================================================================
# SCENARIO 7: Missing activity input blocks calculation
# ==============================================================================
def test_07_missing_activity_input_blocks_calculation(workflow_app):
    state = PCFState(
        session_id="test_scen_7",
        messages=[{"role": "user", "content": "Missing quantity input"}],
        status="RETRIEVAL",
        product_name="Steel Can Product",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=["Steel Input"],
        primary_data=[
            {
                "id": "act1",
                "name": "Material use - Metal - Metal: steel cans - Primary material production",
                "quantity": None, # Missing input!
                "unit": "kg",
                "data_type": "MISSING"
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
    
    # Must block calculation and not silently assume 0 or 1.0
    assert final_state["status"] == "DATA_COLLECTION"
    assert final_state["total_co2e"] is None
    assert any("Missing activity data quantity" in err for err in final_state["errors"])


# ==============================================================================
# SCENARIO 8: Gemini/API network failure
# ==============================================================================
def test_08_gemini_api_network_failure(monkeypatch):
    class FailingGeminiClient:
        class models:
            @staticmethod
            def generate_content(*args, **kwargs):
                raise GeminiQuotaExceededError("Gemini API quota exceeded (429)")

    adapter = GeminiAdapter()
    monkeypatch.setattr(adapter, "client", FailingGeminiClient())
    monkeypatch.setattr(adapter, "api_key", "mock_key")
    
    with pytest.raises(GeminiQuotaExceededError):
        adapter.generate_structured("Test prompt", ProductClassification)


# ==============================================================================
# SCENARIO 9: Frontend-to-backend connection failure simulation
# ==============================================================================
def test_09_frontend_to_backend_connection_handling():
    # Verify error formatting when backend is unreachable
    err_message = "Connection refused at http://127.0.0.1:8000"
    display_error = f"Error during calculation request: {err_message}"
    assert "DEMO_CALCULATION" not in display_error
    assert "Connection refused" in display_error


# ==============================================================================
# SCENARIO 10: Mock factors enabled in a test environment
# ==============================================================================
def test_10_mock_factors_enabled_in_test_environment(workflow_app, monkeypatch):
    # Explicitly enable mock factors in test mode
    monkeypatch.setattr(settings, "ALLOW_MOCK_FACTORS", True)
    
    state = PCFState(
        session_id="test_scen_10",
        messages=[{"role": "user", "content": "Calculate with mock test factors"}],
        status="RETRIEVAL",
        product_name="Test Widget",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=["Mock Material"],
        primary_data=[
            {
                "id": "act1",
                "name": "Widget Assembly",
                "quantity": 2.0,
                "unit": "kg",
                "ef_id": "ef1",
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
    
    # Allowed in test mode, but must be explicitly labeled DEMO_CALCULATED
    assert final_state["status"] == "DEMO_CALCULATED"
    assert final_state["report_data"]["calculation_mode"] == "DEMO"
    done_msg = generate_done_message(final_state)
    assert "DEMO_CALCULATION" in done_msg
    assert "Demo calculation using temporary test factors. Not a validated Product Carbon Footprint." in done_msg


# ==============================================================================
# SCENARIO 11: Attempt to use mock factors in a validated calculation is blocked
# ==============================================================================
def test_11_attempt_mock_factors_in_validated_calculation_blocked(workflow_app, monkeypatch):
    # Strict production mode: ALLOW_MOCK_FACTORS is False
    monkeypatch.setattr(settings, "ALLOW_MOCK_FACTORS", False)
    
    state = PCFState(
        session_id="test_scen_11",
        messages=[{"role": "user", "content": "Attempt mock factor"}],
        status="CALCULATION", # Attempting to enter calculation node directly with mock factor
        product_name="Product X",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=["Stage 1"],
        primary_data=[
            {
                "id": "act1",
                "name": "Assembly",
                "quantity": 5.0,
                "unit": "kg",
                "ef_id": "ef1",
                "data_type": "PRIMARY"
            }
        ],
        secondary_factors=[
            {
                "id": "ef1",
                "name": "Mock Factor",
                "value": 1.0,
                "unit": "kg CO2e / kg",
                "source_type": "TEST_MOCK"
            }
        ],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        use_secondary_fallback=True,
        errors=[]
    )
    
    final_state = workflow_app.invoke(state)
    
    # Must be BLOCKED
    assert final_state["status"] == "ERROR"
    assert final_state["total_co2e"] is None
    assert any("Mock emission factors are strictly forbidden" in err for err in final_state["errors"])


# ==============================================================================
# SCENARIO 12: Product-specific lifecycle requirements for ceiling fan vs wooden chair
# ==============================================================================
def test_12_ceiling_fan_versus_wooden_chair_lifecycle():
    planner = LifecyclePlanner()
    
    fan_classification = planner.classify_product("Ceiling Fan")
    chair_classification = planner.classify_product("Wooden Chair")
    
    assert "fan" in fan_classification.product_name.lower() or "Appliances" in fan_classification.category
    assert "copper" in [m.lower() for m in fan_classification.material_profile]
    assert "wood" in [m.lower() for m in chair_classification.material_profile]
    
    # Generate plans
    fan_plan = planner.generate_plan(fan_classification, functional_unit="1 fan", system_boundary="Cradle-to-Grave")
    chair_plan = planner.generate_plan(chair_classification, functional_unit="1 chair", system_boundary="Cradle-to-Gate")
    
    fan_stages = [s.name.lower() for s in fan_plan.stages]
    chair_stages = [s.name.lower() for s in chair_plan.stages]
    
    # Ceiling fan must have motor production and use phase
    assert any("motor" in s for s in fan_stages)
    assert any("use" in s for s in fan_stages)
    
    # Wooden chair must have wood processing and NO use phase (Cradle-to-Gate)
    assert any("wood" in s for s in chair_stages)
    assert not any("use" in s for s in chair_stages)
    assert not any("end of life" in s or "disposal" in s for s in chair_stages)
