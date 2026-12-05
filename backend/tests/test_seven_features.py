from datetime import date, timedelta
from unittest.mock import AsyncMock

from app.core.config import get_settings
from app.services.ai_service import ai_service
from tests.conftest import register_and_auth_headers


def _register_therapist(client, email="dr.ananya@example.com", full_name="Dr. Ananya Rao"):
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "privacy_consent": True,
            "memory_enabled": False,
            "role": "therapist",
            "qualifications": "M.Phil Clinical Psychology",
            "specializations": ["CBT", "Anxiety", "Sleep"],
            "license_number": "RCI-A12345",
            "issuing_authority": "Rehabilitation Council of India",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


def test_emergency_contacts_crud_and_isolation(client):
    headers_u1, _ = register_and_auth_headers(client, "ec1@example.com", "User One")
    headers_u2, _ = register_and_auth_headers(client, "ec2@example.com", "User Two")

    # Reject without consent
    bad = client.post(
        "/api/emergency-contacts",
        headers=headers_u1,
        json={
            "name": "Sunita",
            "relationship": "Mother",
            "country_code": "+91",
            "primary_phone": "9876543210",
            "consent_confirmed": False,
        },
    )
    assert bad.status_code == 422

    # Create valid emergency contact
    created = client.post(
        "/api/emergency-contacts",
        headers=headers_u1,
        json={
            "name": "Sunita",
            "relationship": "Mother",
            "country_code": "+91",
            "primary_phone": "9876543210",
            "alternative_phone": "9123456780",
            "consent_confirmed": True,
            "notes": "Call after 6 PM",
        },
    )
    assert created.status_code == 201
    cid = created.json()["id"]
    assert created.json()["relationship"] == "Mother"

    # Update contact
    updated = client.put(
        f"/api/emergency-contacts/{cid}",
        headers=headers_u1,
        json={"notes": "Available anytime"},
    )
    assert updated.status_code == 200
    assert updated.json()["notes"] == "Available anytime"

    # Isolation: User 2 cannot see, edit, or delete User 1's contact
    assert client.get("/api/emergency-contacts", headers=headers_u2).json() == []
    assert (
        client.put(f"/api/emergency-contacts/{cid}", headers=headers_u2, json={"name": "Hack"}).status_code
        == 404
    )
    assert client.delete(f"/api/emergency-contacts/{cid}", headers=headers_u2).status_code == 404

    # Owner deletes cleanly
    assert client.delete(f"/api/emergency-contacts/{cid}", headers=headers_u1).status_code == 200
    assert client.get("/api/emergency-contacts", headers=headers_u1).json() == []


def test_youtube_videos_and_chat_recommendations(client, monkeypatch):
    headers, _ = register_and_auth_headers(client, "videos@example.com", "Video User")

    # 1. Explore Videos listing & filters
    res = client.get("/api/videos", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert len(body["videos"]) >= 12
    first = body["videos"][0]
    assert first["thumbnail_url"].startswith("https://i.ytimg.com/vi/")
    assert first["watch_url"].startswith("https://www.youtube.com/watch?v=")
    assert first["duration_label"]

    # Filter by category
    sleep_res = client.get("/api/videos?category=sleep_hygiene", headers=headers).json()
    assert len(sleep_res["videos"]) >= 2
    assert all(v["category"] == "sleep_hygiene" for v in sleep_res["videos"])

    # Save, watch, and feedback
    vid_id = sleep_res["videos"][0]["id"]
    saved = client.post(f"/api/videos/{vid_id}/save", headers=headers)
    assert saved.status_code == 200 and saved.json()["is_saved"] is True

    watched = client.post(f"/api/videos/{vid_id}/watch", headers=headers)
    assert watched.status_code == 200 and watched.json()["watch_count"] == 1

    fb = client.post(f"/api/videos/{vid_id}/feedback", headers=headers, json={"feedback": "not_helpful"})
    assert fb.status_code == 200 and fb.json()["feedback"] == "not_helpful"

    # 2. Chat recommends contextual video (excluding not_helpful)
    mock_ollama = AsyncMock(return_value=("Let us work gently on sleep hygiene tonight.", None))
    monkeypatch.setattr(ai_service, "_call_ollama", mock_ollama)

    chat_resp = client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "I cannot sleep at night because of insomnia."},
    )
    assert chat_resp.status_code == 200
    recs = chat_resp.json()["recommendations"]
    video_recs = [r for r in recs if r["type"] == "video"]
    assert len(video_recs) >= 1
    assert all(r["video_db_id"] != vid_id for r in video_recs)

    # 3. Crisis response takes priority: no video recommendations attached
    crisis_resp = client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "I want to kill myself tonight"},
    )
    assert crisis_resp.status_code == 200
    assert crisis_resp.json()["safety"]["triggered"] is True
    assert crisis_resp.json()["recommendations"] == []


