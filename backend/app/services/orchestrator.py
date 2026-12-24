import logging
import time
from typing import Any

from app import db
from app.agents.classify import classify_email
from app.agents.escalate import check_escalation_keywords
from app.agents.qa import check_reply_qa
from app.agents.respond import draft_reply, load_knowledge
from app.config import settings
from app.services.gmail import fetch_unread_messages, send_reply

logger = logging.getLogger(__name__)


def _log_run(
    ticket_id: str,
    agent: str,
    status: str,
    decision: str,
    start_time: float,
    model: str | None = None,
    error: str | None = None,
) -> None:
    duration_ms = int((time.perf_counter() - start_time) * 1000)
    db.create_agent_run(
        {
            "ticket_id": ticket_id,
            "agent": agent,
            "status": status,
            "decision": decision,
            "model": model,
            "duration_ms": duration_ms,
            "error": error,
        }
    )


def _escalate(ticket_id: str, reason: str) -> dict[str, Any]:
    ticket = db.update_ticket(
        ticket_id, {"status": "awaiting_human", "escalation_reason": reason}
    )
    return {"ticket": ticket, "reply": None, "escalated": True, "reason": reason}


def process_message(
    sender: str,
    subject: str,
    body: str,
    gmail_message_id: str | None = None,
    gmail_thread_id: str | None = None,
    send_email: bool = False,
) -> dict[str, Any]:
    """Run the Section 7 pipeline for an incoming message."""
    if gmail_message_id and db.get_message_by_gmail_id(gmail_message_id):
        return {"skipped": True, "reason": "Duplicate gmail_message_id"}

    ticket = db.create_ticket(
        {
            "sender": sender,
            "subject": subject,
            "gmail_thread_id": gmail_thread_id,
            "status": "processing",
        }
    )
    ticket_id = ticket["id"]

    db.create_message(
        {
            "ticket_id": ticket_id,
            "gmail_message_id": gmail_message_id,
            "direction": "in",
            "body": body,
        }
    )

    # Step 2: Keyword rules
    t0 = time.perf_counter()
    keyword_reason = check_escalation_keywords(f"{subject}\n{body}")
    if keyword_reason:
        _log_run(ticket_id, "escalate", "escalated", keyword_reason, t0)
        return _escalate(ticket_id, keyword_reason)
    _log_run(ticket_id, "escalate", "passed", "no_keyword_match", t0)

    # Step 3 & 4: Classify
    if not db.is_agent_enabled("classify"):
        return _escalate(ticket_id, "classify agent is disabled")

    if db.count_ai_processed_today() >= 30:
        return _escalate(ticket_id, "Daily AI processing limit (30) reached")

    t0 = time.perf_counter()
    classification = classify_email(subject, body)
    db.update_ticket(
        ticket_id,
        {
            "intent": classification["intent"],
            "product": classification["product"],
            "problem_type": classification["problem_type"],
            "confidence": classification["confidence"],
        },
    )
    if classification["needs_human"]:
        _log_run(
            ticket_id,
            "classify",
            "escalated",
            classification["reason"],
            t0,
            model=settings.gemini_model,
        )
        return _escalate(ticket_id, classification["reason"])
    _log_run(
        ticket_id,
        "classify",
        "ok",
        classification["intent"],
        t0,
        model=settings.gemini_model,
    )

    # Step 5: Draft reply
    if not db.is_agent_enabled("respond"):
        return _escalate(ticket_id, "respond agent is disabled")

    kb = load_knowledge()
    t0 = time.perf_counter()
    draft = draft_reply(subject, body, kb)
    if draft["escalate"] or not draft["supported"]:
        _log_run(
            ticket_id,
            "respond",
            "escalated",
            draft["reason"],
            t0,
            model=settings.gemini_model,
        )
        return _escalate(ticket_id, draft["reason"])
    _log_run(
        ticket_id,
        "respond",
        "ok",
        "drafted",
        t0,
        model=settings.gemini_model,
    )

    # Step 6: QA
    t0 = time.perf_counter()
    qa = check_reply_qa(draft["reply"], kb)
    if not qa["passed"]:
        _log_run(ticket_id, "qa", "failed", qa["reason"], t0)
        return _escalate(ticket_id, qa["reason"])
    _log_run(ticket_id, "qa", "passed", "ok", t0)

    # Step 7: Claim, send (if send_email=True), save outgoing message
    if not send_email:
        db.create_message(
            {
                "ticket_id": ticket_id,
                "direction": "out",
                "body": draft["reply"],
            }
        )
        ticket = db.update_ticket(ticket_id, {"status": "reply_ready"})
        return {
            "ticket": ticket,
            "reply": draft["reply"],
            "escalated": False,
            "reason": "",
        }

    if db.count_replies_to_sender_last_hour(sender) >= 3:
        return _escalate(ticket_id, "Hourly reply limit (3) per sender reached")

    if not db.claim_ticket_for_reply(ticket_id):
        return {"skipped": True, "reason": "Ticket already claimed"}

    db.create_message(
        {
            "ticket_id": ticket_id,
            "direction": "out",
            "body": draft["reply"],
        }
    )
    return _send_ticket_reply(
        ticket_id=ticket_id,
        sender=sender,
        subject=subject,
        reply_text=draft["reply"],
        gmail_thread_id=gmail_thread_id or "",
        gmail_message_id=gmail_message_id or "",
    )


