from datetime import datetime, timezone
from unittest.mock import AsyncMock

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.database.database import Base
from app.database.migrations import run_migrations
from app.database.models import AuditLog, TherapistConnection
from app.services.ai_service import ai_service
from app.services.memory_service import build_authorized_user_context
from tests.conftest import register_and_auth_headers


def register_therapist(
    client,
    email: str,
    full_name: str = "Dr. Meera Nair",
    qualifications: str = "M.Phil Clinical Psychology",
    specializations=None,
    description: str = "Evidence-informed CBT and anxiety counseling practitioner.",
    availability: str = "Mon-Fri 10am-5pm IST",
    phone_cc: str = "+91",
    phone_num: str = "9876543210",
    share_contact: bool = False,
):
    resp = client.post(
        "/api/auth/register",
        json={
            "role": "therapist",
            "full_name": full_name,
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "privacy_consent": True,
            "therapist_profile": {
                "qualifications": qualifications,
                "specializations": specializations or ["CBT", "Anxiety"],
                "professional_description": description,
                "availability": availability,
                "professional_phone_country_code": phone_cc if phone_num else None,
                "professional_phone_number": phone_num,
                "share_contact_number": share_contact,
            },
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, resp.json()["user"]


def test_emergency_contact_crud_validation_and_privacy(client, test_db, monkeypatch):
    headers_a, user_a = register_and_auth_headers(client, "ec_usera@example.com", "User A")
    headers_b, _ = register_and_auth_headers(client, "ec_userb@example.com", "User B")
    therapist_headers, _ = register_therapist(client, "ec_therapist@example.com")

    # Reject missing authorization confirmation
    bad_auth = client.post(
        "/api/emergency-contacts",
        headers=headers_a,
        json={
            "full_name": "Rohan Kumar",
            "relationship": "Parent",
            "country_code": "+91",
            "mobile_number": "9876543210",
            "authorization_confirmed": False,
        },
    )
    assert bad_auth.status_code == 422

    # Reject invalid phone number
    bad_phone = client.post(
        "/api/emergency-contacts",
        headers=headers_a,
        json={
            "full_name": "Rohan Kumar",
            "relationship": "Parent",
            "country_code": "+91",
            "mobile_number": "123",
            "authorization_confirmed": True,
        },
    )
    assert bad_phone.status_code == 422

    # Create valid emergency contact
    created = client.post(
        "/api/emergency-contacts",
        headers=headers_a,
        json={
            "full_name": "Rohan Kumar",
            "relationship": "Parent",
            "country_code": "+91",
            "mobile_number": "98765-43210",
            "alt_country_code": "+91",
            "alt_mobile_number": "9123456780",
            "authorization_confirmed": True,
            "is_primary": True,
        },
    )
    assert created.status_code == 201, created.text
    ec = created.json()
    assert ec["mobile_number"] == "9876543210"
    assert ec["dial_number"] == "+919876543210"
    assert ec["alt_dial_number"] == "+919123456780"
    contact_id = ec["id"]

    # List own contacts
    listed = client.get("/api/emergency-contacts", headers=headers_a)
    assert listed.status_code == 200
    assert len(listed.json()["contacts"]) == 1
    assert "never automatically calls" in listed.json()["privacy_notice"].lower()

    # Edit contact
    updated = client.put(
        f"/api/emergency-contacts/{contact_id}",
        headers=headers_a,
        json={
            "full_name": "Rohan K.",
            "relationship": "Guardian",
            "country_code": "+91",
            "mobile_number": "9988776655",
            "authorization_confirmed": True,
            "is_primary": True,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["relationship"] == "Guardian"
    assert updated.json()["dial_number"] == "+919988776655"

    # Isolation: User B and Therapist cannot see or modify User A's emergency contact
    assert client.get("/api/emergency-contacts", headers=headers_b).json()["contacts"] == []
    assert client.get("/api/emergency-contacts", headers=therapist_headers).json()["contacts"] == []
    assert (
        client.put(
            f"/api/emergency-contacts/{contact_id}",
            headers=headers_b,
            json={
                "full_name": "Hack",
                "relationship": "Other",
                "country_code": "+91",
                "mobile_number": "9988776655",
                "authorization_confirmed": True,
            },
        ).status_code
        == 404
    )
    assert client.delete(f"/api/emergency-contacts/{contact_id}", headers=therapist_headers).status_code == 404

    # AI context / chatbot never receives emergency contact details
    db = test_db()
    try:
        ai_ctx = build_authorized_user_context(db, user_a["id"])
        assert "emergency_contacts" not in ai_ctx
        assert "9988776655" not in str(ai_ctx)
        assert "Rohan" not in str(ai_ctx)
    finally:
        db.close()

    # Safety response still preserves helpline guidance and does not claim contact was notified
    mock_ollama = AsyncMock(return_value=("Normal", None))
    monkeypatch.setattr(ai_service, "_call_ollama", mock_ollama)
    crisis_resp = client.post(
        "/api/chat/message",
        headers=headers_a,
        json={"message": "I want to kill myself tonight"},
    )
    assert crisis_resp.status_code == 200
    msg_content = crisis_resp.json()["assistant_message"]["content"]
    assert "14416" in msg_content
    assert "Rohan" not in msg_content
    assert "9988776655" not in msg_content

    # Delete contact
    deleted = client.delete(f"/api/emergency-contacts/{contact_id}", headers=headers_a)
    assert deleted.status_code == 200
    assert client.get("/api/emergency-contacts", headers=headers_a).json()["contacts"] == []


def test_role_restrictions_and_therapist_contact_visibility(client):
    user_headers, user_info = register_and_auth_headers(client, "patient1@example.com", "Patient One")
    t_headers, t_info = register_therapist(
        client,
        "therapist1@example.com",
        "Dr. Ananya Rao",
        share_contact=False,
    )

    assert user_info["role"] == "user"
    assert t_info["role"] == "therapist"

    # User cannot access therapist portal endpoints
    assert client.get("/api/therapists/me/dashboard", headers=user_headers).status_code == 403
    assert client.get("/api/therapists/me/profile", headers=user_headers).status_code == 403
    assert client.get("/api/therapists/me/patients", headers=user_headers).status_code == 403

    # Therapist cannot request patient connections
    assert (
        client.post(
            "/api/therapists/connections/request",
            headers=t_headers,
            json={"therapist_id": t_info["id"]},
        ).status_code
        == 403
    )

    # Verification status starts as pending_verification (not hardcoded verified)
    t_prof = client.get("/api/therapists/me/profile", headers=t_headers)
    assert t_prof.status_code == 200
    assert t_prof.json()["verification_status"] == "pending_verification"

    # Private phone must NOT be exposed when share_contact_number is False
    directory = client.get("/api/therapists", headers=user_headers)
    assert directory.status_code == 200
    assert len(directory.json()) == 1
    assert directory.json()[0]["share_contact_number"] is False
    assert directory.json()[0]["professional_phone"] is None

    # Enable contact sharing -> phone now exposed for click-to-call
    upd = client.put(
        "/api/therapists/me/profile",
        headers=t_headers,
        json={
            "qualifications": "M.Phil Clinical Psychology",
            "specializations": ["CBT", "Stress"],
            "professional_description": "Licensed counseling support for adults.",
            "availability": "Mon-Fri 10am-5pm IST",
            "professional_phone_country_code": "+91",
            "professional_phone_number": "9876543210",
            "share_contact_number": True,
            "is_accepting_patients": True,
        },
    )
    assert upd.status_code == 200
    directory2 = client.get("/api/therapists", headers=user_headers)
    assert directory2.json()[0]["share_contact_number"] is True
    assert directory2.json()[0]["professional_phone"] == "+919876543210"


def test_connection_workflow_messaging_unread_and_consent_isolation(client, test_db):
    p1_headers, p1 = register_and_auth_headers(client, "p1@example.com", "Patient One")
    p2_headers, _ = register_and_auth_headers(client, "p2@example.com", "Patient Two")
    t1_headers, t1 = register_therapist(client, "t1@example.com", "Dr. Kavya Iyer")
    t2_headers, t2 = register_therapist(client, "t2@example.com", "Dr. Vikram Sen")

    # Patient 1 cannot request connection to another non-therapist user
    bad_target = client.post(
        "/api/therapists/connections/request",
        headers=p1_headers,
        json={"therapist_id": p1["id"]},
    )
    assert bad_target.status_code == 400

    # Patient 1 requests connection to Therapist 1
    req1 = client.post(
        "/api/therapists/connections/request",
        headers=p1_headers,
        json={"therapist_id": t1["id"], "request_note": "Looking for CBT support."},
    )
    assert req1.status_code == 201
    conn_id = req1.json()["connection_id"]
    assert req1.json()["status"] == "pending"

    # Duplicate request rejected
    dup_req = client.post(
        "/api/therapists/connections/request",
        headers=p1_headers,
        json={"therapist_id": t1["id"]},
    )
    assert dup_req.status_code == 409

    # Messaging blocked while connection is pending
    blocked_msg = client.post(
        f"/api/therapists/connections/{conn_id}/messages",
        headers=p1_headers,
        json={"content": "Hello before acceptance"},
    )
    assert blocked_msg.status_code == 403

    # Therapist 2 cannot respond to Therapist 1's request (IDOR protection)
    idor_resp = client.post(
        f"/api/therapists/connections/{conn_id}/respond",
        headers=t2_headers,
        json={"action": "accept"},
    )
    assert idor_resp.status_code == 404

    # Therapist 1 dashboard shows 1 pending request
    tdash = client.get("/api/therapists/me/dashboard", headers=t1_headers).json()
    assert tdash["overview"]["pending_requests_count"] == 1
    assert tdash["overview"]["appointments_supported"] is False

    # Therapist 1 accepts connection
    accept = client.post(
        f"/api/therapists/connections/{conn_id}/respond",
        headers=t1_headers,
        json={"action": "accept", "response_note": "Happy to connect."},
    )
    assert accept.status_code == 200
    assert accept.json()["status"] == "accepted"

    # Patient 1 also requests Therapist 2 and Therapist 2 rejects -> messaging stays blocked
    req2 = client.post(
        "/api/therapists/connections/request",
        headers=p1_headers,
        json={"therapist_id": t2["id"]},
    )
    conn2_id = req2.json()["connection_id"]
    rej = client.post(
        f"/api/therapists/connections/{conn2_id}/respond",
        headers=t2_headers,
        json={"action": "reject", "response_note": "Currently full."},
    )
    assert rej.status_code == 200
    assert (
        client.post(
            f"/api/therapists/connections/{conn2_id}/messages",
            headers=p1_headers,
            json={"content": "Should fail"},
        ).status_code
        == 403
    )

    # Messaging works for accepted connection & unread counts update accurately
    send1 = client.post(
        f"/api/therapists/connections/{conn_id}/messages",
        headers=p1_headers,
        json={"content": "Hi Dr. Kavya, thank you for accepting."},
    )
    assert send1.status_code == 201

    assert client.get("/api/therapists/messages/unread-count", headers=t1_headers).json()["unread_count"] == 1
    assert client.get("/api/therapists/messages/unread-count", headers=p1_headers).json()["unread_count"] == 0

    # Patient 2 cannot read or send messages in Patient 1's connection (IDOR protection)
    assert client.get(f"/api/therapists/connections/{conn_id}/messages", headers=p2_headers).status_code == 404
    assert (
        client.post(
            f"/api/therapists/connections/{conn_id}/messages",
            headers=p2_headers,
            json={"content": "Intruder"},
        ).status_code
        == 404
    )

    # Therapist reads messages -> marks as read -> unread count drops to 0
    t_msgs = client.get(f"/api/therapists/connections/{conn_id}/messages", headers=t1_headers)
    assert t_msgs.status_code == 200
    assert len(t_msgs.json()["messages"]) == 1
    assert client.get("/api/therapists/messages/unread-count", headers=t1_headers).json()["unread_count"] == 0

    # Patient 1 creates a mood entry and completes a GAD-7 assessment
    client.post(
        "/api/mood",
        headers=p1_headers,
        json={"mood_label": "Calm", "mood_score": 7, "journal_text": "Private journal note"},
    )
    a_start = client.post(
        "/api/assessments/start",
        headers=p1_headers,
        json={"assessment_type": "GAD-7"},
    ).json()
    for idx in range(7):
        client.post(
            f"/api/assessments/{a_start['id']}/answer",
            headers=p1_headers,
            json={"question_index": idx, "response_value": 1},
        )
    client.post(f"/api/assessments/{a_start['id']}/complete", headers=p1_headers)

    # By default, sharing consent is False -> therapist sees NO assessments or moods
    p_details_before = client.get(
        f"/api/therapists/me/patients/{conn_id}",
        headers=t1_headers,
    ).json()
    assert p_details_before["consent"]["share_assessments"] is False
    assert p_details_before["consent"]["share_mood_summary"] is False
    assert p_details_before["shared_assessments"] is None
    assert p_details_before["shared_mood_summary"] is None

    # Patient enables sharing consent -> therapist sees authorized summaries ONLY (no journal_text)
    consent_upd = client.put(
        f"/api/therapists/connections/{conn_id}/consent",
        headers=p1_headers,
        json={"share_assessments": True, "share_mood_summary": True},
    )
    assert consent_upd.status_code == 200

    p_details_after = client.get(
        f"/api/therapists/me/patients/{conn_id}",
        headers=t1_headers,
    ).json()
    assert len(p_details_after["shared_assessments"]) == 1
    assert p_details_after["shared_assessments"][0]["total_score"] == 7
    assert p_details_after["shared_mood_summary"]["recent_count"] == 1
    assert "Private journal note" not in str(p_details_after)

    # Verify audit records exist for sensitive sharing operations
    db = test_db()
    try:
        actions = {log.action for log in db.query(AuditLog).all()}
        assert "patient_sharing_consent_updated" in actions
        assert "therapist_viewed_shared_assessments" in actions
    finally:
        db.close()


def test_safe_non_destructive_database_migration(tmp_path):
    """Verify startup migration adds missing 'role' column and new tables without losing existing data."""
    db_file = tmp_path / "legacy_mindcare.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    # Create legacy users table WITHOUT 'role' column
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY,
                    full_name VARCHAR(150) NOT NULL,
                    email VARCHAR(255) NOT NULL UNIQUE,
                    hashed_password VARCHAR(255) NOT NULL,
                    is_active BOOLEAN NOT NULL DEFAULT 1,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL
                )
                """
            )
        )
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            text(
                "INSERT INTO users (id, full_name, email, hashed_password, is_active, created_at, updated_at) "
                "VALUES (1, 'Legacy User', 'legacy@example.com', 'hash', 1, :now, :now)"
            ),
            {"now": now_iso},
        )

    # Run create_all + run_migrations
    Base.metadata.create_all(bind=engine)
    run_migrations(engine)

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert "emergency_contacts" in tables
    assert "therapist_profiles" in tables
    assert "therapist_connections" in tables
    assert "therapist_messages" in tables
    assert "audit_logs" in tables

    user_cols = {c["name"] for c in inspector.get_columns("users")}
    assert "role" in user_cols

    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        row = db.execute(text("SELECT full_name, email, role FROM users WHERE id = 1")).fetchone()
        assert row is not None
        assert row[0] == "Legacy User"
        assert row[1] == "legacy@example.com"
        assert row[2] == "user"
    finally:
        db.close()
        engine.dispose()
