import base64
from unittest.mock import MagicMock

from app.services.gmail import fetch_unread_messages, is_allowed_message


def test_is_allowed_message_filters() -> None:
    allowed = {"alice@example.com"}

    assert is_allowed_message(
        {"From": "Alice <alice@example.com>"}, "me@store.com", allowed
    )
    assert not is_allowed_message(
        {"From": "no-reply@example.com"}, "me@store.com", allowed
    )
    assert not is_allowed_message(
        {"From": "alice@example.com", "Auto-Submitted": "auto-replied"},
        "me@store.com",
        allowed,
    )
    assert not is_allowed_message(
        {"From": "me@store.com"}, "me@store.com", allowed
    )
    assert not is_allowed_message(
        {"From": "stranger@example.com"}, "me@store.com", allowed
    )
    assert not is_allowed_message(
        {"From": "alice@example.com"}, "me@store.com", set()
    )
    assert is_allowed_message(
        {"From": "anyone@example.com"}, "me@store.com", {"*"}
    )
    assert not is_allowed_message(
        {"From": "anyone@example.com", "List-Id": "<list.example.com>"},
        "me@store.com",
        {"*"},
    )
    assert not is_allowed_message(
        {"From": "mailer-daemon@example.com", "Return-Path": "<>"},
        "me@store.com",
        {"*"},
    )


def test_fetch_unread_messages(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.gmail.settings.allowed_senders", "alice@example.com"
    )
    encoded_body = base64.urlsafe_b64encode(b"Where is my order?").decode("utf-8")

    mock_service = MagicMock()
    mock_service.users().getProfile().execute.return_value = {
        "emailAddress": "support@store.com"
    }
    mock_service.users().messages().list().execute.return_value = {
        "messages": [{"id": "m-1"}, {"id": "m-2"}]
    }
    mock_service.users().messages().get().execute.side_effect = [
        {
            "id": "m-1",
            "threadId": "th-1",
            "payload": {
                "mimeType": "text/plain",
                "headers": [
                    {"name": "From", "value": "alice@example.com"},
                    {"name": "Subject", "value": "Order status"},
                ],
                "body": {"data": encoded_body},
            },
        },
        {
            "id": "m-2",
            "threadId": "th-2",
            "payload": {
                "mimeType": "text/plain",
                "headers": [
                    {"name": "From", "value": "noreply@other.com"},
                    {"name": "Subject", "value": "Newsletter"},
                ],
                "body": {"data": encoded_body},
            },
        },
    ]

    messages = fetch_unread_messages(service=mock_service)
    assert len(messages) == 1
    assert messages[0]["gmail_message_id"] == "m-1"
    assert messages[0]["sender"] == "alice@example.com"
    assert messages[0]["body"] == "Where is my order?"