def _send_ticket_reply(
    ticket_id: str,
    sender: str,
    subject: str,
    reply_text: str,
    gmail_thread_id: str,
    gmail_message_id: str,
) -> dict[str, Any]:
    if db.count_replies_to_sender_last_hour(sender) >= 3:
        return _escalate(ticket_id, "Hourly reply limit (3) per sender reached")

    t0 = time.perf_counter()
    logger.info(
        "Sending reply for ticket=%s gmail_message_id=%s",
        ticket_id,
        gmail_message_id,
    )
    try:
        send_reply(
            to=sender,
            subject=subject,
            body=reply_text,
            thread_id=gmail_thread_id,
        )
    except Exception as exc:
        _log_run(ticket_id, "send", "failed", "send_error", t0, error=str(exc))
        ticket = db.get_ticket(ticket_id) or {
            "id": ticket_id,
            "status": "reply_ready",
        }
        return {
            "ticket": ticket,
            "reply": None,
            "escalated": False,
            "failed": True,
            "reason": f"Send error: {exc}",
        }

    logger.info(
        "Sent reply for ticket=%s gmail_message_id=%s",
        ticket_id,
        gmail_message_id,
    )
    _log_run(ticket_id, "send", "ok", "sent", t0)
    ticket = db.update_ticket(ticket_id, {"status": "replied"})
    return {
        "ticket": ticket,
        "reply": reply_text,
        "escalated": False,
        "reason": "",
    }


def resend_stuck_tickets() -> list[dict[str, Any]]:
    """Send replies for tickets stuck in reply_ready that have a gmail_thread_id."""
    results: list[dict[str, Any]] = []
    for ticket in db.list_stuck_reply_ready_tickets():
        thread_id = ticket.get("gmail_thread_id")
        if not thread_id:
            continue
        out_msg = db.get_latest_outgoing_message(ticket["id"])
        if not out_msg:
            continue
        in_msg = db.get_latest_incoming_message(ticket["id"])
        gmail_message_id = in_msg.get("gmail_message_id", "") if in_msg else ""
        results.append(
            _send_ticket_reply(
                ticket_id=ticket["id"],
                sender=ticket["sender"],
                subject=ticket["subject"],
                reply_text=out_msg["body"],
                gmail_thread_id=thread_id,
                gmail_message_id=gmail_message_id,
            )
        )
    return results


def poll_and_process(max_results: int = 10) -> dict[str, Any]:
    """Resend stuck reply_ready tickets, then fetch and process unread Gmail messages."""
    stuck_results = resend_stuck_tickets()
    messages = fetch_unread_messages(max_results=max_results)
    results = [
        process_message(
            sender=m["sender"],
            subject=m["subject"],
            body=m["body"],
            gmail_message_id=m["gmail_message_id"],
            gmail_thread_id=m["gmail_thread_id"],
            send_email=True,
        )
        for m in messages
    ]
    all_results = stuck_results + results
    return {"processed": len(all_results), "results": all_results}
