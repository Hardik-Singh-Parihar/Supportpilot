from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_poll_requires_secret(monkeypatch) -> None:
    monkeypatch.setattr("app.main.settings.poll_secret", "top-secret")
    res = client.post("/poll")
    assert res.status_code == 401

    res_wrong = client.post("/poll", headers={"X-Poll-Secret": "wrong"})
    assert res_wrong.status_code == 401


def test_poll_success_and_duplicate_skip(monkeypatch) -> None:
    monkeypatch.setattr("app.main.settings.poll_secret", "top-secret")
    unread = [
        {
            "gmail_message_id": "gm-1",
            "gmail_thread_id": "th-1",
            "sender": "alice@example.com",
            "subject": "Delivery",
            "body": "How long does delivery take?",
        }
    ]

    with (
        patch("app.db.list_stuck_reply_ready_tickets", return_value=[]),
        patch("app.services.orchestrator.fetch_unread_messages", return_value=unread),
        patch("app.db.get_message_by_gmail_id", side_effect=[None, {"id": "m-1"}]),
        patch(
            "app.db.create_ticket",
            return_value={"id": "t-1", "status": "processing"},
        ),
        patch(
            "app.db.update_ticket",
            side_effect=lambda tid, data: {"id": tid, **data},
        ),
        patch("app.db.create_message", side_effect=lambda data: data),
        patch("app.db.create_agent_run", side_effect=lambda data: data),
        patch("app.db.is_agent_enabled", return_value=True),
        patch("app.db.count_ai_processed_today", return_value=0),
        patch("app.db.count_replies_to_sender_last_hour", return_value=0),
        patch("app.db.claim_ticket_for_reply", return_value=True),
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
        patch("app.services.orchestrator.send_reply", return_value={"id": "sent-1"}) as mock_send,
    ):
        res1 = client.post("/poll", headers={"X-Poll-Secret": "top-secret"})
        res2 = client.post("/poll", headers={"X-Poll-Secret": "top-secret"})

    assert res1.status_code == 200
    assert res1.json()["results"][0]["ticket"]["status"] == "replied"
    mock_send.assert_called_once()

    assert res2.status_code == 200
    assert res2.json()["results"][0]["skipped"] is True


def test_poll_send_error_marks_failed(monkeypatch) -> None:
    monkeypatch.setattr("app.main.settings.poll_secret", "top-secret")
    unread = [
        {
            "gmail_message_id": "gm-2",
            "gmail_thread_id": "th-2",
            "sender": "alice@example.com",
            "subject": "Delivery",
            "body": "How long does delivery take?",
        }
    ]

    with (
        patch("app.db.list_stuck_reply_ready_tickets", return_value=[]),
        patch("app.services.orchestrator.fetch_unread_messages", return_value=unread),
        patch("app.db.get_message_by_gmail_id", return_value=None),
        patch(
            "app.db.create_ticket",
            return_value={"id": "t-2", "status": "processing"},
        ),
        patch(
            "app.db.update_ticket",
            side_effect=lambda tid, data: {"id": tid, **data},
        ),
        patch("app.db.get_ticket", return_value={"id": "t-2", "status": "reply_ready"}),
        patch("app.db.create_message", side_effect=lambda data: data),
        patch("app.db.create_agent_run", side_effect=lambda data: data),
        patch("app.db.is_agent_enabled", return_value=True),
        patch("app.db.count_ai_processed_today", return_value=0),
        patch("app.db.count_replies_to_sender_last_hour", return_value=0),
        patch("app.db.claim_ticket_for_reply", return_value=True),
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
        patch(
            "app.services.orchestrator.send_reply",
            side_effect=RuntimeError("Gmail 500"),
        ),
    ):
        res = client.post("/poll", headers={"X-Poll-Secret": "top-secret"})

    assert res.status_code == 200
    result = res.json()["results"][0]
    assert result["failed"] is True
    assert result["ticket"]["status"] == "reply_ready"


def test_daily_ai_limit_escalates() -> None:
    from app.services.orchestrator import process_message

    with (
        patch("app.db.get_message_by_gmail_id", return_value=None),
        patch("app.db.create_ticket", return_value={"id": "t-10", "status": "processing"}),
        patch("app.db.update_ticket", side_effect=lambda tid, data: {"id": tid, **data}),
        patch("app.db.create_message", side_effect=lambda data: data),
        patch("app.db.create_agent_run", side_effect=lambda data: data),
        patch("app.db.is_agent_enabled", return_value=True),
        patch("app.db.count_ai_processed_today", return_value=0),
        patch("app.db.count_replies_to_sender_last_hour", return_value=0),
        patch("app.db.count_ai_processed_today", return_value=30),
    ):
        res = process_message("a@b.com", "Hi", "Help")

    assert res["escalated"] is True
    assert res["ticket"]["status"] == "awaiting_human"
    assert "30" in res["reason"]


