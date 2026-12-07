import sys
from app.db.database import SessionLocal
from app.db.crud import create_conversation, save_message
from datetime import datetime

def test_crud():
    db = SessionLocal()
    try:
        # User id from earlier testing
        user_id = "test-user-123"
        conv = create_conversation(db, user_id, title="Test Migration Convo")
        print(f"Created conversation: {conv.id} / {conv.title}")
        
        msg = save_message(db, conv.id, "user", "Testing after production migration")
        print(f"Created message: {msg.id} / {msg.role}")
        
        print("SUCCESS")
    except Exception as e:
        print(f"FAILED: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    test_crud()
