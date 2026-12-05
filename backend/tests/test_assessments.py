from app.services.screening_service import score_gad7, score_phq9
from tests.conftest import register_and_auth_headers


def test_phq9_deterministic_scoring_ranges():
    # Minimal (0-4)
    total, sev, _, flag = score_phq9({i: 0 for i in range(9)})
    assert (total, sev, flag) == (0, "Minimal", False)

    # Mild (5-9)
    r_mild = {i: 1 if i < 6 else 0 for i in range(9)}
    total, sev, _, flag = score_phq9(r_mild)
    assert (total, sev, flag) == (6, "Mild", False)

    # Moderate (10-14)
    r_mod = {i: 2 if i < 6 else 0 for i in range(9)}
    total, sev, _, flag = score_phq9(r_mod)
    assert (total, sev, flag) == (12, "Moderate", False)

    # Moderately Severe (15-19)
    r_ms = {i: 2 if i < 8 else 0 for i in range(9)}
    total, sev, _, flag = score_phq9(r_ms)
    assert (total, sev, flag) == (16, "Moderately Severe", False)

    # Severe (20-27) + Item 9 safety flag
    r_sev = {i: 3 for i in range(9)}
    total, sev, _, flag = score_phq9(r_sev)
    assert (total, sev, flag) == (27, "Severe", True)


def test_gad7_deterministic_scoring_ranges():
    assert score_gad7({i: 0 for i in range(7)})[:2] == (0, "Minimal")
    assert score_gad7({i: 1 for i in range(7)})[:2] == (7, "Mild")
    assert score_gad7({i: 2 if i < 6 else 0 for i in range(7)})[:2] == (12, "Moderate")
    assert score_gad7({i: 3 for i in range(7)})[:2] == (21, "Severe")


def test_assessment_api_flow_and_item9_safety_signal(client):
    headers, _ = register_and_auth_headers(client, "screen@example.com", "Screening User")

    start = client.post("/api/assessments/start", headers=headers, json={"assessment_type": "PHQ-9"})
    assert start.status_code == 201
    aid = start.json()["id"]
    assert len(start.json()["questions"]) == 9

    # Cannot complete early
    early = client.post(f"/api/assessments/{aid}/complete", headers=headers)
    assert early.status_code == 400

    # Answer all 9 questions including item 9 = 1 (safety trigger)
    for idx in range(9):
        val = 1 if idx in (0, 1, 8) else 0
        ans = client.post(
            f"/api/assessments/{aid}/answer",
            headers=headers,
            json={"question_index": idx, "response_value": val},
        )
        assert ans.status_code == 200

    done = client.post(f"/api/assessments/{aid}/complete", headers=headers)
    assert done.status_code == 200
    body = done.json()
    assert body["status"] == "completed"
    assert body["total_score"] == 3
    assert body["severity_level"] == "Minimal"
    assert body["item9_flagged"] is True
    assert body["safety_alert"]["triggered"] is True
    assert any(r["contact"] == "14416" for r in body["safety_alert"]["resources"])

    # History reflects completed assessment
    hist = client.get("/api/assessments/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) == 1
    assert hist.json()[0]["total_score"] == 3
