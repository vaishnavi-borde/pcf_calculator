from sqlalchemy import create_engine, Column, Integer, String, Float, JSON, Text
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = "sqlite:///./pcf_knowledge.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class InteractionHistory(Base):
    __tablename__ = "interaction_history"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, index=True)
    user_question = Column(Text)
    retrieved_docs = Column(JSON)
    final_answer = Column(Text)
    user_rating = Column(Integer, nullable=True) # 1 for thumbs up, -1 for thumbs down

class CalculationMemory(Base):
    __tablename__ = "calculation_memory"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, index=True)
    context_key = Column(String, index=True) # e.g. "factory_location"
    context_value = Column(String)

Base.metadata.create_all(bind=engine)
