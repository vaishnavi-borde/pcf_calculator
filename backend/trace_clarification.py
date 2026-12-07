import os
import sys
import json
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from app.services.workflow.graph import create_pcf_workflow
from app.services.workflow.state import PCFState

def trace():
    app = create_pcf_workflow()
    print("--- STEP 1: INITIAL 'cycle' ---")
    initial_state = PCFState(
        session_id="trace_1",
        messages=[{"role": "user", "content": "cycle"}],
        status="IDENTIFY_PRODUCT",
        product_name=None,
        functional_unit=None,
        system_boundary=None,
        original_product_input="cycle",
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
    
    state1 = app.invoke(initial_state)
    print("STATUS:", state1["status"])
    print("PRODUCT_NAME:", state1.get("product_name"))
    print("RESOLUTION:", state1.get("product_classification", {}).get("resolution"))
    
    print("\n--- STEP 2: CLARIFICATION 'motorcycle' ---")
    # Simulate the /clarify API appending to history
    state1["messages"].append({"role": "assistant", "content": state1.get("product_classification", {}).get("clarification_question", "")})
    state1["messages"].append({"role": "user", "content": "motorcycle"})
    state1["clarification_history"].append("motorcycle")
    
    state2 = app.invoke(state1)
    print("STATUS:", state2["status"])
    print("PRODUCT_NAME:", state2.get("product_name"))
    
    class_info = state2.get("product_classification", {})
    print("CLASSIFICATION STATUS:", class_info.get("resolution"))
    print("PRODUCT CATEGORY:", class_info.get("category"))
    print("PRODUCT SUBCATEGORY:", class_info.get("subcategory"))
    
    print("\n--- INTERNAL STATE ---")
    print("original_product_input:", state2.get("original_product_input"))
    print("clarification_history:", state2.get("clarification_history"))
    print("lifecycle_plan (should be missing until boundary set):", "Present" if state2.get("lifecycle_plan") else "Not generated")
    
if __name__ == "__main__":
    trace()
