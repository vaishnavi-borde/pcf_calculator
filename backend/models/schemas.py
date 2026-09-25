from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class ChatRequest(BaseModel):
    user_id: str
    session_id: str
    message: str

class ChatResponse(BaseModel):
    response: str
    sources: List[Dict[str, Any]] = []
    confidence_score: Optional[float] = None
    data_quality_flags: Optional[Dict[str, str]] = None
    process_flow: Optional[Dict[str, Any]] = None # For dynamic UI rendering

class PCFCalculationRequest(BaseModel):
    industry: str
    functional_unit: str
    system_boundary: str
    primary_data: Dict[str, float]

class ValidationResult(BaseModel):
    is_valid: bool
    anomalies: List[str] = []
    missing_data: List[str] = []
    suggested_corrections: Dict[str, str] = {}
