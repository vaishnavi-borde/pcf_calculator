from sqlalchemy import Column, Integer, String, Float, Boolean, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector
from .database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, index=True) # Firebase UID
    email = Column(String, unique=True, index=True)
    role = Column(String, default="user") # 'user' or 'admin'
    
    sessions = relationship("CalculationSession", back_populates="user")
    conversations = relationship("Conversation", back_populates="user")

class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(String, primary_key=True, index=True) # UUID
    user_id = Column(String, ForeignKey("users.id"))
    title = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    user = relationship("User", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at")
    session = relationship("CalculationSession", back_populates="conversation", uselist=False, cascade="all, delete-orphan")

class Message(Base):
    __tablename__ = "messages"
    id = Column(String, primary_key=True, index=True) # UUID
    conversation_id = Column(String, ForeignKey("conversations.id"))
    role = Column(String) # 'user', 'assistant', 'system'
    content = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    conversation = relationship("Conversation", back_populates="messages")

class CalculationSession(Base):
    __tablename__ = "calculation_sessions"
    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"))
    product_name = Column(String, nullable=True)
    status = Column(String, default="IDENTIFY_PRODUCT") # Current state in LangGraph
    current_state_json = Column(String, nullable=True) # Full LangGraph state persistence
    conversation_id = Column(String, ForeignKey("conversations.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", back_populates="sessions")
    conversation = relationship("Conversation", back_populates="session")
    functional_unit = relationship("FunctionalUnit", back_populates="session", uselist=False, cascade="all, delete-orphan")
    system_boundary = relationship("SystemBoundary", back_populates="session", uselist=False, cascade="all, delete-orphan")
    lifecycle_stages = relationship("LifecycleStage", back_populates="session", order_by="LifecycleStage.order_index", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="session", cascade="all, delete-orphan")

class FunctionalUnit(Base):
    __tablename__ = "functional_units"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("calculation_sessions.id"))
    unit = Column(String) # e.g., "1 T-shirt", "1 kg"
    quantity = Column(Float, default=1.0)
    
    session = relationship("CalculationSession", back_populates="functional_unit")

class SystemBoundary(Base):
    __tablename__ = "system_boundaries"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("calculation_sessions.id"))
    scope = Column(String) # "Cradle-to-gate", etc.
    
    session = relationship("CalculationSession", back_populates="system_boundary")

class LifecycleStage(Base):
    __tablename__ = "lifecycle_stages"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("calculation_sessions.id"))
    name = Column(String) # "Cotton cultivation", "Ginning"
    order_index = Column(Integer)
    
    session = relationship("CalculationSession", back_populates="lifecycle_stages")
    activities = relationship("ProcessActivity", back_populates="stage", cascade="all, delete-orphan")

class EmissionFactor(Base):
    __tablename__ = "emission_factors"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String) # e.g., "Electricity grid mix"
    category = Column(String) # "Energy", "Material"
    activity_type = Column(String) # "electricity", "transport"
    value = Column(Float)
    unit = Column(String) # e.g., "kg CO2e / kWh"
    geography = Column(String, nullable=True)
    source = Column(String, nullable=True)
    dataset = Column(String, nullable=True)
    dataset_version = Column(String, nullable=True)
    publication_year = Column(Integer, nullable=True)
    validity_start = Column(DateTime, nullable=True)
    validity_end = Column(DateTime, nullable=True)
    methodology = Column(String, nullable=True)
    data_quality = Column(String, nullable=True) # A, B, C
    source_reference = Column(String, nullable=True)
    provenance = Column(String, nullable=True)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
class ProcessActivity(Base):
    __tablename__ = "process_activities"
    id = Column(Integer, primary_key=True, index=True)
    stage_id = Column(Integer, ForeignKey("lifecycle_stages.id"))
    name = Column(String)
    data_type = Column(String) # "Primary", "Secondary", "Proxy"
    quantity = Column(Float, nullable=True)
    unit = Column(String, nullable=True)
    provenance_notes = Column(String, nullable=True)
    proxy_factor_value = Column(Float, nullable=True)
    proxy_factor_unit = Column(String, nullable=True)
    assumptions = Column(String, nullable=True)
    
    # We optionally link to an emission factor used
    emission_factor_id = Column(Integer, ForeignKey("emission_factors.id"), nullable=True)
    
    stage = relationship("LifecycleStage", back_populates="activities")
    emission_factor = relationship("EmissionFactor")
    result = relationship("EmissionResult", back_populates="activity", uselist=False, cascade="all, delete-orphan")
    requirements = relationship("DataRequirement", back_populates="activity", cascade="all, delete-orphan")

class EmissionResult(Base):
    __tablename__ = "emission_results"
    id = Column(Integer, primary_key=True, index=True)
    activity_id = Column(Integer, ForeignKey("process_activities.id"))
    calculated_co2e = Column(Float)
    formula_used = Column(String)
    
    activity = relationship("ProcessActivity", back_populates="result")

