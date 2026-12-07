from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Literal

class ActivityDataRequirement(BaseModel):
    id: str
    label: str
    unit: str
    description: Optional[str] = None
    required: bool = True
    data_type: Literal["PRIMARY", "SECONDARY", "ESTIMATED", "MISSING"] = "MISSING"
    allowed_values: Optional[List[str]] = None
    activity_type: Optional[str] = None
    geography: Optional[str] = None
    lifecycle_boundary: Optional[str] = None
    accounting_basis: Optional[str] = None
    subregion: Optional[str] = None
    product_form: Optional[str] = None
    material_origin: Optional[str] = None
    vintage_year: Optional[int] = None

    @field_validator('unit')
    @classmethod
    def unit_must_be_valid(cls, v: str) -> str:
        invalid_units = ["unit", "units", "", "unknown"]
        if not v or v.lower().strip() in invalid_units:
            raise ValueError(f"Invalid placeholder physical unit: '{v}'. Must be a meaningful physical unit (e.g. kg, kWh, L).")
        return v

class LifecycleStage(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    order: int
    required_activity_data: List[ActivityDataRequirement] = Field(default_factory=list)
    optional_activity_data: List[ActivityDataRequirement] = Field(default_factory=list)
    applicable: bool = True
    data_source_preference: str = "primary_preferred"

class LifecyclePlan(BaseModel):
    product_name: str
    category: str
    functional_unit: str
    system_boundary: str
    stages: List[LifecycleStage]

class ProductClassification(BaseModel):
    product_name: str
    category: str
    subcategory: str
    material_profile: List[str]
    manufacturing_profile: Optional[List[str]] = Field(default_factory=list)
    use_profile: Optional[List[str]] = Field(default_factory=list)
    end_of_life_profile: Optional[List[str]] = Field(default_factory=list)
    product_type: str
    resolution: Literal["IDENTIFIED", "AMBIGUOUS", "UNKNOWN"] = "IDENTIFIED"
    clarification_question: Optional[str] = None
