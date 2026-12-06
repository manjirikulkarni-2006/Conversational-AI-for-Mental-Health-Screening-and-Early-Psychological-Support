import re
import zlib
from datetime import datetime, timezone

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.database.database import Base
from app.database.migrations import run_migrations
from app.database.models import (
    AuditLog,
    PatientMentalHealthReport,
    ReportAccessLog,
)
from tests.conftest import register_and_auth_headers


def _register_therapist(client, email: str, full_name: str = "Dr. Meera Nair"):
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
                "qualifications": "M.Phil Clinical Psychology",
                "specializations": ["CBT", "Anxiety"],
                "professional_description": "Licensed clinical counseling specialist.",
                "availability": "Mon-Fri 10am-5pm IST",
            },
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, resp.json()["user"]


def _complete_assessment(client, headers, assessment_type: str, score_value: int):
    start = client.post(
        "/api/assessments/start",
        headers=headers,
        json={"assessment_type": assessment_type},
    )
    assert start.status_code == 201, start.text
    aid = start.json()["id"]
    q_count = 9 if assessment_type == "PHQ-9" else 7
    for idx in range(q_count):
        ans = client.post(
            f"/api/assessments/{aid}/answer",
            headers=headers,
            json={"question_index": idx, "response_value": score_value},
        )
        assert ans.status_code == 200, ans.text
    done = client.post(f"/api/assessments/{aid}/complete", headers=headers)
    assert done.status_code == 200, done.text
    return done.json()


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    assert pdf_bytes.startswith(b"%PDF-1.4")
    assert b"%%EOF" in pdf_bytes
    chunks = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, re.DOTALL):
        decompressed = zlib.decompress(match.group(1)).decode("latin-1", errors="replace")
        chunks.append(decompressed)
    return "\n".join(chunks)