def test_hourly_sender_limit_escalates() -> None:
    from app.services.orchestrator import process_message

    with (
        patch("app.db.get_message_by_gmail_id", return_value=None),
        patch("app.db.create_ticket", return_value={"id": "t-11", "status": "processing"}),
        patch("app.db.update_ticket", side_effect=lambda tid, data: {"id": tid, **data}),
        patch("app.db.create_message", side_effect=lambda data: data),
        patch("app.db.create_agent_run", side_effect=lambda data: data),
        patch("app.db.is_agent_enabled", return_value=True),
        patch("app.db.count_ai_processed_today", return_value=0),
        patch("app.db.count_replies_to_sender_last_hour", return_value=0),
        patch("app.db.count_ai_processed_today", return_value=0),
        patch("app.db.count_replies_to_sender_last_hour", return_value=3),
        patch(
            "app.services.orchestrator.classify_email",
            return_value={
                "intent": "question",
                "product": "delivery",
                "problem_type": "delay",
                "confidence": 0.95,
                "needs_human": False,
                "reason": "ok",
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
        res = process_message("a@b.com", "Hi", "How long does delivery take?", send_email=True)

    assert res["escalated"] is True
    assert res["ticket"]["status"] == "awaiting_human"
    assert "3" in res["reason"]


def test_poll_resends_stuck_ticket_without_ai(monkeypatch) -> None:
    monkeypatch.setattr("app.main.settings.poll_secret", "top-secret")
    stuck = [
        {
            "id": "t-stuck",
            "sender": "alice@example.com",
            "subject": "Delivery",
            "status": "reply_ready",
            "gmail_thread_id": "th-stuck",
        }
    ]

    with (
        patch("app.db.list_stuck_reply_ready_tickets", return_value=stuck),
        patch(
            "app.db.get_latest_outgoing_message",
            return_value={"body": "Delivery takes 3 to 7 business days."},
        ),
        patch(
            "app.db.get_latest_incoming_message",
            return_value={"gmail_message_id": "gm-stuck"},
        ),
        patch("app.db.count_replies_to_sender_last_hour", return_value=0),
        patch("app.db.create_agent_run", side_effect=lambda data: data),
        patch(
            "app.db.update_ticket",
            side_effect=lambda tid, data: {"id": tid, **data},
        ),
        patch("app.services.orchestrator.fetch_unread_messages", return_value=[]),
        patch("app.services.orchestrator.send_reply", return_value={"id": "s-1"}) as mock_send,
        patch("app.services.orchestrator.classify_email") as mock_classify,
    ):
        res = client.post("/poll", headers={"X-Poll-Secret": "top-secret"})

    assert res.status_code == 200
    assert res.json()["processed"] == 1
    assert res.json()["results"][0]["ticket"]["status"] == "replied"
    mock_send.assert_called_once()
    mock_classify.assert_not_called()


def test_poll_skips_simulated_reply_ready_ticket(monkeypatch) -> None:
    monkeypatch.setattr("app.main.settings.poll_secret", "top-secret")
    simulated = [
        {
            "id": "t-sim",
            "sender": "alice@example.com",
            "subject": "Sim",
            "status": "reply_ready",
            "gmail_thread_id": None,
        }
    ]

    with (
        patch("app.db.list_stuck_reply_ready_tickets", return_value=simulated),
        patch("app.services.orchestrator.fetch_unread_messages", return_value=[]),
        patch("app.services.orchestrator.send_reply") as mock_send,
    ):
        res = client.post("/poll", headers={"X-Poll-Secret": "top-secret"})

    assert res.status_code == 200
    assert res.json()["processed"] == 0
    mock_send.assert_not_called()


def test_poll_does_not_send_twice(monkeypatch) -> None:
    monkeypatch.setattr("app.main.settings.poll_secret", "top-secret")
    stuck = [
        {
            "id": "t-once",
            "sender": "alice@example.com",
            "subject": "Delivery",
            "status": "reply_ready",
            "gmail_thread_id": "th-once",
        }
    ]

    with (
        patch("app.db.list_stuck_reply_ready_tickets", side_effect=[stuck, []]),
        patch(
            "app.db.get_latest_outgoing_message",
            return_value={"body": "Delivery takes 3 to 7 business days."},
        ),
        patch(
            "app.db.get_latest_incoming_message",
            return_value={"gmail_message_id": "gm-once"},
        ),
        patch("app.db.count_replies_to_sender_last_hour", return_value=0),
        patch("app.db.create_agent_run", side_effect=lambda data: data),
        patch(
            "app.db.update_ticket",
            side_effect=lambda tid, data: {"id": tid, **data},
        ),
        patch("app.services.orchestrator.fetch_unread_messages", return_value=[]),
        patch("app.services.orchestrator.send_reply", return_value={"id": "s-2"}) as mock_send,
    ):
        res1 = client.post("/poll", headers={"X-Poll-Secret": "top-secret"})
        res2 = client.post("/poll", headers={"X-Poll-Secret": "top-secret"})

    assert res1.json()["processed"] == 1
    assert res2.json()["processed"] == 0
    mock_send.assert_called_once()
