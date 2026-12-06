from datetime import date, timedelta

from app.database.models import Appointment, AppointmentSlot, AuditLog
from tests.conftest import register_and_auth_headers


def register_therapist(
    client,
    email: str,
    full_name: str = "Dr. Riya Sharma",
    qualifications: str = "M.Phil Clinical Psychology",
    specializations=None,
    description: str = "Evidence-based CBT and stress counseling specialist.",
    availability: str = "Mon-Fri 10am-6pm IST",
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
            },
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, resp.json()["user"]


def test_therapist_slot_management_and_validation(client):
    user_headers, _ = register_and_auth_headers(client, "slot_user@example.com", "Patient Zero")
    t_headers, t_user = register_therapist(client, "slot_therapist@example.com")

    future_day = (date.today() + timedelta(days=5)).isoformat()
    past_day = (date.today() - timedelta(days=2)).isoformat()

    # Role restriction: standard user cannot manage therapist slots
    assert (
        client.post(
            "/api/appointments/therapist/slots",
            headers=user_headers,
            json={
                "slot_date": future_day,
                "start_time": "10:00",
                "end_time": "10:50",
            },
        ).status_code
        == 403
    )

    # Reject past slot creation
    past_resp = client.post(
        "/api/appointments/therapist/slots",
        headers=t_headers,
        json={
            "slot_date": past_day,
            "start_time": "10:00",
            "end_time": "10:50",
        },
    )
    assert past_resp.status_code == 400

    # Reject invalid time order (end <= start)
    bad_range = client.post(
        "/api/appointments/therapist/slots",
        headers=t_headers,
        json={
            "slot_date": future_day,
            "start_time": "11:00",
            "end_time": "10:30",
        },
    )
    assert bad_range.status_code == 422

    # Create valid slot
    created = client.post(
        "/api/appointments/therapist/slots",
        headers=t_headers,
        json={
            "slot_date": future_day,
            "start_time": "10:00",
            "end_time": "10:50",
            "session_mode": "video",
            "notes": "Initial intake",
        },
    )
    assert created.status_code == 201, created.text
    slot_id = created.json()["id"]
    assert created.json()["status"] == "available"

    # Reject overlapping slot
    overlap = client.post(
        "/api/appointments/therapist/slots",
        headers=t_headers,
        json={
            "slot_date": future_day,
            "start_time": "10:30",
            "end_time": "11:15",
        },
    )
    assert overlap.status_code == 409

    # Batch create slots across same day + next day (skips overlap cleanly)
    next_day = (date.today() + timedelta(days=6)).isoformat()
    batch = client.post(
        "/api/appointments/therapist/slots/batch",
        headers=t_headers,
        json={
            "start_date": future_day,
            "end_date": next_day,
            "start_time": "10:00",
            "end_time": "12:00",
            "slot_duration_minutes": 50,
            "break_minutes": 10,
            "session_mode": "audio",
            "weekdays_only": False,
        },
    )
    assert batch.status_code == 201, batch.text
    assert batch.json()["created_count"] == 3  # 11:00 on future_day + 10:00, 11:00 on next_day
    assert batch.json()["skipped_count"] == 1  # 10:00 on future_day already existed

    # Block and unblock slot
    blocked = client.patch(
        f"/api/appointments/therapist/slots/{slot_id}",
        headers=t_headers,
        json={"status": "blocked"},
    )
    assert blocked.status_code == 200
    assert blocked.json()["status"] == "blocked"

    # Blocked slot does not appear in user-facing availability
    avail = client.get(f"/api/appointments/therapists/{t_user['id']}/slots", headers=user_headers)
    assert avail.status_code == 200
    avail_ids = {s["id"] for s in avail.json()["slots"]}
    assert slot_id not in avail_ids

    # Delete unbooked slot
    deleted = client.delete(f"/api/appointments/therapist/slots/{slot_id}", headers=t_headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_booking_duplicate_prevention_cancel_and_reschedule(client, test_db):
    p1_headers, p1 = register_and_auth_headers(client, "book_p1@example.com", "Patient One")
    p2_headers, p2 = register_and_auth_headers(client, "book_p2@example.com", "Patient Two")
    t1_headers, t1 = register_therapist(
        client,
        "book_t1@example.com",
        "Dr. Kavya Iyer",
        specializations=["CBT", "Sleep"],
    )
    t2_headers, t2 = register_therapist(
        client,
        "book_t2@example.com",
        "Dr. Arjun Menon",
        specializations=["Mindfulness"],
    )

    day_a = (date.today() + timedelta(days=3)).isoformat()
    day_b = (date.today() + timedelta(days=4)).isoformat()

    s1 = client.post(
        "/api/appointments/therapist/slots",
        headers=t1_headers,
        json={"slot_date": day_a, "start_time": "10:00", "end_time": "10:50", "session_mode": "video"},
    ).json()
    s2 = client.post(
        "/api/appointments/therapist/slots",
        headers=t1_headers,
        json={"slot_date": day_b, "start_time": "15:00", "end_time": "15:50", "session_mode": "in_person"},
    ).json()
    s_t2_overlap = client.post(
        "/api/appointments/therapist/slots",
        headers=t2_headers,
        json={"slot_date": day_a, "start_time": "10:15", "end_time": "11:00", "session_mode": "video"},
    ).json()

    # Directory lists therapists with specializations & slot counts
    directory = client.get("/api/appointments/therapists?specialization=Sleep", headers=p1_headers)
    assert directory.status_code == 200
    assert len(directory.json()) == 1
    assert directory.json()[0]["full_name"] == "Dr. Kavya Iyer"
    assert directory.json()[0]["upcoming_available_slots_count"] == 2

    # Patient 1 books Slot 1
    booking = client.post(
        "/api/appointments",
        headers=p1_headers,
        json={"slot_id": s1["id"], "reason": "Anxiety and sleep check-in"},
    )
    assert booking.status_code == 201, booking.text
    conf = booking.json()
    assert "confirmed" in conf["message"].lower()
    appt_id = conf["appointment"]["id"]
    assert conf["appointment"]["booking_reference"].startswith("MC-")
    assert conf["appointment"]["status"] == "booked"

    # Patient 2 CANNOT book the same slot (duplicate booking prevention)
    dup_p2 = client.post(
        "/api/appointments",
        headers=p2_headers,
        json={"slot_id": s1["id"]},
    )
    assert dup_p2.status_code == 409

    # Patient 1 CANNOT book another therapist at an overlapping time
    overlap_p1 = client.post(
        "/api/appointments",
        headers=p1_headers,
        json={"slot_id": s_t2_overlap["id"]},
    )
    assert overlap_p1.status_code == 409

    # Therapist CANNOT delete or unblock a booked slot directly
    assert client.delete(f"/api/appointments/therapist/slots/{s1['id']}", headers=t1_headers).status_code == 409
    assert (
        client.patch(
            f"/api/appointments/therapist/slots/{s1['id']}",
            headers=t1_headers,
            json={"status": "available"},
        ).status_code
        == 409
    )

    # Patient 2 cannot cancel or reschedule Patient 1's appointment (IDOR check)
    assert client.post(f"/api/appointments/{appt_id}/cancel", headers=p2_headers).status_code == 404
    assert (
        client.post(
            f"/api/appointments/{appt_id}/reschedule",
            headers=p2_headers,
            json={"new_slot_id": s2["id"]},
        ).status_code
        == 404
    )

    # Patient 1 reschedules from s1 to s2
    resched = client.post(
        f"/api/appointments/{appt_id}/reschedule",
        headers=p1_headers,
        json={"new_slot_id": s2["id"], "reason": "Afternoon works better"},
    )
    assert resched.status_code == 200, resched.text
    assert resched.json()["appointment"]["slot_id"] == s2["id"]
    assert resched.json()["appointment"]["appointment_date"] == day_b

    # Old slot s1 is now available again so Patient 2 can book it!
    p2_book_s1 = client.post(
        "/api/appointments",
        headers=p2_headers,
        json={"slot_id": s1["id"]},
    )
    assert p2_book_s1.status_code == 201, p2_book_s1.text

    # Patient 1 cancels their rescheduled appointment on s2
    cancelled = client.post(
        f"/api/appointments/{appt_id}/cancel",
        headers=p1_headers,
        json={"cancellation_reason": "Schedule changed"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    # My Appointments reflects upcoming vs previous properly
    my_p1 = client.get("/api/appointments/my", headers=p1_headers).json()
    assert my_p1["counts"]["upcoming"] == 0
    assert my_p1["counts"]["previous"] == 1
    assert my_p1["previous"][0]["status"] == "cancelled"

    # Therapist marks Patient 2's appointment as completed
    t_appts = client.get("/api/appointments/therapist/appointments", headers=t1_headers).json()
    assert t_appts["counts"]["upcoming"] == 1
    p2_appt_id = t_appts["upcoming"][0]["id"]

    completed = client.post(
        f"/api/appointments/therapist/appointments/{p2_appt_id}/status",
        headers=t1_headers,
        json={"action": "complete"},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"

    my_p2 = client.get("/api/appointments/my", headers=p2_headers).json()
    assert my_p2["counts"]["upcoming"] == 0
    assert my_p2["counts"]["previous"] == 1
    assert my_p2["previous"][0]["status"] == "completed"

    # Verify audit records exist
    db = test_db()
    try:
        actions = {log.action for log in db.query(AuditLog).all()}
        assert "appointment_booked" in actions
        assert "appointment_rescheduled" in actions
        assert "appointment_cancelled_by_user" in actions
        assert "appointment_completed_by_therapist" in actions
    finally:
        db.close()