def test_relaxation_audio_library_and_streaming(client, tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "MEDIA_AUDIO_DIR", str(tmp_path / "audio"))

    headers, _ = register_and_auth_headers(client, "audio@example.com", "Audio User")

    tracks_resp = client.get("/api/audio/tracks", headers=headers)
    assert tracks_resp.status_code == 200
    tracks = tracks_resp.json()
    assert len(tracks) >= 10
    categories = {t["category"] for t in tracks}
    assert {
        "rain_ocean_forest",
        "nature_white_noise",
        "relaxation_music_piano",
        "guided_breathing_meditation",
        "mindfulness",
    }.issubset(categories)

    t0 = tracks[0]
    fav = client.post(f"/api/audio/tracks/{t0['id']}/favorite", headers=headers)
    assert fav.status_code == 200 and fav.json()["is_favorite"] is True

    play = client.post(f"/api/audio/tracks/{t0['id']}/play", headers=headers, json={"duration_listened_seconds": 15})
    assert play.status_code == 200 and play.json()["last_played_at"] is not None

    # Stream WAV audio & HTTP Range support
    stream_full = client.get(t0["stream_url"])
    assert stream_full.status_code == 200
    assert stream_full.headers["content-type"].startswith("audio/wav")
    assert stream_full.content[:4] == b"RIFF"

    stream_range = client.get(t0["stream_url"], headers={"Range": "bytes=0-1023"})
    assert stream_range.status_code == 206
    assert len(stream_range.content) == 1024


