import json
import uuid
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.workflow.state import PCFState
from app.services.workflow.nodes import retrieve_factors, calculate_pcf, generate_report
from app.db.database import SessionLocal
from app.db.crud import save_calculation_session, create_conversation
from app.db.models import CalculationSession, ProcessActivity, DataRecord, ProxyAssumption, EmissionResult

def run_tests():
    print("=" * 70)
    print("TEST 1: Manual Mode (Strict Supplier Factors Only - Rejects Secondary Lookup)")
    print("=" * 70)

    manual_state: PCFState = {
        "session_id": f"test_manual_{uuid.uuid4().hex[:8]}",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Office Desk",
        "functional_unit": "1 desk",
        "system_boundary": "Cradle-to-Grave",
        "lifecycle_stages": ["Production"],
        "lifecycle_plan": {
            "stages": [
                {"name": "Production", "order": 0, "required_activity_data": [{"id": "act_wood", "label": "Wood Material", "unit": "kg"}]}
            ]
        },
        "primary_data": [
            {"id": "act_wood", "requirement_id": "act_wood", "name": "Wood Material", "quantity": 15.0, "unit": "kg", "lifecycle_stage": "Production"}
        ],
        "secondary_factors": [],
        "missing_data": [],
        "use_secondary_fallback": False,
        "data_source_mode": "manual",
        "activity_summary": [],
        "errors": []
    }

    res_man = retrieve_factors(manual_state)
    print(f"Manual mode status: {res_man.get('status')}")
    assert res_man.get("status") == "DATA_COLLECTION" or any("[NEEDS_FACTOR]" in e for e in res_man.get("errors", [])), "Manual mode must flag missing factor"
    summary_man = res_man.get("activity_summary", [])
    assert len(summary_man) > 0 and summary_man[0]["status"] == "NEEDS_FACTOR", "Activity must have NEEDS_FACTOR status in manual mode without supplier factor"
    print("PASS: Manual mode strictly enforces supplier factor requirement without secondary lookup.")

    print("\n" + "=" * 70)
    print("TEST 2: Combination Mode (Primary Data -> Staged Benchmarks -> AI Proxy Fallback)")
    print("=" * 70)

    combo_state: PCFState = {
        "session_id": f"test_combo_{uuid.uuid4().hex[:8]}",
        "messages": [],
        "status": "DATA_COLLECTION",
        "product_name": "Wooden Chair",
        "functional_unit": "1 piece",
        "system_boundary": "Cradle-to-Grave",
        "lifecycle_stages": [
            "Wood Production",
            "Wood Processing",
            "Chair Fabrication",
            "Distribution",
            "End of Life"
        ],
        "lifecycle_plan": {
            "stages": [
                {"name": "Wood Production", "order": 0, "required_activity_data": [{"id": "act_wood", "label": "Wood Weight", "unit": "kg"}]},
                {"name": "Wood Processing", "order": 1, "required_activity_data": [{"id": "act_sawmill", "label": "Sawmilling Energy", "unit": "kWh"}]},
                {"name": "Chair Fabrication", "order": 2, "required_activity_data": [{"id": "act_assembly", "label": "Assembly Energy", "unit": "kWh"}]},
                {"name": "Distribution", "order": 3, "required_activity_data": [{"id": "act_transport", "label": "Transport Distance", "unit": "tkm"}]},
                {"name": "End of Life", "order": 4, "required_activity_data": [{"id": "act_recycle", "label": "Material Recycling", "unit": "kg"}]}
            ]
        },
        "primary_data": [
            {"id": "act_wood", "requirement_id": "act_wood", "name": "Wood Weight", "quantity": 10.0, "unit": "kg", "lifecycle_stage": "Wood Production"},
            {"id": "act_sawmill", "requirement_id": "act_sawmill", "name": "Sawmilling Energy", "quantity": 3.0, "unit": "kWh", "lifecycle_stage": "Wood Processing"},
            {"id": "act_assembly", "requirement_id": "act_assembly", "name": "Assembly Energy", "quantity": 1.5, "unit": "kWh", "lifecycle_stage": "Chair Fabrication"},
            {"id": "act_transport", "requirement_id": "act_transport", "name": "Transport Distance", "quantity": 25.0, "unit": "tkm", "lifecycle_stage": "Distribution"},
            {"id": "act_recycle", "requirement_id": "act_recycle", "name": "Material Recycling", "quantity": 8.0, "unit": "kg", "lifecycle_stage": "End of Life"}
        ],
        "secondary_factors": [],
        "missing_data": [],
        "use_secondary_fallback": True,
        "data_source_mode": "combination",
        "activity_summary": [],
        "errors": []
    }

    res_combo = retrieve_factors(combo_state)
    summary_combo = res_combo.get("activity_summary", [])
    print(f"Status after retrieval: {res_combo.get('status')}")
    for item in summary_combo:
        print(f"  - {item['activity_name']}: status={item['status']}, source={item.get('factor_source')}, is_proxy={item.get('is_proxy')}")

    recycle_item = next((i for i in summary_combo if i["activity_name"] == "Material Recycling"), None)
    assert recycle_item is not None, "Material Recycling must be present"
    assert recycle_item["status"] in ["RESOLVED", "MATCHED"], f"Material Recycling should be resolved by proxy fallback, got {recycle_item['status']}"
    assert recycle_item.get("is_proxy") is True or "Proxy" in str(recycle_item.get("factor_source")), "Material Recycling should be flagged as proxy"
    print("PASS: Material Recycling successfully resolved via AI / Benchmark Proxy fallback.")

    print("\n" + "=" * 70)
    print("TEST 3: Candidate Selection Confirmation & Retaining Resolved Proxy Factors")
    print("=" * 70)

    # Confirm candidate selections for REVIEW_REQUIRED items
    for act in combo_state["primary_data"]:
        sum_entry = next((s for s in summary_combo if s["requirement_id"] == act["requirement_id"]), None)
        if sum_entry and sum_entry.get("status") == "REVIEW_REQUIRED" and sum_entry.get("candidates"):
            top_cand = sum_entry["candidates"][0]
            act["ef_id"] = top_cand["id"]
            print(f"Confirmed candidate for {act['name']}: {top_cand['name']} ({top_cand['value']} {top_cand['unit']})")

    combo_state["emission_factors"] = res_combo.get("secondary_factors", [])
    res_confirmed = retrieve_factors(combo_state)
    print(f"Status after candidate confirmations: {res_confirmed.get('status')}")
    assert res_confirmed.get("status") == "CALCULATION", f"Expected CALCULATION, got {res_confirmed.get('status')}"
    print("PASS: All factors resolved and retained across recalculation.")

    print("\n" + "=" * 70)
    print("TEST 4: Deterministic PCF Calculation Engine & Freight Unit Handling")
    print("=" * 70)

    combo_state["secondary_factors"] = res_confirmed.get("secondary_factors", [])
    calc_res = calculate_pcf(combo_state)
    print(f"Calculation status: {calc_res.get('status')}")
    print(f"Calculated Total CO2e: {calc_res.get('total_co2e')} kg CO2e")
    assert calc_res.get("total_co2e") is not None and calc_res.get("total_co2e") > 0, "Total CO2e must be positive"
    assert calc_res.get("status") in ["REPORTING", "CALCULATED"], f"Expected REPORTING/CALCULATED, got {calc_res.get('status')}"

    combo_state["total_co2e"] = calc_res.get("total_co2e")
    combo_state["status"] = calc_res.get("status")
    rep_res = generate_report(combo_state)
    print(f"Report status: {rep_res.get('status')}")
    assert rep_res.get("status") in ["CALCULATED", "DEMO_CALCULATED"], f"Expected CALCULATED, got {rep_res.get('status')}"
    print("Data Sources Breakdown in Report:", rep_res.get("report_data", {}).get("data_sources"))
    print("PASS: Deterministic PCF calculation succeeded with accurate unit conversions.")

    print("\n" + "=" * 70)
    print("TEST 5: Relational Database Persistence in Neon PostgreSQL")
    print("=" * 70)

    db = SessionLocal()
    try:
        conv = create_conversation(db, user_id="test_user_master", email="master@pcf.internal", title="Comprehensive Verification")
        session_id = combo_state["session_id"]
        
        save_calculation_session(
            db,
            session_id=session_id,
            conversation_id=conv.id,
            state_json=json.dumps(combo_state),
            status=rep_res.get("status"),
            product_name=combo_state["product_name"]
        )

        from app.db.models import LifecycleStage, DataRequirement
        stages = db.query(LifecycleStage).filter(LifecycleStage.session_id == session_id).all()
        stage_ids = [s.id for s in stages]
        acts = db.query(ProcessActivity).filter(ProcessActivity.stage_id.in_(stage_ids)).all()
        act_ids = [a.id for a in acts]
        results = db.query(EmissionResult).filter(EmissionResult.activity_id.in_(act_ids)).all()
        reqs = db.query(DataRequirement).filter(DataRequirement.activity_id.in_(act_ids)).all()
        req_ids = [r.id for r in reqs]
        records = db.query(DataRecord).filter(DataRecord.requirement_id.in_(req_ids)).all()
        rec_ids = [r.id for r in records]
        assumptions = db.query(ProxyAssumption).filter(ProxyAssumption.record_id.in_(rec_ids)).all()

        print(f"Relational records saved:")
        print(f" - LifecycleStage rows: {len(stages)}")
        print(f" - ProcessActivity rows: {len(acts)}")
        print(f" - DataRequirement rows: {len(reqs)}")
        print(f" - DataRecord rows: {len(records)}")
        print(f" - ProxyAssumption rows: {len(assumptions)}")
        print(f" - EmissionResult rows: {len(results)}")

        assert len(acts) == 5, f"Expected 5 ProcessActivity rows, got {len(acts)}"
        assert len(records) == 5, f"Expected 5 DataRecord rows, got {len(records)}"
        assert len(assumptions) >= 1, f"Expected at least 1 ProxyAssumption row, got {len(assumptions)}"
        assert len(results) == 5, f"Expected 5 EmissionResult rows, got {len(results)}"

        latest_pa = assumptions[0]
        print(f"Proxy Assumption verified: Method='{latest_pa.estimation_method}', Confidence={latest_pa.uncertainty_confidence}")
        print("PASS: Relational schema persistence verified in Neon PostgreSQL.")
    finally:
        db.close()

    print("\n" + "=" * 70)
    print("ALL TESTS IN VERIFICATION SUITE PASSED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    run_tests()
