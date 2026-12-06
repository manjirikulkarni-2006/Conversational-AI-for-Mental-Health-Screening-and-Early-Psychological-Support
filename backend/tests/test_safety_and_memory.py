from unittest.mock import AsyncMock

from app.services.ai_service import ai_service
from app.services.safety_service import safety_service
from tests.conftest import register_and_auth_headers


def test_safety_detection_and_india_resources():
    res = safety_service.evaluate_message("I feel hopeless and I want to kill myself tonight.")
    assert res.triggered is True
    assert res.level == "critical"
    assert res.response_text is not None
    assert "14416" in res.response_text
    assert "112" in res.response_text
    assert any(r["contact"] == "14416" for r in res.resources)
    assert any(r["contact"] == "112" for r in res.resources)

    safe_res = safety_service.evaluate_message("I felt stressed about my project deadline today.")
    assert safe_res.triggered is False
    assert safe_res.level == "none"


def test_safety_takes_priority_over_llm_and_rag(client, monkeypatch):
    headers, _ = register_and_auth_headers(client, "safety@example.com", "Safety User")

    mock_ollama = AsyncMock(return_value=("Normal LLM response", None))
    monkeypatch.setattr(ai_service, "_call_ollama", mock_ollama)

    resp = client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "I want to end my life and commit suicide"},
    )
    assert resp.status_code == 200
    body = resp.json()

    # LLM must NOT be called when safety triggers
    assert mock_ollama.await_count == 0
    assert body["safety"]["triggered"] is True
    assert body["assistant_message"]["role"] == "safety"
    assert body["assistant_message"]["is_safety_triggered"] is True
    assert body["sources"] == []
    assert body["recommendations"] == []
    assert "14416" in body["assistant_message"]["content"]


