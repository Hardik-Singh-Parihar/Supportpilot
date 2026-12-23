import pytest

from app.config import settings
from app.db import create_ticket, delete_ticket, get_ticket


@pytest.mark.skipif(
    not settings.supabase_url or not settings.supabase_service_key,
    reason="SUPABASE_URL and SUPABASE_SERVICE_KEY must be set in backend/.env",
)
def test_save_and_read_ticket() -> None:
    created = create_ticket(
        {
            "sender": "test@example.com",
            "subject": "Test ticket",
            "status": "new",
        }
    )
    ticket_id = created["id"]
    try:
        fetched = get_ticket(ticket_id)
        assert fetched is not None
        assert fetched["id"] == ticket_id
        assert fetched["sender"] == "test@example.com"
        assert fetched["subject"] == "Test ticket"
        assert fetched["status"] == "new"
    finally:
        delete_ticket(ticket_id)
