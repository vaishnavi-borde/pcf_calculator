from typing import List, Dict, Any, Optional, TypedDict
from pydantic import BaseModel, Field

class PCFState(TypedDict):
    session_id: str
    messages: List[Dict[str, str]]
    status: str # IDENTIFY_PRODUCT, SET_BOUNDARY, DATA_COLLECTION, RETRIEVAL, CALCULATION, REPORTING
    
    product_name: Optional[str]
    functional_unit: Optional[str]
    system_boundary: Optional[str]
    
    original_product_input: Optional[str]
    clarification_history: List[str]
    
    lifecycle_stages: List[str] # Kept for backward compatibility
    product_classification: Optional[Dict[str, Any]]
    lifecycle_plan: Optional[Dict[str, Any]]
    
    primary_data: List[Dict[str, Any]]
    secondary_factors: List[Dict[str, Any]]
    missing_data: List[str]
    
    total_co2e: Optional[float]
    report_data: Optional[Dict[str, Any]]
    
    use_secondary_fallback: bool
    data_source_mode: Optional[str] # "manual", "secondary", "combination"
    activity_summary: Optional[List[Dict[str, Any]]]
    
    stage_totals: Optional[Dict[str, Any]]
    errors: List[str]

# Structured output schemas for the mock LLM
class ProductIdentification(BaseModel):
    product_name: str
    functional_unit: str
    system_boundary: str

class LifecycleGeneration(BaseModel):
    stages: List[str]

class DataGapAnalysis(BaseModel):
    missing_data: List[str]
    is_complete: bool
