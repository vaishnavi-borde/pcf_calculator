import json
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, AIMessage

# We use the Gemini model to parse the user's intent and generate dynamic options
def analyze_intent_and_generate_options(user_message: str):
    prompt = f"""
    The user wants to calculate the Product Carbon Footprint (PCF).
    User Message: "{user_message}"
    
    Extract the product or industry they are asking about.
    Then, suggest 2 or 3 common Functional Units for this product.
    
    Respond STRICTLY in JSON format:
    {{
        "industry": "extracted product or industry",
        "functional_units": ["unit 1", "unit 2", "Other"]
    }}
    """
    
    try:
        llm = ChatGoogleGenerativeAI(model="gemini-2.5-pro")
        response = llm.invoke([HumanMessage(content=prompt)])
        # Clean up JSON if there are markdown blocks
        content = response.content.strip()
        if content.startswith("```json"):
            content = content.replace("```json", "").replace("```", "").strip()
            
        data = json.loads(content)
        return data.get("industry", ""), data.get("functional_units", ["1 kg", "1 unit", "Other"])
    except Exception as e:
        return "Unknown", ["1 kg", "1 unit", "Other"]

def pcf_expert_logic(state: dict) -> dict:
    messages = state.get("messages", [])
    if not messages:
        return {"messages": [AIMessage(content="How can I help you?")]}
        
    last_user_message = next((m.content for m in reversed(messages) if isinstance(m, HumanMessage)), "")
    
    if not state.get("industry"):
        industry, units = analyze_intent_and_generate_options(last_user_message)
        
        # We format a special JSON response that the frontend can parse to render options
        interactive_payload = {
            "text": f"I've identified this as a {industry} product. Before calculating the PCF, I need to establish the functional unit and system boundary.",
            "options": {
                "functional_unit": units,
                "boundary": ["Cradle-to-gate", "Cradle-to-customer", "Cradle-to-grave"]
            },
            "requires_selection": True
        }
        
        return {
            "industry": industry,
            "messages": [AIMessage(content=json.dumps(interactive_payload))]
        }
    
    return {"messages": [AIMessage(content="I am the PCF Expert. Let's proceed.")]}
