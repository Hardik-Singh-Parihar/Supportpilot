import base64
import json
from email.message import EmailMessage
from email.utils import parseaddr
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from app.config import settings

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_CREDENTIALS_PATH = BACKEND_DIR / "credentials.json"
DEFAULT_TOKEN_PATH = BACKEND_DIR / "token.json"


def get_allowed_senders() -> set[str]:
    return {
        s.strip().lower()
        for s in settings.allowed_senders.split(",")
        if s.strip()
    }


def get_gmail_service(
    credentials_path: Path = DEFAULT_CREDENTIALS_PATH,
    token_path: Path = DEFAULT_TOKEN_PATH,
) -> Any:
    """Authenticate with Gmail OAuth (gmail.modify) and return the API service."""
    creds: Credentials | None = None
    if settings.gmail_token_json:
        creds = Credentials.from_authorized_user_info(
            json.loads(settings.gmail_token_json), SCOPES
        )
    elif token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        elif settings.gmail_credentials_json:
            flow = InstalledAppFlow.from_client_config(
                json.loads(settings.gmail_credentials_json), SCOPES
            )
            creds = flow.run_local_server(port=0)
        else:
            if not credentials_path.exists():
                raise FileNotFoundError(
                    f"Missing {credentials_path}. Place Gmail OAuth credentials.json in backend/."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(credentials_path), SCOPES
            )
            creds = flow.run_local_server(port=0)
        if not settings.gmail_token_json:
            token_path.write_text(creds.to_json(), encoding="utf-8")

    return build("gmail", "v1", credentials=creds)


def is_allowed_message(
    headers: dict[str, str], own_email: str, allowed_senders: set[str]
) -> bool:
    """Return True if the message is from an allowed human sender."""
    lower_headers = {k.lower(): v for k, v in headers.items()}

    auto_submitted = lower_headers.get("auto-submitted", "").strip().lower()
    if auto_submitted and auto_submitted != "no":
        return False

    precedence = lower_headers.get("precedence", "").strip().lower()
    if precedence in {"bulk", "junk", "list"}:
        return False

    if "list-id" in lower_headers or "list-unsubscribe" in lower_headers:
        return False

    if lower_headers.get("return-path", "").strip() == "<>":
        return False

    _, sender_addr = parseaddr(lower_headers.get("from", ""))
    sender_lower = sender_addr.strip().lower()
    if not sender_lower:
        return False

    if any(
        bad in sender_lower
        for bad in ("noreply", "no-reply", "mailer-daemon", "postmaster")
    ):
        return False

    if own_email and sender_lower == own_email.strip().lower():
        return False

    if "*" in allowed_senders:
        return True

    if not allowed_senders or sender_lower not in allowed_senders:
        return False

    return True


def _decode_b64(data: str) -> str:
    return base64.urlsafe_b64decode(data.encode("utf-8")).decode(
        "utf-8", errors="replace"
    )


def _extract_body(payload: dict[str, Any]) -> str:
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return _decode_b64(payload["body"]["data"])

    for part in payload.get("parts", []):
        if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
            return _decode_b64(part["body"]["data"])
        nested = _extract_body(part)
        if nested:
            return nested

    if payload.get("body", {}).get("data"):
        return _decode_b64(payload["body"]["data"])
    return ""


def fetch_unread_messages(
    service: Any = None, max_results: int = 10
) -> list[dict[str, str]]:
    """Read unread inbox messages filtered by automated/no-reply/own/ALLOWED_SENDERS."""
    gmail = service or get_gmail_service()
    allowed = get_allowed_senders()

    profile = gmail.users().getProfile(userId="me").execute()
    own_email = profile.get("emailAddress", "")

    listing = (
        gmail.users()
        .messages()
        .list(userId="me", q="is:unread in:inbox", maxResults=max_results)
        .execute()
    )
    items = listing.get("messages", [])
    results: list[dict[str, str]] = []

    for item in items:
        msg = (
            gmail.users()
            .messages()
            .get(userId="me", id=item["id"], format="full")
            .execute()
        )
        payload = msg.get("payload", {})
        headers = {
            h["name"]: h["value"] for h in payload.get("headers", [])
        }
        if not is_allowed_message(headers, own_email, allowed):
            continue

        _, sender_addr = parseaddr(headers.get("From", ""))
        results.append(
            {
                "gmail_message_id": msg["id"],
                "gmail_thread_id": msg.get("threadId", ""),
                "sender": sender_addr.strip().lower(),
                "subject": headers.get("Subject", ""),
                "body": _extract_body(payload).strip(),
            }
        )

    return results


def send_reply(
    to: str,
    subject: str,
    body: str,
    thread_id: str = "",
    service: Any = None,
) -> dict[str, Any]:
    """Send a threaded email reply via Gmail API."""
    gmail = service or get_gmail_service()
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
    msg.set_content(body)

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
    payload: dict[str, Any] = {"raw": raw}
    if thread_id:
        payload["threadId"] = thread_id

    return gmail.users().messages().send(userId="me", body=payload).execute()
