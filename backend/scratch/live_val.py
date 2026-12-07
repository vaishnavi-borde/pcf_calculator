import urllib.request
import json

def test_match(payload, name):
    url = "http://127.0.0.1:8000/api/v1/factors/match"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req) as resp:
            status_code = resp.getcode()
            body = json.loads(resp.read().decode("utf-8"))
            print(f"=== {name} (HTTP {status_code}) ===")
            print(f"Status: {body.get('status')}")
            candidate = body.get("selected_candidate")
            if candidate:
                f = candidate.get("factor", {})
                print(f"Selected Candidate ID: {f.get('record_id')}")
                print(f"Selected Candidate Name: {f.get('name')}")
                print(f"Factor Value: {f.get('factor_value')} {f.get('factor_unit')}")
                print(f"Gas Basis Match: {candidate.get('gas_basis_match')}")
                print(f"Match Score: {candidate.get('match_score')}")
                print(f"Geographic Fit: {candidate.get('geographic_fit')}")
                print(f"Temporal Fit: {candidate.get('temporal_fit')}")
                print(f"Recommendation: {candidate.get('recommendation')}")
                print(f"Incompatibility Flags: {candidate.get('incompatibility_flags')}")
                print(f"Compatibility Reasons: {candidate.get('compatibility_reasons')}")
            else:
                print("Selected Candidate: None")
                print(f"Rejection Reason: {body.get('rejection_reason')}")
                cands = body.get("candidates", [])
                print(f"Top Candidate Count: {len(cands)}")
                for i, c in enumerate(cands[:4]):
                    cf = c.get("factor", {})
                    print(f"  [{i+1}] {cf.get('record_id')} (score={c.get('match_score')}, flags={c.get('incompatibility_flags')}): {cf.get('name')}")
            print()
    except Exception as e:
        print(f"Error in {name}: {e}")

if __name__ == "__main__":
    payload1 = {
        "label": "India grid electricity weighted average emission rate excluding imports",
        "unit": "kWh",
        "geography": "IN",
        "subregion": "",
        "lifecycle_boundary": "electricity generation",
        "accounting_basis": "CO2",
        "product_form": "",
        "material_origin": "",
        "vintage_year": 2025
    }
    test_match(payload1, "Case 1 - Explicit excluding imports (Test 4)")

    payload2 = {
        "label": "Indian grid electricity consumption",
        "unit": "kWh",
        "geography": "IN",
        "subregion": "",
        "lifecycle_boundary": "electricity generation",
        "accounting_basis": "CO2",
        "product_form": "",
        "material_origin": "",
        "vintage_year": 2025
    }
    test_match(payload2, "Case 2 - Unspecified CEA variant")

    payload3 = {
        "label": "India grid electricity weighted average emission rate including imports",
        "unit": "kWh",
        "geography": "IN",
        "subregion": "",
        "lifecycle_boundary": "electricity generation",
        "accounting_basis": "CO2",
        "product_form": "",
        "material_origin": "",
        "vintage_year": 2025
    }
    test_match(payload3, "Case 3 - Explicit including imports")

    payload4 = {
        "label": "India grid electricity weighted average emission rate including renewable energy (RES) excluding imports",
        "unit": "kWh",
        "geography": "IN",
        "subregion": "",
        "lifecycle_boundary": "electricity generation",
        "accounting_basis": "CO2",
        "product_form": "",
        "material_origin": "",
        "vintage_year": 2025
    }
    test_match(payload4, "Case 4 - Explicit RES inclusion and excluding imports")
