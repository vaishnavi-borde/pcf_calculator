import json
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, AIMessage

def generate_dynamic_flow(industry: str):
    prompt = f"""
    The user is calculating the PCF for a product in the {industry} industry.
    Generate a high-level manufacturing process flow consisting of exactly 5 to 7 sequential steps.
    
    Respond strictly in JSON format:
    {{
        "process_flow": ["step 1", "step 2", "step 3", "step 4", "step 5"]
    }}
    """
    
    try:
        llm = ChatGoogleGenerativeAI(model="gemini-2.5-pro")
        response = llm.invoke([HumanMessage(content=prompt)])
        content = response.content.strip()
        if content.startswith("```json"):
            content = content.replace("```json", "").replace("```", "").strip()
            
        data = json.loads(content)
        return data.get("process_flow", ["Raw Material Extraction", "Manufacturing", "Assembly", "Packaging", "Distribution"])
    except Exception as e:
        return ["Raw Material Extraction", "Manufacturing", "Assembly", "Packaging", "Distribution"]

def process_agent_logic(state: dict) -> dict:
    industry = state.get("industry", "Unknown")
    
    # Generate the dynamic flow
    flow = generate_dynamic_flow(industry)
    
    # Format a special JSON response to tell the frontend to render the interactive flow editor
    interactive_payload = {
        "text": f"Here is the automatically generated process flow for {industry}. You can review and edit it.",
        "options": {
            "data_collection": {
                "type": "process_flow_edit",
                "flow": flow
            }
        },
        "requires_selection": True
    }
    
    return {
        "process_flow": flow,
        "messages": [AIMessage(content=json.dumps(interactive_payload))]
    }