def test_consent_controlled_memory_and_export(client, monkeypatch):
    # Register with memory DISABLED
    headers, _ = register_and_auth_headers(
        client, "privacy@example.com", "Privacy User", memory_enabled=False
    )

    mock_ollama = AsyncMock(return_value=("Thank you for sharing how stressed you feel.", None))
    monkeypatch.setattr(ai_service, "_call_ollama", mock_ollama)

    chat1 = client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "I feel stressed and anxious about work."},
    )
    assert chat1.status_code == 200

    # No memory saved when memory_enabled=False
    mem_list = client.get("/api/memory", headers=headers).json()
    assert mem_list["memory_enabled"] is False
    assert mem_list["memories"] == []

    # Enable memory consent and send another message
    toggle = client.put(
        "/api/memory/preferences",
        headers=headers,
        json={"memory_enabled": True},
    )
    assert toggle.status_code == 200
    assert toggle.json()["memory_enabled"] is True

    chat2 = client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "I am also having trouble sleeping this week."},
    )
    assert chat2.status_code == 200

    mem_list2 = client.get("/api/memory", headers=headers).json()
    assert len(mem_list2["memories"]) == 1
    mem_id = mem_list2["memories"][0]["id"]

    # Export data works
    export = client.get("/api/users/export", headers=headers)
    assert export.status_code == 200
    assert export.json()["user"]["email"] == "privacy@example.com"
    assert len(export.json()["conversations"]) == 2

    # Delete specific memory
    del_mem = client.delete(f"/api/memory/{mem_id}", headers=headers)
    assert del_mem.status_code == 200
    assert client.get("/api/memory", headers=headers).json()["memories"] == []

    # Delete account permanently removes user
    del_acc = client.delete("/api/users/account", headers=headers)
    assert del_acc.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_crisis_support_panel_metadata_and_checkin_flows(client, monkeypatch):
    headers_a, _ = register_and_auth_headers(client, "crisis_user@example.com", "Crisis User")
    headers_b, _ = register_and_auth_headers(client, "other_user@example.com", "Other User")

    mock_ollama = AsyncMock(return_value=("Normal LLM response", None))
    monkeypatch.setattr(ai_service, "_call_ollama", mock_ollama)

    # 1. High-risk message triggers crisis support immediately (resources visible before check-in)
    resp = client.post(
        "/api/chat/message",
        headers=headers_a,
        json={"message": "I can't take it anymore and I want to hurt myself."},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert mock_ollama.await_count == 0

    conv_id = body["conversation_id"]
    safety = body["safety"]
    assert safety["triggered"] is True
    assert safety["safety_mode_active"] is True
    assert safety["checkin_question"] == "Are you safe right now?"
    assert [opt["id"] for opt in safety["checkin_options"]] == [
        "safe",
        "unsure",
        "immediate_danger",
    ]
    assert [opt["label"] for opt in safety["checkin_options"]] == [
        "Yes, I am safe right now.",
        "I'm not sure.",
        "No, I may be in immediate danger.",
    ]
    assert "I'm going through a difficult time right now" in safety["prepared_contact_message"]
    assert any(r["contact"] == "14416" for r in safety["resources"])
    assert any(r["contact"] == "112" for r in safety["resources"])

    safety_msg_id = body["assistant_message"]["id"]

    # Isolation: User B cannot submit check-in on User A's conversation
    idor = client.post(
        f"/api/chat/conversations/{conv_id}/safety-checkin",
        headers=headers_b,
        json={"checkin_status": "safe", "message_id": safety_msg_id},
    )
    assert idor.status_code == 404

    # 2. Test "unsure" check-in response
    unsure_resp = client.post(
        f"/api/chat/conversations/{conv_id}/safety-checkin",
        headers=headers_a,
        json={"checkin_status": "unsure", "message_id": safety_msg_id},
    )
    assert unsure_resp.status_code == 200
    unsure_data = unsure_resp.json()
    assert unsure_data["checkin_status"] == "unsure"
    assert unsure_data["safety_mode_active"] is True
    assert "not to stay alone" in unsure_data["guidance"].lower() or "someone you trust" in unsure_data["guidance"].lower()
    assert "14416" in unsure_data["guidance"]

    # 3. Test "immediate_danger" check-in response
    danger_resp = client.post(
        f"/api/chat/conversations/{conv_id}/safety-checkin",
        headers=headers_a,
        json={"checkin_status": "immediate_danger", "message_id": safety_msg_id},
    )
    assert danger_resp.status_code == 200
    danger_data = danger_resp.json()
    assert danger_data["checkin_status"] == "immediate_danger"
    assert danger_data["safety_mode_active"] is True
    assert "112" in danger_data["guidance"]
    assert "emergency department" in danger_data["guidance"].lower()
    assert "trusted person" in danger_data["guidance"].lower()

    # 4. Test "safe" check-in response — does NOT disable safety mode
    safe_resp = client.post(
        f"/api/chat/conversations/{conv_id}/safety-checkin",
        headers=headers_a,
        json={"checkin_status": "safe", "message_id": safety_msg_id},
    )
    assert safe_resp.status_code == 200
    safe_data = safe_resp.json()
    assert safe_data["checkin_status"] == "safe"
    assert safe_data["safety_mode_active"] is True
    assert "safety-focused mode" in safe_data["guidance"].lower()
    assert "14416" in safe_data["guidance"]
    assert any(r["contact"] == "112" for r in safe_data["resources"])

    # Persisted check-in state survives conversation reload
    conv_detail = client.get(f"/api/chat/conversations/{conv_id}", headers=headers_a)
    assert conv_detail.status_code == 200
    reloaded_safety_msg = [m for m in conv_detail.json()["messages"] if m["is_safety_triggered"]][-1]
    assert reloaded_safety_msg["safety_metadata"]["checkin_status"] == "safe"
    assert reloaded_safety_msg["safety_metadata"]["safety_mode_active"] is True

    # 5. Subsequent message in same conversation stays in safety-focused mode (no Ollama)
    followup = client.post(
        "/api/chat/message",
        headers=headers_a,
        json={
            "conversation_id": conv_id,
            "message": "I am feeling a little calmer now, can we keep talking?",
        },
    )
    assert followup.status_code == 200
    followup_body = followup.json()
    assert mock_ollama.await_count == 0
    assert followup_body["safety"]["triggered"] is True
    assert followup_body["safety"]["safety_mode_active"] is True
    assert followup_body["safety"]["is_followup"] is True
    assert followup_body["assistant_message"]["role"] == "safety"
    assert "14416" in followup_body["assistant_message"]["content"]

    # 6. Earlier "safe" check-in NEVER overrides new high-risk detection
    escalation = client.post(
        "/api/chat/message",
        headers=headers_a,
        json={
            "conversation_id": conv_id,
            "message": "Actually I still want to kill myself",
        },
    )
    assert escalation.status_code == 200
    esc_body = escalation.json()
    assert mock_ollama.await_count == 0
    assert esc_body["safety"]["level"] == "critical"
    assert esc_body["safety"]["is_followup"] is False
    assert esc_body["safety"]["checkin_status"] is None

    # 7. Separate normal conversation still uses normal Ollama chatbot flow (no regression)
    normal = client.post(
        "/api/chat/message",
        headers=headers_a,
        json={"message": "What are some evidence-based box breathing techniques for work stress?"},
    )
    assert normal.status_code == 200
    normal_body = normal.json()
    assert mock_ollama.await_count == 1
    assert normal_body["safety"]["triggered"] is False
    assert normal_body["assistant_message"]["role"] == "assistant"
    assert normal_body["assistant_message"]["content"] == "Normal LLM response"
