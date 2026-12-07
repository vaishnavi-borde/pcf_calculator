import requests
import json

BASE = "http://127.0.0.1:8000/api/v1"
HEADERS = {
    "Content-Type": "application/json",
    "Authorization": "Bearer dev-test-token"
}

def run_live_test():
    print("=== 1. Starting Laptop Workflow ===")
    r = requests.post(f"{BASE}/workflow/start", json={"message": "Calculate PCF for Laptop"}, headers=HEADERS)
    print(f"Start status: {r.status_code}")
    if r.status_code != 200:
        print(f"Error starting workflow: {r.text}")
        return
    data = r.json()
    session_id = data.get("session_id")
    print(f"Session ID: {session_id}")
    print(f"Status: {data.get('status')}")

    print("\n=== 2. Setting Boundary ===")
    r = requests.post(f"{BASE}/workflow/set_boundary/{session_id}", json={
        "functional_unit": "1 laptop",
        "system_boundary": "Cradle-to-Grave"
    }, headers=HEADERS)
    print(f"Set boundary status: {r.status_code}")
    data = r.json()
    print(f"Status: {data.get('status')}")
    plan = data.get("lifecycle_plan") or {}
    stages = plan.get("stages", [])
    print(f"Plan stages count: {len(stages)}")
    for stg in stages:
        print(f" - Stage: {stg.get('name')}")
        for req in stg.get("required_activity_data", []):
            print(f"    * Req: {req.get('label')} ({req.get('unit')})")

    print("\n=== 3. Submitting Primary Activities in Combination Mode ===")
    activities_payload = [
        {"id": "act_wafer", "name": "Silicon Wafer", "quantity": 2.0, "unit": "kg", "lifecycle_stage": "Semiconductor Production"},
        {"id": "act_lithium", "name": "Lithium", "quantity": 5.0, "unit": "kg", "lifecycle_stage": "Battery Production"},
        {"id": "act_cleanroom", "name": "Cleanroom Energy", "quantity": 10.0, "unit": "kWh", "lifecycle_stage": "Semiconductor Production"},
        {"id": "act_assembly", "name": "Assembly Energy", "quantity": 15.0, "unit": "kWh", "lifecycle_stage": "Final Assembly"},
        {"id": "act_transport", "name": "Transport Distance", "quantity": 500.0, "unit": "km", "lifecycle_stage": "Distribution"},
        {"id": "act_electricity", "name": "Electricity Consumption", "quantity": 120.0, "unit": "kWh", "lifecycle_stage": "Use Phase"},
        {"id": "act_ewaste", "name": "E-Waste Recycling", "quantity": 3.0, "unit": "kg", "lifecycle_stage": "End of Life"}
    ]
    r = requests.post(f"{BASE}/workflow/continue/{session_id}", json={
        "data_source_mode": "combination",
        "use_secondary_fallback": True,
        "activities": activities_payload
    }, headers=HEADERS)
    print(f"Continue status: {r.status_code}")
    res = r.json()
    summary = res.get("activity_summary", [])
    print(f"\nActivity Summary ({len(summary)} items):")
    for s in summary:
        name = s.get("name")
        status = s.get("status")
        f_name = s.get("factor_name")
        origin = s.get("factor_origin")
        dataset = s.get("source_dataset")
        val = s.get("factor_value")
        print(f" - {name}: status={status}, val={val}, origin={origin}, dataset={dataset}, factor='{f_name}'")

    print(f"\nWorkflow Status: {res.get('status')}")
    print(f"Total CO2e: {res.get('total_co2e')}")
    report = res.get("report_data") or {}
    print(f"Calculation Mode: {report.get('calculation_mode')}")
    print(f"Is ISO Compliant: {report.get('is_iso_compliant')}")
    print(f"Stage Breakdown: {report.get('stage_breakdown')}")

    # Check safeguards
    for s in summary:
        if s.get("name") == "Silicon Wafer":
            f_name = (s.get("factor_name") or "").lower()
            assert not any(w in f_name for w in ["chocolate", "biscuit", "confectionery"]), f"Silicon Wafer matched confectionery: {f_name}"
            print("✓ Silicon Wafer correctly rejected chocolate/confectionery!")
        if s.get("name") == "E-Waste Recycling":
            f_name = (s.get("factor_name") or "").lower()
            assert "primary material production" not in f_name, f"E-Waste matched primary production: {f_name}"
            print("✓ E-Waste Recycling correctly rejected primary production!")

if __name__ == "__main__":
    run_live_test()
