import pytest
from app.services.workflow.graph import create_pcf_workflow
from app.services.workflow.state import PCFState

def test_pcf_workflow_success():
    app = create_pcf_workflow()
    
    initial_state = PCFState(
        session_id="test_1",
        messages=[{"role": "user", "content": "I want to calculate PCF for a Cotton T-Shirt"}],
        status="RETRIEVAL",
        product_name="Cotton T-Shirt",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Grave",
        lifecycle_stages=[],
        primary_data=[
            {"id": "act1", "name": "Raw Cotton", "quantity": 0.5, "unit": "kg", "ef_id": "ef1"},
            {"id": "act2", "name": "Knitting", "quantity": 1.5, "unit": "kWh", "ef_id": "ef2"}
        ],
        secondary_factors=[],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        errors=[]
    )
    
    # Run graph
    final_state = app.invoke(initial_state)
    
    assert final_state["product_name"] == "Cotton T-Shirt"
    assert len(final_state["secondary_factors"]) == 2
    
    # 0.5 kg * 1.0 = 0.5
    # 1.5 kWh * 1.0 = 1.5
    # Total = 2.0
    assert final_state["total_co2e"] == pytest.approx(2.0)
    assert final_state["status"] == "DEMO_CALCULATED"
    assert final_state["report_data"] is not None
    assert final_state["report_data"]["product"] == "Cotton T-Shirt"
    
    # Verify mock calculation warning
    from app.api.workflow import generate_done_message
    msg = generate_done_message(final_state)
    assert "DEMO_CALCULATION" in msg
    assert "Demo calculation using temporary test factors" in msg

def test_pcf_workflow_missing_factor_error():
    app = create_pcf_workflow()
    
    # Same but with an invalid unit or factor missing
    initial_state = PCFState(
        session_id="test_2",
        messages=[{"role": "user", "content": "I want to calculate PCF for a Cotton T-Shirt"}],
        status="RETRIEVAL",
        product_name="Cotton T-Shirt",
        functional_unit="1 unit",
        system_boundary="Cradle-to-Grave",
        lifecycle_stages=[],
        primary_data=[
            {"id": "act1", "name": "Raw Cotton", "quantity": 0.5, "unit": "liters", "ef_id": "ef1"}, # Liters will cause UnitConversionError
        ],
        secondary_factors=[],
        missing_data=[],
        total_co2e=None,
        report_data=None,
        errors=[]
    )
    
    final_state = app.invoke(initial_state)
    
    assert final_state["status"] == "ERROR"
    assert len(final_state["errors"]) > 0
    assert "Unsupported target base unit: liters" in final_state["errors"][0]
    assert final_state["total_co2e"] is None
