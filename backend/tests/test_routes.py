from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.services.orchestrator import process_message

client = TestClient(app)


def test_routes_require_bearer_token(monkeypatch) -> None:
    monkeypatch.setattr("app.auth.settings.api_token", "secret-token")

    assert client.get("/tickets").status_code == 401
    assert client.get("/runs").status_code == 401
    assert client.get("/agents").status_code == 401
    assert client.get("/health").status_code == 200


def test_tickets_runs_and_agents_routes(monkeypatch) -> None:
    monkeypatch.setattr("app.auth.settings.api_token", "secret-token")
    headers = {"Authorization": "Bearer secret-token"}

    with (
        patch("app.db.list_tickets", return_value=[{"id": "t-1"}]),
        patch("app.db.get_ticket_with_messages", return_value=None),
        patch("app.db.list_agent_runs", return_value=[{"id": "r-1"}]),
        patch("app.db.list_agents", return_value=[{"agent": "classify", "enabled": True}]),
        patch("app.db.set_agent_enabled", return_value={"agent": "classify", "enabled": False}),
    ):
        assert client.get("/tickets", headers=headers).json() == [{"id": "t-1"}]
        assert client.get("/tickets/missing", headers=headers).status_code == 404
        assert client.get("/runs", headers=headers).json() == [{"id": "r-1"}]
        assert client.get("/agents", headers=headers).json() == [
            {"agent": "classify", "enabled": True}
        ]
        patch_res = client.patch(
            "/agents/classify", json={"enabled": False}, headers=headers
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["enabled"] is False


def test_disabled_agent_causes_escalation() -> None:
    with (
        patch("app.db.get_message_by_gmail_id", return_value=None),
        patch(
            "app.db.create_ticket",
            return_value={"id": "t-3", "status": "processing"},
        ),
        patch(
            "app.db.update_ticket",
            side_effect=lambda tid, data: {"id": tid, **data},
        ),
        patch("app.db.create_message", side_effect=lambda data: data),
        patch("app.db.create_agent_run", side_effect=lambda data: data),
        patch("app.db.is_agent_enabled", return_value=False),
    ):
        result = process_message(
            sender="user@example.com",
            subject="Hours",
            body="When are you open?",
        )

    assert result["escalated"] is True
    assert result["ticket"]["status"] == "awaiting_human"
    assert "disabled" in result["reason"]
