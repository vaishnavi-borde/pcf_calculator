import json
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import uuid
from sqlalchemy.orm import Session

from app.services.workflow.graph import create_pcf_workflow
from app.services.workflow.state import PCFState
from app.db.database import get_db
from app.db.crud import (
    create_conversation, 
    save_message, 
    save_calculation_session, 
    get_calculation_session_by_conv,
    update_conversation_title,
    DatabaseConfigurationError
)
from app.core.security import get_current_user

def generate_data_collection_message(final_state: Dict[str, Any]) -> str:
    product = final_state.get("product_name", "the product")
    plan = final_state.get("lifecycle_plan")
    
    if plan and "stages" in plan:
        requirements = []
        for stage in plan["stages"]:
            if stage.get("applicable", True):
                for req in stage.get("required_activity_data", []):
                    requirements.append(f"{req.get('label')} ({req.get('unit')})")
        if requirements:
            return f"I've identified the product as {product}. I need the following activity data to proceed:\n" + ", ".join(requirements)
            
    # Fallback if no detailed plan exists
    return f"I've identified the product as {product}. I need the following activity data to proceed:\n" + ", ".join(final_state.get("lifecycle_stages", []))

def generate_done_message(final_state: Dict[str, Any]) -> str:
    total_co2e = final_state.get("total_co2e")
    factors = final_state.get("secondary_factors", [])
    
    is_mock = any(factor.get("source_type") in ["TEST_MOCK", "DEMO"] or factor.get("factor_origin") == "DEMO" for factor in factors)
            
    status = final_state.get("status")
    report = final_state.get("report_data", {})
    calc_mode = report.get("calculation_mode") or ("PROVISIONAL" if status == "PROVISIONAL_PCF" else "VALIDATED")
    breakdown = report.get("data_sources", {})
    breakdown_text = "\nData sources: " + ", ".join([f"{k}: {v}" for k, v in breakdown.items()]) if breakdown else ""
    
    val_str = f"{total_co2e:.4f}" if isinstance(total_co2e, (int, float)) else str(total_co2e)
    
    if is_mock or status == "DEMO_CALCULATED":
        return f"DEMO_CALCULATION: {val_str} kg CO2e.{breakdown_text}\n\nDemo calculation using temporary test factors. Not a validated Product Carbon Footprint."
    elif status == "PROVISIONAL_PCF" or calc_mode == "PROVISIONAL":
        return f"Provisional PCF Calculation Complete.\nTotal Carbon Footprint: {val_str} kg CO2e.{breakdown_text}\n\nNotice: Calculation includes proxy benchmarks and/or AI-assisted proxy estimates. Does NOT constitute a verified ISO 14067 claim without third-party audit and primary supplier data."
    else:
        return f"Validated PCF Calculation Complete.\nTotal Carbon Footprint: {val_str} kg CO2e.{breakdown_text}\n\nConformity: Calculated strictly in compliance with ISO 14067 and GHG Protocol Product Standard using verified primary quantities and authoritative benchmark factors."

def format_activity_resolution_message(final_state: Dict[str, Any]) -> str:
    summary = final_state.get("activity_summary", [])
    status = final_state.get("status")
    
    if not summary:
        errs = final_state.get("errors", [])
        if status == "REVIEW_REQUIRED":
            return "Clarification required for some activity emission factors:\n" + "\n".join(f"- {e}" for e in errs)
        elif status == "NEEDS_FACTOR":
            return "Missing or unresolved emission factors prevent validated PCF calculation:\n" + "\n".join(f"- {e}" for e in errs)
        return "Status: " + str(status)

    rows = []
    rows.append("| Lifecycle Stage | Activity | Quantity & Unit | Primary Data Accepted | Factor Status | Factor Source / Candidate | Action / Clarification Needed |")
    rows.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
    
    for item in summary:
        stage = item.get("lifecycle_stage") or "-"
        act = item.get("activity_name") or "-"
        qty_str = f"{item.get('quantity')} {item.get('unit')}" if item.get('quantity') is not None else f"Missing ({item.get('unit')})"
        primary_acc = "Yes" if item.get("primary_quantity_accepted") else ("Missing" if item.get("quantity") is None else "No")
        f_status = item.get("factor_status") or item.get("status") or "-"
        f_source = item.get("factor_source") or "-"
        if f_source == "NONE":
            f_source = "Unresolved (Factor Required)"
        action = item.get("action_needed") or item.get("reason") or "None"
        rows.append(f"| {stage} | {act} | {qty_str} | {primary_acc} | {f_status} | {f_source} | {action} |")
        
    table_md = "\n".join(rows)
    
    header = "### Activity Data & Emission Factor Resolution Summary\n\n"
    if status == "REVIEW_REQUIRED":
        note = "\n\n**Next Steps:** Please confirm the required variants (e.g. virgin vs recycled material, vehicle transport mode) to proceed with calculation."
    elif status == "NEEDS_FACTOR":
        note = "\n\n**Next Steps:** One or more activities require a compatible emission factor. Please enter a primary supplier factor or select an approved proxy."
    else:
        note = ""
        
    return header + table_md + note

