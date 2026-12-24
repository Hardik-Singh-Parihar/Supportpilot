from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_simulate_reply_ready(monkeypatch) -> None:
    monkeypatch.setattr("app.auth.settings.api_token", "test-token")
    created_messages = []
    created_runs = []

    with (
        patch("app.db.get_message_by_gmail_id", return_value=None),
        patch(
            "app.db.create_ticket",
            return_value={"id": "t-1", "status": "processing"},
        ),
        patch(
            "app.db.update_ticket",
            side_effect=lambda tid, data: {"id": tid, **data},
        ),
        patch(
            "app.db.create_message",
            side_effect=lambda data: created_messages.append(data) or data,
        ),
        patch(
            "app.db.create_agent_run",
            side_effect=lambda data: created_runs.append(data) or data,
        ),
        patch("app.db.is_agent_enabled", return_value=True),
        patch("app.db.count_ai_processed_today", return_value=0),
        patch(
            "app.services.orchestrator.classify_email",
            return_value={
                "intent": "question",
                "product": "delivery",
                "problem_type": "delay",
                "confidence": 0.95,
                "needs_human": False,
                "reason": "Delivery question",
            },
        ),
        patch(
            "app.services.orchestrator.draft_reply",
            return_value={
                "supported": True,
                "reply": "Delivery takes 3 to 7 business days.",
                "escalate": False,
                "reason": "",
            },
        ),
    ):
        res = client.post(
            "/simulate",
            headers={"Authorization": "Bearer test-token"},
            json={
                "sender": "user@example.com",
                "subject": "Delivery",
                "body": "How long does delivery take?",
            },
        )

    assert res.status_code == 200
    body = res.json()
    assert body["escalated"] is False
    assert body["ticket"]["status"] == "reply_ready"
    assert len(created_messages) == 2
    assert created_messages[0]["direction"] == "in"
    assert created_messages[1]["direction"] == "out"
    assert len(created_runs) == 4


def test_simulate_keyword_escalates(monkeypatch) -> None:
    monkeypatch.setattr("app.auth.settings.api_token", "test-token")
    created_runs = []

    with (
        patch("app.db.get_message_by_gmail_id", return_value=None),
        patch(
            "app.db.create_ticket",
            return_value={"id": "t-2", "status": "processing"},
        ),
        patch(
            "app.db.update_ticket",
            side_effect=lambda tid, data: {"id": tid, **data},
        ),
        patch("app.db.create_message", side_effect=lambda data: data),
        patch(
            "app.db.create_agent_run",
            side_effect=lambda data: created_runs.append(data) or data,
        ),
    ):
        res = client.post(
            "/simulate",
            headers={"Authorization": "Bearer test-token"},
            json={
                "sender": "user@example.com",
                "subject": "Angry",
                "body": "I will sue your company.",
            },
        )

    assert res.status_code == 200
    body = res.json()
    assert body["escalated"] is True
    assert body["ticket"]["status"] == "awaiting_human"
    assert len(created_runs) == 1
    assert created_runs[0]["agent"] == "escalate"
