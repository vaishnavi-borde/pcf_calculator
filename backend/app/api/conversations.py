from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from datetime import datetime

from app.db.database import get_db
from app.db.crud import (
    get_user_conversations,
    get_conversation,
    delete_conversation,
    DatabaseConfigurationError,
)
from app.api.workflow import WorkflowResponse
from app.core.security import get_current_user

router = APIRouter()

class ConversationResponse(BaseModel):
    id: str
    title: str
    updated_at: Optional[datetime] = None
    
class ConversationDetailResponse(BaseModel):
    conversation_id: str
    messages: List[Dict[str, str]]
    state: Optional[WorkflowResponse] = None

@router.get("/", response_model=List[ConversationResponse])
def list_conversations(current_user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    user_id = current_user.get("uid")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    try:
        convs = get_user_conversations(db, user_id)
        return [{"id": c.id, "title": c.title, "updated_at": c.updated_at} for c in convs]
    except DatabaseConfigurationError as e:
        raise HTTPException(status_code=501, detail=str(e))

@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation_detail(conversation_id: str, current_user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    user_id = current_user.get("uid")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    try:
        conv = get_conversation(db, conversation_id)
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
            
        if conv.user_id != user_id:
            raise HTTPException(status_code=403, detail="Not authorized")
            
        messages = [{"role": m.role, "content": m.content} for m in conv.messages]
        
        state_response = None
        if conv.session and conv.session.current_state_json:
            import json
            state_data = json.loads(conv.session.current_state_json)
            # Make sure to format it as WorkflowResponse with conv.id and full state
            state_response = WorkflowResponse(
                session_id=conv.id,
                status=state_data.get("status", "IDENTIFY_PRODUCT"),
                product_name=state_data.get("product_name"),
                functional_unit=state_data.get("functional_unit"),
                system_boundary=state_data.get("system_boundary"),
                lifecycle_stages=state_data.get("lifecycle_stages", []),
                lifecycle_plan=state_data.get("lifecycle_plan"),
                product_classification=state_data.get("product_classification"),
                errors=state_data.get("errors", []),
                total_co2e=state_data.get("total_co2e"),
                report_data=state_data.get("report_data"),
                messages=[], # Exclude messages from state response, we return them separately
                primary_data=state_data.get("primary_data"),
                secondary_factors=state_data.get("secondary_factors"),
                activity_summary=state_data.get("activity_summary"),
                data_source_mode=state_data.get("data_source_mode")
            )
            
        return {
            "conversation_id": conv.id,
            "messages": messages,
            "state": state_response
        }
    except DatabaseConfigurationError as e:
        raise HTTPException(status_code=501, detail=str(e))

class DeleteConversationResponse(BaseModel):
    status: str
    conversation_id: str

@router.delete("/{conversation_id}", response_model=DeleteConversationResponse)
def remove_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_id = current_user.get("uid")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    try:
        outcome = delete_conversation(db, conversation_id, user_id)
        if outcome == "not_found":
            raise HTTPException(status_code=404, detail="Conversation not found")
        if outcome == "forbidden":
            raise HTTPException(status_code=403, detail="Not authorized")
        return {"status": "deleted", "conversation_id": conversation_id}
    except DatabaseConfigurationError as e:
        raise HTTPException(status_code=501, detail=str(e))