router = APIRouter()
app_graph = create_pcf_workflow()

class MessageInput(BaseModel):
    message: str

class ActivityDataInput(BaseModel):
    id: str
    name: str
    quantity: Optional[float] = None
    unit: str
    ef_id: Optional[str] = None
    stage_id: Optional[str] = None
    stage_name: Optional[str] = None
    lifecycle_stage: Optional[str] = None
    requirement_id: Optional[str] = None
    data_type: str = "PRIMARY"
    primary_ef_value: Optional[float] = None
    primary_ef_unit: Optional[str] = None
    direct_emissions: Optional[float] = None
    provenance: Optional[str] = None
    material_origin: Optional[str] = None
    transport_mode: Optional[str] = None
    product_form: Optional[str] = None
    geography: Optional[str] = None
    subregion: Optional[str] = None
    accounting_basis: Optional[str] = None
    vintage_year: Optional[int] = None

class WorkflowResponse(BaseModel):
    session_id: str
    status: str
    product_name: Optional[str] = None
    functional_unit: Optional[str] = None
    system_boundary: Optional[str] = None
    lifecycle_stages: List[str] = []
    lifecycle_plan: Optional[Dict[str, Any]] = None
    product_classification: Optional[Dict[str, Any]] = None
    errors: List[str] = []
    total_co2e: Optional[float] = None
    report_data: Optional[Dict[str, Any]] = None
    messages: List[Dict[str, Any]] = []
    primary_data: Optional[List[Dict[str, Any]]] = None
    secondary_factors: Optional[List[Dict[str, Any]]] = None
    activity_summary: Optional[List[Dict[str, Any]]] = None
    data_source_mode: Optional[str] = None

