from functools import lru_cache
from typing import Any

from supabase import Client, create_client

from app.config import settings


@lru_cache(maxsize=1)
def get_supabase() -> Client:
    if not settings.supabase_url or not settings.supabase_service_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_KEY must be set in backend/.env")
    return create_client(settings.supabase_url, settings.supabase_service_key)


def create_ticket(data: dict[str, Any]) -> dict[str, Any]:
    res = get_supabase().table("tickets").insert(data).execute()
    return res.data[0]


def get_ticket(ticket_id: str) -> dict[str, Any] | None:
    res = get_supabase().table("tickets").select("*").eq("id", ticket_id).execute()
    return res.data[0] if res.data else None


def delete_ticket(ticket_id: str) -> None:
    get_supabase().table("tickets").delete().eq("id", ticket_id).execute()