class Report(Base):
    __tablename__ = "reports"
    id = Column(String, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("calculation_sessions.id"))
    total_co2e = Column(Float)
    report_data_json = Column(String) # Snapshotted JSON for fast retrieval
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    session = relationship("CalculationSession", back_populates="reports")

class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    id = Column(String, primary_key=True, index=True) # UUID
    title = Column(String)
    document_type = Column(String)
    source_organization = Column(String, nullable=True)
    source_reference = Column(String, nullable=True)
    dataset = Column(String, nullable=True)
    geography = Column(String, nullable=True)
    methodology = Column(String, nullable=True)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    versions = relationship("DocumentVersion", back_populates="document", cascade="all, delete-orphan")

class DocumentVersion(Base):
    __tablename__ = "document_versions"
    id = Column(String, primary_key=True, index=True) # UUID
    document_id = Column(String, ForeignKey("knowledge_documents.id"))
    version_number = Column(Integer)
    dataset_version = Column(String, nullable=True)
    publication_year = Column(Integer, nullable=True)
    content_hash = Column(String, index=True)
    ingestion_timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    document = relationship("KnowledgeDocument", back_populates="versions")
    chunks = relationship("DocumentChunk", back_populates="version", cascade="all, delete-orphan")

class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    id = Column(String, primary_key=True, index=True) # UUID
    version_id = Column(String, ForeignKey("document_versions.id"))
    page_number = Column(Integer, nullable=True)
    section_title = Column(String, nullable=True)
    text_content = Column(String)
    embedding = Column(Vector(768)) # Default size, will be configurable depending on the LLM
    embedding_model = Column(String)
    
    version = relationship("DocumentVersion", back_populates="chunks")

class DataRequirement(Base):
    __tablename__ = "data_requirements"
    id = Column(Integer, primary_key=True, index=True)
    activity_id = Column(Integer, ForeignKey("process_activities.id"))
    parameter_name = Column(String)
    description = Column(String, nullable=True)
    is_required = Column(Boolean, default=True)
    expected_type = Column(String) # e.g., "numeric", "boolean"
    canonical_unit = Column(String)
    quantity_basis = Column(String, nullable=True)
    validation_rules = Column(String, nullable=True) # JSON or string
    acquisition_status = Column(String, default="AWAITING_PRIMARY_DATA")
    
    activity = relationship("ProcessActivity", back_populates="requirements")
    records = relationship("DataRecord", back_populates="requirement", cascade="all, delete-orphan")

class DataRecord(Base):
    __tablename__ = "data_records"
    id = Column(Integer, primary_key=True, index=True)
    requirement_id = Column(Integer, ForeignKey("data_requirements.id"))
    source_classification = Column(String) # PRIMARY, SECONDARY, PROXY
    
    value = Column(Float, nullable=True)
    original_unit = Column(String, nullable=True)
    normalized_value = Column(Float, nullable=True)
    normalized_unit = Column(String, nullable=True)
    
    source = Column(String, nullable=True)
    geography = Column(String, nullable=True)
    reference_year = Column(Integer, nullable=True)
    functional_unit_basis = Column(String, nullable=True)
    
    validation_status = Column(String, nullable=True)
    quality_metadata = Column(String, nullable=True)
    provenance = Column(String, nullable=True)
    source_evidence_ref = Column(String, nullable=True)
    is_approved = Column(Boolean, default=False)
    
    emission_factor_id = Column(Integer, ForeignKey("emission_factors.id"), nullable=True)
    
    requirement = relationship("DataRequirement", back_populates="records")
    emission_factor = relationship("EmissionFactor")
    proxy_assumption = relationship("ProxyAssumption", back_populates="record", uselist=False, cascade="all, delete-orphan")
    validations = relationship("ValidationResult", back_populates="target_record", cascade="all, delete-orphan")

class ProxyAssumption(Base):
    __tablename__ = "proxy_assumptions"
    id = Column(Integer, primary_key=True, index=True)
    record_id = Column(Integer, ForeignKey("data_records.id"))
    
    estimation_method = Column(String)
    rationale = Column(String)
    uncertainty_confidence = Column(String, nullable=True)
    source_evidence = Column(String, nullable=True)
    model_metadata = Column(String, nullable=True)
    approval_status = Column(Boolean, default=False)
    
    record = relationship("DataRecord", back_populates="proxy_assumption")

class ValidationResult(Base):
    __tablename__ = "validation_results"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("calculation_sessions.id"))
    target_record_id = Column(Integer, ForeignKey("data_records.id"), nullable=True)
    
    check_identifier = Column(String)
    status = Column(String) # PASS, WARNING, FAIL
    explanation = Column(String)
    rule_reference = Column(String, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    session = relationship("CalculationSession")
    target_record = relationship("DataRecord", back_populates="validations")
