import pytest
from unittest.mock import patch, MagicMock
from app.services.workflow.graph import create_pcf_workflow
from app.services.workflow.state import PCFState
from app.api.workflow import generate_done_message
from app.services.lifecycle.models import ProductClassification
from app.services.workflow.state import ProductIdentification

def test_mixed_primary_and_secondary_data():
    app = create_pcf_workflow()
    
    # 1. Partial primary data + secondary benchmark data -> DEMO_CALCULATED / CALCULATED
    # 5. Primary value is never overwritten by secondary data
    # 7. Primary/secondary source types remain distinguishable
    initial_state = PCFState(
        session_id="test_edge_1",
        messages=[],
        status="RETRIEVAL",
        product_name="Laptop",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Grave",
        lifecycle_stages=[],
        lifecycle_plan={"stages": []},
        product_classification={"resolution": "IDENTIFIED", "product_type": "finished_product"},
        primary_data=[
            {"id": "act1", "name": "Assembly", "quantity": 10.0, "unit": "kWh", "ef_id": "ef1", "data_type": "PRIMARY", "requirement_id": "req_1"},
            {"id": "act2", "name": "Transport", "quantity": 5.0, "unit": "km", "ef_id": "ef2", "data_type": "SECONDARY", "requirement_id": "req_2"}
        ],
        secondary_factors=[],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        use_secondary_fallback=True,
        errors=[]
    )
    
    final_state = app.invoke(initial_state)
    
    # Validation
    assert final_state["status"] == "DEMO_CALCULATED"
    
    # The first activity should be PRIMARY and 10.0 quantity
    primary_act = next(a for a in final_state["primary_data"] if a["id"] == "act1")
    assert primary_act["quantity"] == 10.0
    assert primary_act["data_type"] == "PRIMARY"
    
    # The second activity should be SECONDARY and retain its 5.0 quantity
    secondary_act = next(a for a in final_state["primary_data"] if a["id"] == "act2")
    assert secondary_act["quantity"] == 5.0
    assert secondary_act["data_type"] == "SECONDARY"
    
    # Data source breakdown
    report = final_state["report_data"]
    assert "data_sources" in report
    assert report["data_sources"]["Primary activity data"] == "50%"
    assert report["data_sources"]["Secondary benchmark data"] == "50%"
    
def test_no_primary_data_no_secondary_factor():
    app = create_pcf_workflow()
    
    # Missing factor for activity blocks calculation -> NEEDS_FACTOR
    initial_state = PCFState(
        session_id="test_edge_2",
        messages=[],
        status="RETRIEVAL",
        product_name="Laptop",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Grave",
        lifecycle_stages=[],
        primary_data=[
            {"id": "act1", "name": "Assembly", "quantity": 10.0, "unit": "kWh", "ef_id": "nonexistent_ef", "data_type": "PRIMARY", "requirement_id": "req_1"}
        ],
        secondary_factors=[],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        use_secondary_fallback=True,
        errors=[]
    )
    
    # Calling calculate directly with unresolved factor
    from app.services.workflow.nodes import calculate_pcf
    result = calculate_pcf(initial_state)
    
    assert result["status"] == "NEEDS_FACTOR"
    assert any("Unresolved emission factor" in e for e in result["errors"])

def test_no_primary_data_fallback_disabled():
    app = create_pcf_workflow()
    
    initial_state = PCFState(
        session_id="test_edge_3",
        messages=[],
        status="CALCULATION",
        product_name="Laptop",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Grave",
        lifecycle_stages=[],
        lifecycle_plan={"stages": []},
        product_classification={"resolution": "IDENTIFIED", "product_type": "finished_product"},
        primary_data=[
            {"id": "act1", "name": "Assembly", "quantity": None, "unit": "kWh", "ef_id": "ef1", "data_type": "MISSING", "requirement_id": "req_1"}
        ],
        secondary_factors=[
            {"id": "ef1", "name": "Mock Factor", "value": 1.0, "unit": "kg CO2e / kWh", "source_type": "TEST_MOCK"}
        ],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        use_secondary_fallback=False, # Disabled!
        errors=[]
    )
    
    from app.services.workflow.nodes import calculate_pcf
    result = calculate_pcf(initial_state)
    
    assert result["status"] == "DATA_COLLECTION"
    assert any("Missing required activity input quantity" in e or "Missing activity data" in e for e in result["errors"])

