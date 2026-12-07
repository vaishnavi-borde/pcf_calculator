import traceback
import uuid
from app.db.database import SessionLocal
from app.db.crud import (
    ensure_user,
    create_conversation,
    get_conversation,
    update_conversation_title,
    save_message,
    save_calculation_session,
    get_calculation_session_by_conv,
    get_user_conversations
)

def run():
    db = SessionLocal()
    test_uid = "diag_user_" + str(uuid.uuid4())[:8]
    print("Step 1: ensure_user...")
    ensure_user(db, test_uid, f"{test_uid}@example.com")
    print("  ensure_user completed.")

    print("Step 2: create_conversation...")
    conv = create_conversation(db, test_uid, f"{test_uid}@example.com", "Diagnostic Conversation")
    print("  create_conversation completed, ID:", conv.id)

    print("Step 3: get_conversation...")
    fetched_conv = get_conversation(db, conv.id)
    print("  get_conversation completed, title:", fetched_conv.title)

    print("Step 4: save_message user...")
    msg1 = save_message(db, conv.id, "user", "What is the carbon footprint of steel?")
    print("  save_message user completed, ID:", msg1.id)

    print("Step 5: save_message assistant...")
    msg2 = save_message(db, conv.id, "assistant", "Steel emissions depend on blast furnace vs electric arc.")
    print("  save_message assistant completed, ID:", msg2.id)

    print("Step 6: save_calculation_session...")
    sess_id = str(uuid.uuid4())
    sess = save_calculation_session(db, sess_id, conv.id, '{"status": "IDENTIFY_PRODUCT"}', "IDENTIFY_PRODUCT", "Steel Rod")
    print("  save_calculation_session completed, ID:", sess.id)

    print("Step 7: get_calculation_session_by_conv by conv.id...")
    s_by_conv = get_calculation_session_by_conv(db, conv.id)
    print("  get_calculation_session_by_conv by conv.id:", s_by_conv is not None)

    print("Step 8: get_calculation_session_by_conv by sess_id...")
    s_by_id = get_calculation_session_by_conv(db, sess_id)
    print("  get_calculation_session_by_conv by sess_id:", s_by_id is not None)

    print("Step 9: get_user_conversations...")
    user_convs = get_user_conversations(db, test_uid)
    print("  get_user_conversations count:", len(user_convs))

    print("Step 10: update_conversation_title...")
    update_conversation_title(db, conv.id, "Updated Diagnostic Title")
    print("  update_conversation_title completed.")

    print("\nALL 10 CRUD OPERATIONS COMPLETED SUCCESSFULLY!")

if __name__ == "__main__":
    run()
