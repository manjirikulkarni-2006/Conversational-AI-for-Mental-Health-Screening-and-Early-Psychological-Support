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