def test_ambiguous_product_clarification_required():
    app = create_pcf_workflow()
    
    initial_state = PCFState(
        session_id="test_edge_4",
        messages=[{"role": "user", "content": "Cycle"}],
        status="IDENTIFY",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=[],
        primary_data=[],
        secondary_factors=[],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        use_secondary_fallback=False,
        errors=[]
    )
    
    final_state = app.invoke(initial_state)
    assert final_state["status"] == "CLARIFICATION_REQUIRED"
    assert final_state["product_classification"]["resolution"] in ["AMBIGUOUS", "UNKNOWN"]

@patch("app.services.workflow.nodes.llm")
def test_ambiguous_cycle_to_motorcycle(mock_llm):
    # Mock identify_product extraction
    mock_id_res = MagicMock()
    mock_id_res.product_name = "Motorcycle"
    mock_id_res.functional_unit = "1 unit"
    mock_id_res.system_boundary = "Cradle-to-Gate"
    
    # Mock classify_product
    mock_class_res = ProductClassification(
        product_name="Motorcycle", category="Vehicles", subcategory="Motorcycle",
        material_profile=[], product_type="finished_product", resolution="IDENTIFIED"
    )
    
    # configure mock_llm to return these based on the expected structure type
    def mock_generate(prompt, schema_class):
        if schema_class == ProductIdentification:
            return mock_id_res
        elif schema_class == ProductClassification:
            return mock_class_res
    
    mock_llm.generate_structured.side_effect = mock_generate
    
    app = create_pcf_workflow()
    
    initial_state = PCFState(
        session_id="test_edge_6",
        messages=[
            {"role": "user", "content": "Cycle"},
            {"role": "assistant", "content": "I need a little more information. Do you mean a bicycle?"},
            {"role": "user", "content": "motorcycle"}
        ],
        status="IDENTIFY",
        product_name="Cycle",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=[],
        product_classification={"resolution": "AMBIGUOUS", "product_type": "finished_product"},
        primary_data=[],
        secondary_factors=[],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        use_secondary_fallback=False,
        errors=[]
    )
    
    final_state = app.invoke(initial_state)
    assert final_state["status"] == "SET_BOUNDARY"
    assert "Motorcycle" in final_state["product_name"]
    assert final_state["product_classification"]["resolution"] == "IDENTIFIED"

@patch("app.services.workflow.nodes.llm")
def test_ambiguous_cycle_to_road_bike(mock_llm):
    # Mock identify_product extraction
    mock_id_res = MagicMock()
    mock_id_res.product_name = "Road Bike"
    mock_id_res.functional_unit = "1 unit"
    mock_id_res.system_boundary = "Cradle-to-Gate"
    
    # Mock classify_product
    mock_class_res = ProductClassification(
        product_name="Road Bike", category="Vehicles", subcategory="Bicycle",
        material_profile=[], product_type="finished_product", resolution="IDENTIFIED"
    )
    
    # configure mock_llm to return these based on the expected structure type
    def mock_generate(prompt, schema_class):
        if schema_class == ProductIdentification:
            return mock_id_res
        elif schema_class == ProductClassification:
            return mock_class_res
    
    mock_llm.generate_structured.side_effect = mock_generate
    
    app = create_pcf_workflow()
    
    initial_state = PCFState(
        session_id="test_edge_7",
        messages=[
            {"role": "user", "content": "Cycle"},
            {"role": "assistant", "content": "I need a little more information. Do you mean a bicycle?"},
            {"role": "user", "content": "road bike"}
        ],
        status="IDENTIFY",
        product_name="Cycle",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=[],
        product_classification={"resolution": "AMBIGUOUS", "product_type": "finished_product"},
        primary_data=[],
        secondary_factors=[],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        use_secondary_fallback=False,
        errors=[]
    )
    
    final_state = app.invoke(initial_state)
    assert final_state["status"] == "SET_BOUNDARY"
    assert "Bike" in final_state["product_name"] or "Bicycle" in final_state["product_name"]
    assert final_state["product_classification"]["resolution"] == "IDENTIFIED"
def test_unknown_product_clarification_required():
    app = create_pcf_workflow()
    
    initial_state = PCFState(
        session_id="test_edge_5",
        messages=[{"role": "user", "content": "xyz123 object"}],
        status="IDENTIFY",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Gate",
        lifecycle_stages=[],
        primary_data=[],
        secondary_factors=[],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        use_secondary_fallback=False,
        errors=[]
    )
    
    final_state = app.invoke(initial_state)
    assert final_state["status"] == "CLARIFICATION_REQUIRED"
    assert "UNKNOWN" == final_state["product_classification"]["resolution"]
