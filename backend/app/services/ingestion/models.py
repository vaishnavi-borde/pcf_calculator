from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal

class ProvenanceMetadata(BaseModel):
    source_dataset: str
    source_filename: str
    sheet_or_table: Optional[str] = None
    row_identifier: Optional[str] = None
    row_number: Optional[int] = None
    original_id: Optional[str] = None
    publisher: Optional[str] = None
    publication_version: Optional[str] = None
    extracted_at: Optional[str] = None

class NormalizedEmissionFactor(BaseModel):
    record_id: str
    name: str
    description: Optional[str] = None
    category: str
    activity_type: str  # e.g. "material", "electricity", "fuel", "transport", "waste", "process"
    physical_dimension: Optional[str] = None  # "mass", "energy", "distance", "volume", "transport_work", "item"
    
    # Normalized factor representation
    factor_value: Optional[float] = None
    factor_unit: str  # e.g. "kg CO2e / kg", "kg CO2e / kWh", "kg CO2e / km", "kg CO2e / L"
    gas_basis: str = "CO2e"  # "CO2e", "CO2", "CH4", "N2O", etc.
    numerator_unit: str = "kg CO2e"
    denominator_unit: str = "kg"
    
    # Original raw representation preserved
    original_value: Optional[float] = None
    original_unit: Optional[str] = None
    original_numerator: Optional[str] = None
    original_denominator: Optional[str] = None
    
    # Metadata and provenance
    source_dataset: str  # "UK_DEFRA", "US_EPA", "ADEME_BASE_CARBONE", "INDIA_CEA"
    publication_version: str
    vintage_year: Optional[int] = None
    geography: str  # "GB", "US", "FR", "IN", "GLO"
    geographic_scope: Optional[str] = None
    technology_scope: Optional[str] = None
    lifecycle_scope: Optional[str] = None  # "Cradle-to-Gate", "Combustion", "Scope 2", "Scope 3", "End-of-Life"
    provenance: ProvenanceMetadata
    
    # Quality & validation
    validation_status: Literal["VALIDATED", "REVIEW_REQUIRED", "REJECTED"] = "VALIDATED"
    validation_notes: List[str] = Field(default_factory=list)

class FactorCandidate(BaseModel):
    factor: NormalizedEmissionFactor
    match_score: float
    dimension_compatible: bool
    conversion_multiplier: float
    conversion_formula: str
    geographic_fit: str  # "EXACT", "REGIONAL", "GLOBAL", "PROXY"
    temporal_fit: str    # "CURRENT", "RECENT", "DATED"
    recommendation: Literal["PREFERRED", "ACCEPTABLE", "PROXY_REVIEW"]
    compatibility_reasons: List[str] = Field(default_factory=list)
    incompatibility_flags: List[str] = Field(default_factory=list)
    gas_basis_match: str = "EXACT"
    boundary_fit: str = "COMPATIBLE"
    raw_score: float = 0.0

class FactorMatchResult(BaseModel):
    status: Literal["MATCHED", "REVIEW_REQUIRED", "NEEDS_FACTOR"]
    requirement_id: str
    requirement_label: str
    requirement_unit: str
    selected_candidate: Optional[FactorCandidate] = None
    candidates: List[FactorCandidate] = Field(default_factory=list)
    rejection_reason: Optional[str] = None
    audit_explanation: Optional[str] = None

class StagingDatasetSummary(BaseModel):
    source_name: str
    source_file: str
    total_parsed: int
    validated_count: int
    review_required_count: int
    rejected_count: int
    categories: List[str]
    sample_records: List[Dict[str, Any]] = Field(default_factory=list)
    known_limitations: List[str] = Field(default_factory=list)
    issues_breakdown: Dict[str, int] = Field(default_factory=dict)
