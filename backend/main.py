from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="PCF Sustainability Expert AI", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health_check():
    return {"status": "ok", "message": "PCF AI Agent Backend is running."}

from pydantic import BaseModel
from typing import Dict, Any
import uuid

# In a real app, this state would be fetched from/saved to a DB
sessions_db: Dict[str, dict] = {}

class ChatPayload(BaseModel):
    message: str
    session_id: str | None = None
    functional_unit: str | None = None
    system_boundary: str | None = None
    process_flow_confirmed: bool | None = None
    has_primary_data: bool | None = None

@app.post("/api/chat")
async def chat_endpoint(payload: ChatPayload):
    session_id = payload.session_id or str(uuid.uuid4())
    
    # Initialize or retrieve state
    if session_id not in sessions_db:
        from langchain_core.messages import HumanMessage
        sessions_db[session_id] = {
            "messages": [],
            "current_agent": "Supervisor",
            "industry": "",
            "functional_unit": "",
            "system_boundary": "",
            "process_flow": [],
            "primary_data": {},
            "validation_status": "",
            "pcf_result": 0.0,
            "data_quality_flags": {}
        }
        
    state = sessions_db[session_id]
    
    # Update state if frontend passed selections
    if payload.functional_unit:
        state["functional_unit"] = payload.functional_unit
    if payload.system_boundary:
        state["system_boundary"] = payload.system_boundary
    if payload.process_flow_confirmed:
        # User confirmed the generated process flow, it is now part of state
        pass 
    if payload.has_primary_data is not None:
        if payload.has_primary_data:
            state["data_collection_step"] = "collecting_primary"
        else:
            state["data_collection_step"] = "ask_secondary"
    
    # Lazy import to avoid circular dependencies if any
    from agents.supervisor import app_graph
    from langchain_core.messages import HumanMessage
    
    # Only add the message to history if it's not a background selection update
    if payload.message.strip():
        state["messages"].append(HumanMessage(content=payload.message))
    
    # Invoke LangGraph
    # In production, we'd use .astream() or .invoke(state) and update DB
    try:
        new_state = app_graph.invoke(state)
        sessions_db[session_id] = new_state
        
        # Get latest AI message
        ai_message = new_state["messages"][-1].content
        return {
            "session_id": session_id,
            "message": ai_message,
            "state_snapshot": {
                "industry": new_state.get("industry"),
                "process_flow": new_state.get("process_flow"),
                "pcf_result": new_state.get("pcf_result")
            }
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e)}

@app.post("/api/admin/upload")
async def upload_document():
    # Placeholder for the OCR & Chunking pipeline
    return {"status": "Processing Document via OCR and injecting into ChromaDB Knowledge Graph..."}