@router.post("/start", response_model=WorkflowResponse)
def start_workflow(input_data: MessageInput, current_user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    user_id = current_user.get("uid")
    email = current_user.get("email")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    try:
        conv = create_conversation(db, user_id, email=email, title="New Calculation")
        save_message(db, conv.id, "user", input_data.message)
        
        session_id = str(uuid.uuid4())
        
        initial_state = PCFState(
            session_id=session_id,
            messages=[{"role": "user", "content": input_data.message}],
            status="IDENTIFY_PRODUCT",
            product_name=None,
            functional_unit=None,
            system_boundary=None,
            original_product_input=input_data.message,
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
        
        final_state = app_graph.invoke(initial_state)
        
        if final_state["status"] == "ERROR":
            reply = "Error: " + ", ".join(final_state["errors"])
        elif final_state["status"] == "SET_BOUNDARY":
            reply = f"I've identified the product as {final_state['product_name']}. Please select the product type to establish the correct functional unit and system boundaries."
        elif final_state["status"] == "CLARIFICATION_REQUIRED":
            classification = final_state.get("product_classification", {})
            reply = classification.get("clarification_question", "I need more clarification on the product you want to analyze.")
        elif final_state["status"] == "DATA_COLLECTION":
            reply = generate_data_collection_message(final_state)
        elif final_state["status"] in ["DEMO_CALCULATED", "CALCULATED", "VALIDATED_PCF", "PROVISIONAL_PCF"]:
            reply = generate_done_message(final_state)
        elif final_state["status"] == "NEEDS_FACTOR":
            reply = "Secondary emission factor could not be matched for some activities. " + ", ".join(final_state.get("errors", []))
        elif final_state["status"] == "LIFECYCLE_REVIEW_REQUIRED":
            reply = "I was unable to automatically determine a valid lifecycle for this product based on its characteristics. " + ", ".join(final_state.get("errors", []))
        else:
            reply = "Status: " + final_state["status"]
            
        final_state["messages"].append({"role": "assistant", "content": reply})
        save_message(db, conv.id, "assistant", reply)
        
        save_calculation_session(
            db, 
            session_id, 
            conv.id, 
            json.dumps(final_state), 
            final_state["status"], 
            final_state.get("product_name")
        )
        
        if final_state.get("product_name"):
            update_conversation_title(db, conv.id, final_state["product_name"])
            
        # Override session_id with conversation_id for the UI to use as its main identifier
        final_state["session_id"] = conv.id
        return final_state
        
    except DatabaseConfigurationError as e:
        raise HTTPException(status_code=501, detail=str(e))
    except Exception as e:
        if 'conv' in locals() and conv:
            try:
                db.delete(conv)
                db.commit()
            except Exception:
                db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/clarify/{conversation_id}", response_model=WorkflowResponse)
def clarify_product(conversation_id: str, input_data: MessageInput, db: Session = Depends(get_db)):
    try:
        calc_session = get_calculation_session_by_conv(db, conversation_id)
        session_id_to_save = calc_session.id if calc_session else str(uuid.uuid4())
        
        if not calc_session or not calc_session.current_state_json:
            from app.db.crud import get_conversation
            conv = get_conversation(db, conversation_id)
            if not conv:
                raise HTTPException(status_code=404, detail="Session not found")
                
            state = {
                "session_id": session_id_to_save,
                "messages": [{"role": "user", "content": input_data.message}],
                "status": "IDENTIFY_PRODUCT",
                "product_name": None,
                "functional_unit": None,
                "system_boundary": None,
                "original_product_input": input_data.message,
                "clarification_history": [input_data.message],
                "lifecycle_stages": [],
                "primary_data": [],
                "secondary_factors": [],
                "missing_data": [],
                "total_co2e": None,
                "report_data": None,
                "use_secondary_fallback": False,
                "errors": []
            }
            save_message(db, conversation_id, "user", input_data.message)
        else:
            state = json.loads(calc_session.current_state_json)
            save_message(db, conversation_id, "user", input_data.message)
            state["messages"].append({"role": "user", "content": input_data.message})
            if "clarification_history" not in state:
                state["clarification_history"] = []
            state["clarification_history"].append(input_data.message)
            
        final_state = app_graph.invoke(state)
        
        if final_state["status"] == "ERROR":
            reply = "Error: " + ", ".join(final_state["errors"])
        elif final_state["status"] == "SET_BOUNDARY":
            reply = f"I've identified the product as {final_state['product_name']}. Please select the product type to establish the correct functional unit and system boundaries."
        elif final_state["status"] == "CLARIFICATION_REQUIRED":
            classification = final_state.get("product_classification", {})
            reply = classification.get("clarification_question", "I need more clarification on the product you want to analyze.")
        elif final_state["status"] == "DATA_COLLECTION":
            reply = generate_data_collection_message(final_state)
        elif final_state["status"] in ["DEMO_CALCULATED", "CALCULATED", "VALIDATED_PCF", "PROVISIONAL_PCF"]:
            reply = generate_done_message(final_state)
        elif final_state["status"] in ["REVIEW_REQUIRED", "NEEDS_FACTOR"]:
            reply = format_activity_resolution_message(final_state)
        elif final_state["status"] == "LIFECYCLE_REVIEW_REQUIRED":
            reply = "I was unable to automatically determine a valid lifecycle for this product based on its characteristics. " + ", ".join(final_state.get("errors", []))
        else:
            reply = "Status: " + final_state["status"]
            
        final_state["messages"].append({"role": "assistant", "content": reply})
        save_message(db, conversation_id, "assistant", reply)
        
        save_calculation_session(
            db, 
            session_id_to_save, 
            conversation_id, 
            json.dumps(final_state), 
            final_state["status"], 
            final_state.get("product_name")
        )
        final_state["session_id"] = conversation_id
        return final_state
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class ContinueInput(BaseModel):
    activities: List[ActivityDataInput]
    use_secondary_fallback: bool = True
    data_source_mode: Optional[str] = "combination" # "manual", "secondary", "combination"

@router.post("/continue/{conversation_id}", response_model=WorkflowResponse)
def continue_workflow(conversation_id: str, input_data: ContinueInput, db: Session = Depends(get_db)):
    try:
        calc_session = get_calculation_session_by_conv(db, conversation_id)
        if not calc_session or not calc_session.current_state_json:
            raise HTTPException(status_code=404, detail="Session not found")
            
        state = json.loads(calc_session.current_state_json)
        
        mode_str = input_data.data_source_mode or ("secondary" if input_data.use_secondary_fallback else "combination")
        user_msg = f"Provided activity data (Mode: {mode_str})."
        save_message(db, conversation_id, "user", user_msg)
        state["primary_data"] = [activity.model_dump() for activity in input_data.activities]
        state["use_secondary_fallback"] = input_data.use_secondary_fallback
        state["data_source_mode"] = mode_str
        state["errors"] = []
        state["status"] = "RETRIEVAL"
        state["messages"].append({"role": "user", "content": user_msg})
        
        final_state = app_graph.invoke(state)
        
        if final_state["status"] == "ERROR":
            reply = "Error: " + ", ".join(final_state["errors"])
        elif final_state["status"] == "SET_BOUNDARY":
            reply = f"I've identified the product as {final_state['product_name']}. Please select the product type to establish the correct functional unit and system boundaries."
        elif final_state["status"] == "DATA_COLLECTION":
            reply = generate_data_collection_message(final_state)
        elif final_state["status"] in ["DEMO_CALCULATED", "CALCULATED", "VALIDATED_PCF", "PROVISIONAL_PCF"]:
            reply = generate_done_message(final_state)
        elif final_state["status"] in ["REVIEW_REQUIRED", "NEEDS_FACTOR"]:
            reply = format_activity_resolution_message(final_state)
        elif final_state["status"] == "LIFECYCLE_REVIEW_REQUIRED":
            reply = "I was unable to automatically determine a valid lifecycle for this product based on its characteristics. " + ", ".join(final_state.get("errors", []))
        else:
            reply = "Status: " + final_state["status"]
            
        final_state["messages"].append({"role": "assistant", "content": reply})
        save_message(db, conversation_id, "assistant", reply)
        
        save_calculation_session(
            db, 
            calc_session.id, 
            conversation_id, 
            json.dumps(final_state), 
            final_state["status"], 
            final_state.get("product_name")
        )
        
        if final_state.get("product_name"):
            update_conversation_title(db, conversation_id, final_state["product_name"])
            
        final_state["session_id"] = conversation_id
        return final_state
        
    except DatabaseConfigurationError as e:
        raise HTTPException(status_code=501, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

class BoundaryInput(BaseModel):
    functional_unit: str
    system_boundary: str

@router.post("/set_boundary/{conversation_id}", response_model=WorkflowResponse)
def set_boundary_workflow(conversation_id: str, input_data: BoundaryInput, db: Session = Depends(get_db)):
    try:
        calc_session = get_calculation_session_by_conv(db, conversation_id)
        if not calc_session or not calc_session.current_state_json:
            raise HTTPException(status_code=404, detail="Session not found")
            
        state = json.loads(calc_session.current_state_json)
        
        state["functional_unit"] = input_data.functional_unit
        state["system_boundary"] = input_data.system_boundary
        state["status"] = "LIFECYCLE"
        
        user_msg = f"Boundary: {input_data.system_boundary} | FU: {input_data.functional_unit}"
        save_message(db, conversation_id, "user", user_msg)
        state["messages"].append({"role": "user", "content": user_msg})
        
        final_state = app_graph.invoke(state)
        
        if final_state["status"] == "ERROR":
            reply = "Error: " + ", ".join(final_state["errors"])
        elif final_state["status"] == "SET_BOUNDARY":
            reply = f"I've identified the product as {final_state['product_name']}. Please select the product type to establish the correct functional unit and system boundaries."
        elif final_state["status"] == "CLARIFICATION_REQUIRED":
            classification = final_state.get("product_classification", {})
            reply = classification.get("clarification_question", "I need more clarification on the product you want to analyze.")
        elif final_state["status"] == "DATA_COLLECTION":
            reply = generate_data_collection_message(final_state)
        elif final_state["status"] in ["DEMO_CALCULATED", "CALCULATED"]:
            reply = generate_done_message(final_state)
        elif final_state["status"] == "LIFECYCLE_REVIEW_REQUIRED":
            reply = "I was unable to automatically determine a valid lifecycle for this product based on its characteristics. " + ", ".join(final_state.get("errors", []))
        else:
            reply = "Status: " + final_state["status"]
            
        final_state["messages"].append({"role": "assistant", "content": reply})
        save_message(db, conversation_id, "assistant", reply)
        
        save_calculation_session(
            db, 
            calc_session.id, 
            conversation_id, 
            json.dumps(final_state), 
            final_state["status"], 
            final_state.get("product_name")
        )
        
        if final_state.get("product_name"):
            update_conversation_title(db, conversation_id, final_state["product_name"])
            
        final_state["session_id"] = conversation_id
        return final_state
        
    except DatabaseConfigurationError as e:
        raise HTTPException(status_code=501, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