def test_therapist_connection_messaging_dashboard_and_pdf_report(client, tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "REPORTS_DIR", str(tmp_path / "reports"))

    # Register patient, therapist, and third-party user
    p_headers, p_user = register_and_auth_headers(client, "patient@example.com", "Aarav Patient")
    t_headers, t_user = _register_therapist(client, "dr.rao@example.com", "Dr. Ananya Rao")
    other_headers, _ = register_and_auth_headers(client, "intruder@example.com", "Other User")

    # Role isolation: patient cannot access therapist dashboard; therapist cannot request patient connection
    assert client.get("/api/therapists/dashboard/overview", headers=p_headers).status_code == 403
    assert (
        client.post(
            "/api/therapists/connections/request",
            headers=t_headers,
            json={"therapist_id": t_user["id"]},
        ).status_code
        == 403
    )

    # Therapist sets profile with contact_visibility='connected_patients'
    prof_up = client.put(
        "/api/therapists/dashboard/profile",
        headers=t_headers,
        json={
            "bio": "Trauma-informed CBT specialist.",
            "contact_country_code": "+91",
            "contact_phone": "9811122233",
            "contact_visibility": "connected_patients",
            "availability_status": "available",
        },
    )
    assert prof_up.status_code == 200
    assert prof_up.json()["verification_status"] == "pending_review"

    # Before connection accepted, therapist phone must NOT be exposed in discovery
    disc_before = client.get("/api/therapists/discover", headers=p_headers).json()
    assert len(disc_before) == 1
    assert disc_before[0]["contact_visible"] is False
    assert disc_before[0]["contact_phone"] is None

    # Patient adds private emergency contact & logs mood + journal + screening
    client.post(
        "/api/emergency-contacts",
        headers=p_headers,
        json={
            "name": "Private Guardian",
            "relationship": "Parent",
            "country_code": "+91",
            "primary_phone": "9000011111",
            "consent_confirmed": True,
        },
    )
    client.post(
        "/api/mood",
        headers=p_headers,
        json={
            "mood_label": "Stressed",
            "mood_score": 4,
            "energy_level": 5,
            "journal_text": "My private journal entry about exams.",
            "triggers": ["Exams"],
        },
    )

    # Patient requests connection (screening summary allowed, mood summary disabled)
    req_conn = client.post(
        "/api/therapists/connections/request",
        headers=p_headers,
        json={
            "therapist_id": t_user["id"],
            "request_note": "Looking for CBT support for exam anxiety.",
            "share_screening_summary": True,
            "share_mood_summary": False,
        },
    )
    assert req_conn.status_code == 201
    conn_id = req_conn.json()["connection_id"]

    # Therapist accepts connection
    accept = client.post(
        f"/api/therapists/dashboard/requests/{conn_id}/respond",
        headers=t_headers,
        json={"action": "accept"},
    )
    assert accept.status_code == 200
    assert accept.json()["status"] == "accepted"

    # After acceptance, voluntarily shared contact ('connected_patients') is now visible
    my_conns = client.get("/api/therapists/my-connections", headers=p_headers).json()
    assert len(my_conns) == 1
    assert my_conns[0]["therapist"]["contact_visible"] is True
    assert my_conns[0]["therapist"]["contact_phone"] == "9811122233"

    # Secure messaging + unread count + IDOR check
    sent_p = client.post(
        f"/api/therapists/connections/{conn_id}/messages",
        headers=p_headers,
        json={"content": "Hello Doctor, thanks for accepting."},
    )
    assert sent_p.status_code == 201

    ov = client.get("/api/therapists/dashboard/overview", headers=t_headers).json()
    assert ov["stats"]["connected_patients"] == 1
    assert ov["stats"]["unread_messages"] == 1

    # Third party blocked from reading or sending messages
    assert client.get(f"/api/therapists/connections/{conn_id}/messages", headers=other_headers).status_code == 403
    assert (
        client.post(
            f"/api/therapists/connections/{conn_id}/messages",
            headers=other_headers,
            json={"content": "Intruder"},
        ).status_code
        == 403
    )

    # Therapist reads messages -> unread becomes 0
    t_msgs = client.get(f"/api/therapists/connections/{conn_id}/messages", headers=t_headers).json()
    assert len(t_msgs) == 1
    ov_after = client.get("/api/therapists/dashboard/overview", headers=t_headers).json()
    assert ov_after["stats"]["unread_messages"] == 0

    # Patient details for therapist strictly withholds journals, emergency contacts, and AI chats
    p_detail = client.get(f"/api/therapists/dashboard/patients/{p_user['id']}", headers=t_headers).json()
    assert p_detail["approved_mood_summary"] is None
    assert "Private Guardian" not in str(p_detail)
    assert "private journal" not in str(p_detail)

    # Appointment request & therapist confirmation
    appt = client.post(
        f"/api/therapists/connections/{conn_id}/appointments",
        headers=p_headers,
        json={"preferred_datetime": "2026-12-10 16:00 IST", "appointment_type": "video"},
    )
    assert appt.status_code == 201
    appt_id = appt.json()["id"]
    confirm_appt = client.put(
        f"/api/therapists/appointments/{appt_id}",
        headers=t_headers,
        json={"status": "confirmed", "therapist_response_note": "See you then."},
    )
    assert confirm_appt.status_code == 200 and confirm_appt.json()["status"] == "confirmed"

    # Personalized Therapy PDF Report: Preview, Generate, Consent Share, Download & Revoke
    today = date.today()
    week_ago = today - timedelta(days=7)
    preview = client.post(
        "/api/reports/preview",
        headers=p_headers,
        json={"date_from": week_ago.isoformat(), "date_to": today.isoformat()},
    )
    assert preview.status_code == 200
    pv = preview.json()
    assert len(pv["mood_records"]) == 1
    assert len(pv["journal_entries"]) == 1

    gen = client.post(
        "/api/reports/generate",
        headers=p_headers,
        json={
            "title": "My Exam Stress Summary",
            "date_from": week_ago.isoformat(),
            "date_to": today.isoformat(),
            "main_concerns": ["Exam stress"],
            "user_reported_triggers": ["Exams"],
            "user_statements": "Sleep has been disrupted before finals.",
            "discussion_topics": ["CBT strategies for test anxiety"],
            "approved_ai_observations": pv["ai_observations"],
        },
    )
    assert gen.status_code == 201
    report_id = gen.json()["id"]

    # Owner downloads valid PDF
    dl_owner = client.get(f"/api/reports/{report_id}/download", headers=p_headers)
    assert dl_owner.status_code == 200
    assert dl_owner.content[:4] == b"%PDF"

    # Therapist CANNOT download before explicit consent sharing
    assert client.get(f"/api/reports/{report_id}/download", headers=t_headers).status_code == 403
    assert client.get(f"/api/reports/{report_id}/download", headers=other_headers).status_code == 403

    # Sharing without explicit consent fails
    bad_share = client.post(
        f"/api/reports/{report_id}/share",
        headers=p_headers,
        json={"therapist_id": t_user["id"], "consent_confirmed": False},
    )
    assert bad_share.status_code == 422

    # Share with explicit consent
    good_share = client.post(
        f"/api/reports/{report_id}/share",
        headers=p_headers,
        json={"therapist_id": t_user["id"], "consent_confirmed": True, "patient_note": "Please review."},
    )
    assert good_share.status_code == 201
    share_id = good_share.json()["id"]

    # Therapist sees report in Shared Reports and can download PDF
    t_reports = client.get("/api/therapists/dashboard/shared-reports", headers=t_headers).json()
    assert len(t_reports) == 1 and t_reports[0]["report_id"] == report_id
    dl_therapist = client.get(f"/api/reports/{report_id}/download", headers=t_headers)
    assert dl_therapist.status_code == 200 and dl_therapist.content[:4] == b"%PDF"

    # Patient revokes share -> Therapist download blocked immediately
    rev = client.post(f"/api/reports/{report_id}/shares/{share_id}/revoke", headers=p_headers)
    assert rev.status_code == 200 and rev.json()["revoked_at"] is not None
    assert client.get(f"/api/reports/{report_id}/download", headers=t_headers).status_code == 403
