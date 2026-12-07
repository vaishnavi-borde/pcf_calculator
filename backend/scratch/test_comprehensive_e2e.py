import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import uuid
import requests

BACKEND_URL = "http://127.0.0.1:8000"
API_BASE = f"{BACKEND_URL}/api/v1/workflow"
HEADERS = {"Authorization": "Bearer dev-test-token"}

def test_full_resolution_and_calculation():
    print("=== STARTING COMPREHENSIVE E2E VERIFICATION TEST ===")
    
    # 1. Start Workflow Session
    print("\n--- 1. Testing POST /start ---")
    start_payload = {
        "message": "Calculate PCF for Acoustic Wooden Partition in United Kingdom"
    }
    r = requests.post(f"{API_BASE}/start", json=start_payload, headers=HEADERS)
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    start_data = r.json()
    session_id = start_data["session_id"]
    print(f"Session started: {session_id}, status: {start_data.get('status')}, product: {start_data.get('product_name')}")
    
    # 2. Set Boundary
    print("\n--- 2. Testing POST /set_boundary ---")
    boundary_payload = {
        "functional_unit": "1 partition unit (10 kg, 2.5m x 1.2m)",
        "system_boundary": "Cradle-to-Grave"
    }
    r = requests.post(f"{API_BASE}/set_boundary/{session_id}", json=boundary_payload, headers=HEADERS)
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    boundary_data = r.json()
    print(f"Boundary set: {boundary_data.get('status')}")
    assert "lifecycle_plan" in boundary_data, "Lifecycle plan should be present"
    
    # 3. Test Manual Mode (Strict Supplier Factors Only)
    print("\n--- 3. Testing POST /continue in MANUAL mode ---")
    manual_activities = [
        {
            "id": "act_wood_man",
            "name": "Wood Material",
            "quantity": 10.0,
            "unit": "kg",
            "requirement_id": "req_wood"
        },
        {
            "id": "act_recycle_man",
            "name": "Material Recycling",
            "quantity": 5.0,
            "unit": "kg",
            "requirement_id": "req_recycle"
        }
    ]
    r = requests.post(f"{API_BASE}/continue/{session_id}", json={
        "activities": manual_activities,
        "data_source_mode": "manual",
        "use_secondary_fallback": False
    }, headers=HEADERS)
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    manual_data = r.json()
    print(f"Manual mode status: {manual_data.get('status')}")
    assert manual_data.get("status") == "NEEDS_FACTOR", f"Manual mode without supplier factors must require factors, got {manual_data.get('status')}"
    for act_sum in manual_data.get("activity_summary", []):
        assert act_sum.get("status") == "NEEDS_FACTOR", f"Expected NEEDS_FACTOR in manual mode, got {act_sum.get('status')}"
    print("PASS: Manual mode strictly blocks calculation and enforces supplier factors.")

    # 4. Test Combination Mode (Recommended Default: Primary Data + Staged Benchmark + AI Proxy Fallback)
    print("\n--- 4. Testing POST /continue in COMBINATION mode with proxy fallback ---")
    combo_activities = [
        {
            "id": "act_wood",
            "requirement_id": "req_wood",
            "name": "Wood Material",
            "quantity": 10.0,
            "unit": "kg"
        },
        {
            "id": "act_transport",
            "requirement_id": "req_transport",
            "name": "Delivery Transport",
            "quantity": 100.0,
            "unit": "tkm"
        },
        {
            "id": "act_recycle",
            "requirement_id": "req_recycle",
            "name": "Material Recycling",
            "quantity": 5.0,
            "unit": "kg"
        }
    ]
    r = requests.post(f"{API_BASE}/continue/{session_id}", json={
        "activities": combo_activities,
        "data_source_mode": "combination",
        "use_secondary_fallback": True
    }, headers=HEADERS)
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    combo_data = r.json()
    print(f"Combination mode status: {combo_data.get('status')}")
    
    summary = {s.get("activity_name"): s for s in combo_data.get("activity_summary", [])}
    print("Activity summaries in Combination mode:")
    for name, s in summary.items():
        print(f" - {name}: status={s.get('status')}, source={s.get('factor_source')}, is_proxy={s.get('is_proxy')}, value={s.get('factor_value')}")
    
    # Check Material Recycling resolution (AI Proxy / Benchmark Proxy Fallback)
    recycle_sum = summary.get("Material Recycling")
    assert recycle_sum is not None, "Material Recycling should be in summary"
    assert recycle_sum.get("status") in ["RESOLVED", "MATCHED"], f"Material Recycling should be resolved by proxy fallback, got {recycle_sum.get('status')}"
    assert recycle_sum.get("is_proxy") is True or "Proxy" in str(recycle_sum.get("factor_source")), "Material Recycling should be tagged as proxy"
    print("PASS: AI Proxy fallback successfully resolved Material Recycling!")

    # 5. Resolve Any Review Items (e.g. Confirm Wood Material candidate variant)
    print("\n--- 5. Candidate Variant Confirmation ---")
    confirmed_activities = []
    for act in combo_data.get("primary_data", []):
        act_copy = dict(act)
        sum_item = summary.get(act.get("name"))
        if sum_item and sum_item.get("status") == "REVIEW_REQUIRED" and sum_item.get("candidates"):
            top_cand = sum_item["candidates"][0]
            print(f"Confirming candidate variant for '{act.get('name')}': {top_cand['name']} (ID: {top_cand['id']})")
            act_copy["ef_id"] = top_cand["id"]
        confirmed_activities.append(act_copy)
    
    r = requests.post(f"{API_BASE}/continue/{session_id}", json={
        "activities": confirmed_activities,
        "data_source_mode": "combination",
        "use_secondary_fallback": True
    }, headers=HEADERS)
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    final_data = r.json()
    print(f"Final resolution status: {final_data.get('status')}")
    print(f"Total CO2e: {final_data.get('total_co2e')} kg CO2e")
    assert final_data.get("status") == "CALCULATED", f"Expected CALCULATED, got {final_data.get('status')}"
    assert final_data.get("total_co2e") is not None and final_data.get("total_co2e") > 0, "Total CO2e must be positive"
    print(f"PASS: Deterministic calculation succeeded with total {final_data.get('total_co2e'):.4f} kg CO2e!")

    # 6. Verify Relational Persistence in Neon PostgreSQL
    print("\n--- 6. Verifying Relational Persistence in Database ---")
    from app.db.database import SessionLocal
    from app.models.models import CalculationSession, ProcessActivity, DataRecord, ProxyAssumption, EmissionResult
    
    db = SessionLocal()
    try:
        session_row = db.query(CalculationSession).filter(CalculationSession.conversation_id == session_id).first()
        assert session_row is not None, f"CalculationSession for conversation {session_id} must exist in DB"
        actual_session_id = session_row.id
        print(f"CalculationSession DB ID: {actual_session_id}, status: {session_row.status}")
        
        activities_count = db.query(ProcessActivity).filter(ProcessActivity.session_id == actual_session_id).count()
        records_count = db.query(DataRecord).filter(DataRecord.session_id == actual_session_id).count()
        assumptions_count = db.query(ProxyAssumption).filter(ProxyAssumption.session_id == actual_session_id).count()
        results_count = db.query(EmissionResult).filter(EmissionResult.session_id == actual_session_id).count()
        
        print(f"Relational records persisted:")
        print(f" - ProcessActivity rows: {activities_count}")
        print(f" - DataRecord rows: {records_count}")
        print(f" - ProxyAssumption rows: {assumptions_count}")
        print(f" - EmissionResult rows: {results_count}")
        
        assert activities_count >= 3, f"Expected >= 3 ProcessActivity rows, got {activities_count}"
        assert records_count >= 3, f"Expected >= 3 DataRecord rows, got {records_count}"
        assert results_count >= 3, f"Expected >= 3 EmissionResult rows, got {results_count}"
        print("PASS: Neon PostgreSQL relational models are fully populated without schema drift!")
    finally:
        db.close()

    print("\n=== ALL E2E VERIFICATION CHECKS PASSED SUCCESSFULLY! ===")

if __name__ == "__main__":
    test_full_resolution_and_calculation()
