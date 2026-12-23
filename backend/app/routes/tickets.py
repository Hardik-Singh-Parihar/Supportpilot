from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app import db
from app.auth import require_api_token

router = APIRouter(dependencies=[Depends(require_api_token)])


@router.get("/tickets")
def get_tickets() -> list[dict[str, Any]]:
    return db.list_tickets()


@router.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: str) -> dict[str, Any]:
    ticket = db.get_ticket_with_messages(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


@router.get("/runs")
def get_runs() -> list[dict[str, Any]]:
    return db.list_agent_runs()