def test_automatic_report_generation_versioning_and_pdf_download(client, test_db, tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "REPORTS_DIR", str(tmp_path / "reports"))

    p_headers, p_user = register_and_auth_headers(
        client, "rep_patient@example.com", "Aarav Kulkarni", memory_enabled=True
    )

    # Record mood & CBT exercise before assessment
    mood_resp = client.post(
        "/api/mood",
        headers=p_headers,
        json={
            "mood_label": "Stressed",
            "mood_score": 4,
            "energy_level": 5,
            "triggers": ["Deadlines", "Sleep"],
            "journal_text": "Private personal diary entry must not leak",
        },
    )
    assert mood_resp.status_code == 201

    ex_resp = client.post(
        "/api/exercises/sessions",
        headers=p_headers,
        json={
            "exercise_id": "thought-record-standard",
            "status": "completed",
            "duration_seconds": 180,
            "session_data": {"reflection": "Helped reframe"},
        },
    )
    assert ex_resp.status_code == 201, ex_resp.text

    # Completing PHQ-9 automatically generates Report v1 + PDF without manual trigger
    _complete_assessment(client, p_headers, "PHQ-9", 1)  # Score 9 (Mild)

    db = test_db()
    try:
        reports = (
            db.query(PatientMentalHealthReport)
            .filter(PatientMentalHealthReport.patient_id == p_user["id"])
            .order_by(PatientMentalHealthReport.version.asc())
            .all()
        )
        assert len(reports) == 1
        assert reports[0].version == 1
        assert reports[0].trigger_source == "assessment_completed"
        assert reports[0].pdf_size_bytes > 500
    finally:
        db.close()

    # Completing a second assessment (GAD-7) automatically generates updated Report v2
    _complete_assessment(client, p_headers, "GAD-7", 2)  # Score 14 (Moderate)

    latest = client.get("/api/reports/my/latest", headers=p_headers)
    assert latest.status_code == 200, latest.text
    rep = latest.json()
    assert rep["version"] == 2
    assert rep["is_diagnostic"] is False
    assert "non-diagnostic" in rep["disclaimer"].lower()
    assert rep["report_data"]["patient_details"]["full_name"] == "Aarav Kulkarni"
    assert rep["report_data"]["screening_summary"]["latest_phq9"]["total_score"] == 9
    assert rep["report_data"]["screening_summary"]["latest_gad7"]["total_score"] == 14
    assert len(rep["report_data"]["assessment_history"]) == 2
    assert rep["report_data"]["mood_analysis"]["total_entries"] == 1
    assert rep["report_data"]["progress_history"]["exercise_summary"]["completed"] == 1
    assert "Private personal diary entry must not leak" not in str(rep)

    # Report history returns both versions
    hist = client.get("/api/reports/my/history", headers=p_headers)
    assert hist.status_code == 200
    assert [h["version"] for h in hist.json()] == [2, 1]

    # Download patient PDF and inspect decompressed PDF text
    pdf_resp = client.get("/api/reports/my/latest/pdf", headers=p_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert rep["report_code"] in pdf_resp.headers["content-disposition"]

    pdf_text = _extract_pdf_text(pdf_resp.content)
    assert "Aarav Kulkarni" in pdf_text
    assert "PHQ-9" in pdf_text
    assert "GAD-7" in pdf_text
    assert "NON-DIAGNOSTIC" in pdf_text
    assert "Private personal diary entry must not leak" not in pdf_text

    # Access logs recorded for patient view and PDF download
    logs_resp = client.get("/api/reports/my/access-logs", headers=p_headers)
    assert logs_resp.status_code == 200
    access_types = {item["access_type"] for item in logs_resp.json()}
    assert "view" in access_types
    assert "download_pdf" in access_types


def test_therapist_report_access_consent_and_authorization(client, test_db, tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "REPORTS_DIR", str(tmp_path / "reports"))

    p1_headers, p1 = register_and_auth_headers(client, "sec_p1@example.com", "Patient One")
    t1_headers, t1 = _register_therapist(client, "sec_t1@example.com", "Dr. Riya Sharma")
    t2_headers, _ = _register_therapist(client, "sec_t2@example.com", "Dr. Intruder")

    # Patient logs mood without creating any assessment or manual report yet
    client.post(
        "/api/mood",
        headers=p1_headers,
        json={"mood_label": "Calm", "mood_score": 7},
    )

    # Patient requests connection to Therapist 1 (default share_full_report=False)
    req = client.post(
        "/api/therapists/connections/request",
        headers=p1_headers,
        json={"therapist_id": t1["id"], "request_note": "Seeking support"},
    )
    assert req.status_code == 201
    conn_id = req.json()["connection_id"]

    # While pending, therapist cannot access patient report -> 403
    assert client.get(f"/api/reports/therapist/patients/{conn_id}", headers=t1_headers).status_code == 403

    # Therapist 1 accepts connection -> automatically ensures a report exists for Patient 1
    acc = client.post(
        f"/api/therapists/connections/{conn_id}/respond",
        headers=t1_headers,
        json={"action": "accept"},
    )
    assert acc.status_code == 200

    db = test_db()
    try:
        count = (
            db.query(PatientMentalHealthReport)
            .filter(PatientMentalHealthReport.patient_id == p1["id"])
            .count()
        )
        assert count == 1
    finally:
        db.close()

    # Unassigned Therapist 2 cannot view or download Patient 1's report -> 404
    assert client.get(f"/api/reports/therapist/patients/{conn_id}", headers=t2_headers).status_code == 404
    assert client.get(f"/api/reports/therapist/patients/{conn_id}/pdf", headers=t2_headers).status_code == 404

    # Role restriction: patient cannot call therapist report endpoints -> 403
    assert client.get("/api/reports/therapist/patients", headers=p1_headers).status_code == 403
    # Therapist cannot call patient-only endpoints -> 403
    assert client.get("/api/reports/my/latest", headers=t1_headers).status_code == 403

    # Accepted Therapist 1 WITHOUT share_full_report consent cannot view report content or download PDF
    locked_view = client.get(f"/api/reports/therapist/patients/{conn_id}", headers=t1_headers)
    assert locked_view.status_code == 200
    assert locked_view.json()["report_available"] is False
    assert locked_view.json()["report"] is None
    assert client.get(f"/api/reports/therapist/patients/{conn_id}/pdf", headers=t1_headers).status_code == 403

    # Patient grants explicit consent for full report sharing
    consent = client.put(
        f"/api/therapists/connections/{conn_id}/consent",
        headers=p1_headers,
        json={"share_full_report": True},
    )
    assert consent.status_code == 200
    assert consent.json()["share_full_report"] is True

    # Patient completes a GAD-7 assessment -> report updates automatically for therapist
    _complete_assessment(client, p1_headers, "GAD-7", 1)  # Score 7 (Mild)

    # Therapist dashboard list shows consented patient & latest score
    dash_list = client.get("/api/reports/therapist/patients", headers=t1_headers)
    assert dash_list.status_code == 200
    assert len(dash_list.json()) == 1
    assert dash_list.json()[0]["share_full_report"] is True
    assert dash_list.json()[0]["latest_gad7_score"] == 7

    # Therapist 1 can now view full report and download PDF
    open_view = client.get(f"/api/reports/therapist/patients/{conn_id}", headers=t1_headers)
    assert open_view.status_code == 200
    env = open_view.json()
    assert env["report_available"] is True
    assert env["report"]["report_data"]["screening_summary"]["latest_gad7"]["total_score"] == 7

    t_pdf = client.get(f"/api/reports/therapist/patients/{conn_id}/pdf", headers=t1_headers)
    assert t_pdf.status_code == 200
    assert t_pdf.headers["content-type"] == "application/pdf"
    assert "Patient One" in _extract_pdf_text(t_pdf.content)

    # Verify access logs & audit logs capture both denied and authorized accesses
    db = test_db()
    try:
        logs = (
            db.query(ReportAccessLog)
            .filter(ReportAccessLog.patient_id == p1["id"])
            .all()
        )
        assert any(l.authorized is False and l.accessor_user_id == t1["id"] for l in logs)
        assert any(l.authorized is True and l.access_type == "download_pdf" and l.accessor_user_id == t1["id"] for l in logs)
        audit_actions = {a.action for a in db.query(AuditLog).all()}
        assert "patient_mental_health_report_generated" in audit_actions
        assert "report_download_pdf" in audit_actions
    finally:
        db.close()


def test_safe_migration_adds_report_tables_and_consent_column(tmp_path):
    db_file = tmp_path / "legacy_reports.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    now_iso = datetime.now(timezone.utc).isoformat()
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY,
                    full_name VARCHAR(150) NOT NULL,
                    email VARCHAR(255) NOT NULL UNIQUE,
                    hashed_password VARCHAR(255) NOT NULL,
                    role VARCHAR(20) NOT NULL DEFAULT 'user',
                    is_active BOOLEAN NOT NULL DEFAULT 1,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE therapist_connections (
                    id INTEGER PRIMARY KEY,
                    patient_id INTEGER NOT NULL,
                    therapist_id INTEGER NOT NULL,
                    status VARCHAR(20) NOT NULL DEFAULT 'pending',
                    share_assessments BOOLEAN NOT NULL DEFAULT 0,
                    share_mood_summary BOOLEAN NOT NULL DEFAULT 0,
                    requested_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL
                )
                """
            )
        )
        conn.execute(
            text(
                "INSERT INTO users (id, full_name, email, hashed_password, role, is_active, created_at, updated_at) "
                "VALUES (1, 'Legacy Patient', 'lp@example.com', 'h', 'user', 1, :now, :now)"
            ),
            {"now": now_iso},
        )
        conn.execute(
            text(
                "INSERT INTO users (id, full_name, email, hashed_password, role, is_active, created_at, updated_at) "
                "VALUES (2, 'Legacy Therapist', 'lt@example.com', 'h', 'therapist', 1, :now, :now)"
            ),
            {"now": now_iso},
        )
        conn.execute(
            text(
                "INSERT INTO therapist_connections (id, patient_id, therapist_id, status, share_assessments, share_mood_summary, requested_at, updated_at) "
                "VALUES (1, 1, 2, 'accepted', 0, 0, :now, :now)"
            ),
            {"now": now_iso},
        )

    Base.metadata.create_all(bind=engine)
    run_migrations(engine)

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert "patient_mental_health_reports" in tables
    assert "report_access_logs" in tables

    tc_cols = {c["name"] for c in inspector.get_columns("therapist_connections")}
    assert "share_full_report" in tc_cols

    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        row = db.execute(
            text("SELECT status, share_full_report FROM therapist_connections WHERE id = 1")
        ).fetchone()
        assert row is not None
        assert row[0] == "accepted"
        assert row[1] in (0, False)
    finally:
        db.close()
        engine.dispose()
