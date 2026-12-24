from datetime import datetime, timedelta, timezone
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


def update_ticket(ticket_id: str, data: dict[str, Any]) -> dict[str, Any]:
    res = get_supabase().table("tickets").update(data).eq("id", ticket_id).execute()
    return res.data[0]


def claim_ticket_for_reply(ticket_id: str) -> bool:
    """Atomically claim a ticket (processing -> reply_ready). Returns True if claimed."""
    res = (
        get_supabase()
        .table("tickets")
        .update({"status": "reply_ready"})
        .eq("id", ticket_id)
        .eq("status", "processing")
        .execute()
    )
    return bool(res.data)


def get_message_by_gmail_id(gmail_message_id: str) -> dict[str, Any] | None:
    res = (
        get_supabase()
        .table("messages")
        .select("*")
        .eq("gmail_message_id", gmail_message_id)
        .execute()
    )
    return res.data[0] if res.data else None


def create_message(data: dict[str, Any]) -> dict[str, Any]:
    res = get_supabase().table("messages").insert(data).execute()
    return res.data[0]


def create_agent_run(data: dict[str, Any]) -> dict[str, Any]:
    res = get_supabase().table("agent_runs").insert(data).execute()
    return res.data[0]


def is_agent_enabled(agent: str) -> bool:
    res = (
        get_supabase()
        .table("agent_settings")
        .select("enabled")
        .eq("agent", agent)
        .execute()
    )
    if not res.data:
        return True
    return bool(res.data[0]["enabled"])


def list_tickets() -> list[dict[str, Any]]:
    res = (
        get_supabase()
        .table("tickets")
        .select("*")
        .order("created_at", desc=True)
        .execute()
    )
    return res.data


def get_ticket_with_messages(ticket_id: str) -> dict[str, Any] | None:
    ticket = get_ticket(ticket_id)
    if not ticket:
        return None
    msgs = (
        get_supabase()
        .table("messages")
        .select("*")
        .eq("ticket_id", ticket_id)
        .order("created_at")
        .execute()
    )
    runs = (
        get_supabase()
        .table("agent_runs")
        .select("*")
        .eq("ticket_id", ticket_id)
        .order("created_at")
        .execute()
    )
    return {**ticket, "messages": msgs.data, "agent_runs": runs.data}


def list_agent_runs() -> list[dict[str, Any]]:
    res = (
        get_supabase()
        .table("agent_runs")
        .select("*")
        .order("created_at", desc=True)
        .execute()
    )
    return res.data


def list_agents() -> list[dict[str, Any]]:
    res = get_supabase().table("agent_settings").select("*").execute()
    return res.data


def set_agent_enabled(agent: str, enabled: bool) -> dict[str, Any]:
    res = (
        get_supabase()
        .table("agent_settings")
        .upsert({"agent": agent, "enabled": enabled}, on_conflict="agent")
        .execute()
    )
    return res.data[0]


def count_replies_to_sender_last_hour(sender: str) -> int:
    since = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    res = (
        get_supabase()
        .table("tickets")
        .select("id")
        .eq("sender", sender)
        .eq("status", "replied")
        .gte("updated_at", since)
        .execute()
    )
    return len(res.data)


def count_ai_processed_today() -> int:
    start_of_day = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    ).isoformat()
    res = (
        get_supabase()
        .table("agent_runs")
        .select("id")
        .eq("agent", "classify")
        .gte("created_at", start_of_day)
        .execute()
    )
    return len(res.data)


def list_stuck_reply_ready_tickets() -> list[dict[str, Any]]:
    res = (
        get_supabase()
        .table("tickets")
        .select("*")
        .eq("status", "reply_ready")
        .not_.is_("gmail_thread_id", "null")
        .neq("gmail_thread_id", "")
        .execute()
    )
    return res.data


def get_latest_outgoing_message(ticket_id: str) -> dict[str, Any] | None:
    res = (
        get_supabase()
        .table("messages")
        .select("*")
        .eq("ticket_id", ticket_id)
        .eq("direction", "out")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    return res.data[0] if res.data else None


def get_latest_incoming_message(ticket_id: str) -> dict[str, Any] | None:
    res = (
        get_supabase()
        .table("messages")
        .select("*")
        .eq("ticket_id", ticket_id)
        .eq("direction", "in")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    return res.data[0] if res.data else None
