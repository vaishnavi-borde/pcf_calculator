import urllib.request
import json
import uuid

def test():
    print("--- 1. Testing Backend Direct Health ---")
    req = urllib.request.Request("http://127.0.0.1:8000/api/health")
    with urllib.request.urlopen(req) as resp:
        print("Backend health status:", resp.status)
        print("Backend health body:", resp.read().decode())

    print("\n--- 2. Testing Next.js Proxy Health ---")
    req = urllib.request.Request("http://localhost:3000/api/health")
    with urllib.request.urlopen(req) as resp:
        print("Proxy health status:", resp.status)
        print("Proxy health body:", resp.read().decode())

    print("\n--- 3. Testing Conversation List (GET /api/v1/conversations/) ---")
    req = urllib.request.Request("http://127.0.0.1:8000/api/v1/conversations/")
    try:
        with urllib.request.urlopen(req) as resp:
            print("Conversations list status:", resp.status)
            body = json.loads(resp.read().decode())
            print("Conversations count:", len(body))
    except urllib.error.HTTPError as e:
        print("Conversations list HTTPError:", e.code, e.read().decode())

    print("\n--- 4. Testing Workflow Start (POST /api/v1/workflow/start) ---")
    data = json.dumps({"message": "Wooden Chair"}).encode()
    req = urllib.request.Request("http://127.0.0.1:8000/api/v1/workflow/start", data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as resp:
            print("Workflow start status:", resp.status)
            res_body = json.loads(resp.read().decode())
            conv_id = res_body.get("session_id")
            print("Started workflow for session/conv_id:", conv_id)
            print("Workflow status:", res_body.get("status"))
            print("Product name:", res_body.get("product_name"))

            # Test conversation detail
            print("\n--- 5. Testing Conversation Detail (GET /api/v1/conversations/{id}) ---")
            req_det = urllib.request.Request(f"http://127.0.0.1:8000/api/v1/conversations/{conv_id}")
            with urllib.request.urlopen(req_det) as resp_det:
                print("Conversation detail status:", resp_det.status)
                det_body = json.loads(resp_det.read().decode())
                print("Detail messages count:", len(det_body.get("messages", [])))
                print("Detail state status:", det_body.get("state", {}).get("status"))

            # Test set_boundary
            print("\n--- 6. Testing Set Boundary (POST /api/v1/workflow/set_boundary/{id}) ---")
            bound_data = json.dumps({
                "functional_unit": "1 piece",
                "system_boundary": "Cradle-to-Grave"
            }).encode()
            req_b = urllib.request.Request(f"http://127.0.0.1:8000/api/v1/workflow/set_boundary/{conv_id}", data=bound_data, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req_b) as resp_b:
                print("Set boundary status:", resp_b.status)
                b_body = json.loads(resp_b.read().decode())
                print("Post-boundary status:", b_body.get("status"))
                stages = b_body.get("lifecycle_plan", {}).get("stages", [])
                print("Generated stages count:", len(stages))

    except urllib.error.HTTPError as e:
        print("Workflow start HTTPError:", e.code, e.read().decode())

if __name__ == "__main__":
    test()
