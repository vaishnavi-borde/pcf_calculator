import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.database import get_db
from app.db.models import (
    User,
    Conversation,
    Message,
    CalculationSession,
    FunctionalUnit,
    SystemBoundary,
    LifecycleStage,
    ProcessActivity,
    EmissionResult,
    Report,
    DataRequirement,
    DataRecord,
    ProxyAssumption,
    ValidationResult,
)
from app.core.security import get_current_user


@pytest.fixture
def sqlite_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    tables = [
        User.__table__,
        Conversation.__table__,
        Message.__table__,
        CalculationSession.__table__,
        FunctionalUnit.__table__,
        SystemBoundary.__table__,
        LifecycleStage.__table__,
        ProcessActivity.__table__,
        EmissionResult.__table__,
        Report.__table__,
        DataRequirement.__table__,
        DataRecord.__table__,
        ProxyAssumption.__table__,
        ValidationResult.__table__,
    ]
    for tbl in tables:
        tbl.create(bind=engine)

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def _seed_conversation(db, conv_id: str, owner_uid: str):
    user = db.query(User).filter(User.id == owner_uid).first()
    if not user:
        user = User(id=owner_uid, email=f"{owner_uid}@example.com", role="user")
        db.add(user)

    conv = Conversation(id=conv_id, user_id=owner_uid, title="Cotton T-Shirt")
    db.add(conv)
    db.flush()

    msg = Message(id=f"msg-{conv_id}", conversation_id=conv_id, role="user", content="Cotton T-Shirt")
    sess = CalculationSession(
        id=f"sess-{conv_id}",
        user_id=owner_uid,
        conversation_id=conv_id,
        product_name="Cotton T-Shirt",
        status="DATA_COLLECTION",
        current_state_json="{}",
    )
    db.add_all([msg, sess])
    db.flush()

    vr = ValidationResult(
        session_id=sess.id,
        check_identifier="domain_check",
        status="PASS",
        explanation="Valid",
    )
    db.add(vr)
    db.commit()


def test_delete_conversation_owner_success(sqlite_db):
    _seed_conversation(sqlite_db, "conv-owner-1", "uid-owner")

    app.dependency_overrides[get_db] = lambda: sqlite_db
    app.dependency_overrides[get_current_user] = lambda: {"uid": "uid-owner", "email": "uid-owner@example.com"}

    try:
        client = TestClient(app)
        res = client.delete("/api/v1/conversations/conv-owner-1")
        assert res.status_code == 200
        assert res.json() == {"status": "deleted", "conversation_id": "conv-owner-1"}

        assert sqlite_db.query(Conversation).filter(Conversation.id == "conv-owner-1").first() is None
        assert sqlite_db.query(Message).filter(Message.conversation_id == "conv-owner-1").first() is None
        assert sqlite_db.query(CalculationSession).filter(CalculationSession.conversation_id == "conv-owner-1").first() is None
        assert sqlite_db.query(ValidationResult).filter(ValidationResult.session_id == "sess-conv-owner-1").first() is None
    finally:
        app.dependency_overrides.clear()


def test_delete_conversation_forbidden_for_other_user(sqlite_db):
    _seed_conversation(sqlite_db, "conv-owner-2", "uid-owner")

    app.dependency_overrides[get_db] = lambda: sqlite_db
    app.dependency_overrides[get_current_user] = lambda: {"uid": "uid-attacker", "email": "other@example.com"}

    try:
        client = TestClient(app)
        res = client.delete("/api/v1/conversations/conv-owner-2")
        assert res.status_code == 403
        assert sqlite_db.query(Conversation).filter(Conversation.id == "conv-owner-2").first() is not None
    finally:
        app.dependency_overrides.clear()


def test_delete_conversation_not_found(sqlite_db):
    app.dependency_overrides[get_db] = lambda: sqlite_db
    app.dependency_overrides[get_current_user] = lambda: {"uid": "uid-owner", "email": "uid-owner@example.com"}

    try:
        client = TestClient(app)
        res = client.delete("/api/v1/conversations/does-not-exist")
        assert res.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_delete_conversation_requires_uid(sqlite_db):
    app.dependency_overrides[get_db] = lambda: sqlite_db
    app.dependency_overrides[get_current_user] = lambda: {}

    try:
        client = TestClient(app)
        res = client.delete("/api/v1/conversations/conv-any")
        assert res.status_code == 401
    finally:
        app.dependency_overrides.clear()
