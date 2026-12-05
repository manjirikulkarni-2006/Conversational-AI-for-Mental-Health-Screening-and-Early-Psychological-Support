from tests.conftest import register_and_auth_headers


def test_dashboard_mood_exercises_and_progress_integration(client):
    headers, _ = register_and_auth_headers(client, "wellness@example.com", "Meera Nair")

    # 1. Empty dashboard initially (no fabricated values)
    empty_dash = client.get("/api/dashboard", headers=headers).json()
    assert empty_dash["user"]["full_name"] == "Meera Nair"
    assert empty_dash["mood_overview"]["latest_mood"] is None
    assert empty_dash["mood_overview"]["total_entries"] == 0
    assert empty_dash["assessment_overview"]["total_completed"] == 0
    assert empty_dash["exercise_overview"]["completed_count"] == 0
    assert empty_dash["recent_activity"] == []

    # 2. Log mood entries
    m1 = client.post(
        "/api/mood",
        headers=headers,
        json={
            "mood_label": "Calm",
            "mood_score": 7,
            "energy_level": 6,
            "journal_text": "Morning walk helped me feel steadier.",
            "triggers": ["Work / Study"],
        },
    )
    assert m1.status_code == 201
    m2 = client.post(
        "/api/mood",
        headers=headers,
        json={"mood_label": "Anxious", "mood_score": 4, "energy_level": 4, "triggers": ["Deadlines"]},
    )
    assert m2.status_code == 201

    # 3. Catalog + CBT Exercise + Behavioral Activation Plan
    catalog = client.get("/api/exercises", headers=headers)
    assert catalog.status_code == 200
    categories = {item["category"] for item in catalog.json()}
    assert categories == {
        "thought_record",
        "behavioral_activation",
        "breathing_relaxation",
        "mood_journaling",
    }

    ba_session = client.post(
        "/api/exercises/sessions",
        headers=headers,
        json={
            "exercise_id": "behavioral-activation-planner",
            "status": "in_progress",
            "duration_seconds": 120,
            "session_data": {
                "activity_name": "15-minute evening walk",
                "realistic_goal": "Walk around the park once after dinner",
                "planned_date": "2026-12-05",
                "completion_status": "planned",
            },
        },
    )
    assert ba_session.status_code == 201
    session_id = ba_session.json()["id"]

    # Complete the exercise with feedback
    comp = client.put(
        f"/api/exercises/sessions/{session_id}",
        headers=headers,
        json={
            "status": "completed",
            "session_data": {"completion_status": "completed"},
            "helpfulness_rating": 5,
            "mood_before": 4,
            "mood_after": 7,
        },
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    # 4. Progress overview & weekly summary reflect exact DB records
    overview = client.get("/api/progress/overview?days=30", headers=headers).json()
    assert overview["mood_count"] == 2
    assert overview["average_mood_score"] == 5.5
    assert overview["exercise_summary"]["completed"] == 1
    assert len(overview["activity_plans"]) == 1
    assert overview["activity_plans"][0]["status"] == "completed"

    weekly = client.get("/api/progress/weekly", headers=headers).json()
    assert weekly["mood_entries_count"] == 2
    assert weekly["exercises_completed_count"] == 1

    # 5. Dashboard reflects real data
    dash = client.get("/api/dashboard", headers=headers).json()
    assert dash["mood_overview"]["total_entries"] == 2
    assert dash["exercise_overview"]["completed_count"] == 1
    assert len(dash["recent_activity"]) >= 3
