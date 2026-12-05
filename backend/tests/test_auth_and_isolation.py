from tests.conftest import register_and_auth_headers


def test_registration_login_and_me(client):
    # Reject missing privacy consent
    bad_reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Aarav Sharma",
            "email": "aarav@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
            "privacy_consent": False,
        },
    )
    assert bad_reg.status_code == 422

    # Valid registration
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Aarav Sharma",
            "email": "aarav@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
            "privacy_consent": True,
            "memory_enabled": False,
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["email"] == "aarav@example.com"
    assert "access_token" in data

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "aarav@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login
    login = client.post(
        "/api/auth/login",
        json={"email": "aarav@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    # Protected route works with token, fails without
    assert client.get("/api/auth/me").status_code == 401
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "Aarav Sharma"


def test_user_data_isolation(client):
    headers_a, _ = register_and_auth_headers(client, "usera@example.com", "User A")
    headers_b, _ = register_and_auth_headers(client, "userb@example.com", "User B")

    # User A logs a mood and starts an assessment
    mood_resp = client.post(
        "/api/mood",
        headers=headers_a,
        json={"mood_label": "Anxious", "mood_score": 4, "triggers": ["Deadlines"]},
    )
    assert mood_resp.status_code == 201

    assess_resp = client.post(
        "/api/assessments/start",
        headers=headers_a,
        json={"assessment_type": "GAD-7"},
    )
    assert assess_resp.status_code == 201
    assess_id = assess_resp.json()["id"]

    # User B cannot see User A's mood or assessment
    b_moods = client.get("/api/mood/history", headers=headers_b)
    assert b_moods.status_code == 200
    assert b_moods.json() == []

    b_assess = client.get(f"/api/assessments/{assess_id}", headers=headers_b)
    assert b_assess.status_code == 404

    b_hist = client.get("/api/assessments/history", headers=headers_b)
    assert b_hist.status_code == 200
    assert b_hist.json() == []
