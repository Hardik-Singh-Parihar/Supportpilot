import re
from typing import Any

PLACEHOLDER_PATTERNS = (
    r"\[[^\]]+\]",
    r"<[^>]+>",
    r"\{\{[^}]+\}\}",
    r"\b(TODO|TBD|INSERT_[A-Z0-9_]+)\b",
)

LINK_PATTERN = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)
AMOUNT_PATTERN = re.compile(
    r"(?:[$₹]\s*\d+(?:[.,]\d+)?|\b(?:rs\.?|inr|usd)\s*\d+(?:[.,]\d+)?)",
    re.IGNORECASE,
)


def check_reply_qa(reply: str, knowledge: str) -> dict[str, Any]:
    """Run deterministic QA checks on a drafted reply."""
    text = (reply or "").strip()
    if not text:
        return {"passed": False, "escalate": True, "reason": "Reply is empty"}

    if len(text) < 10 or len(text) > 2000:
        return {
            "passed": False,
            "escalate": True,
            "reason": f"Reply length {len(text)} is outside sensible bounds (10-2000)",
        }

    for pattern in PLACEHOLDER_PATTERNS:
        if re.search(pattern, text):
            return {
                "passed": False,
                "escalate": True,
                "reason": "Reply contains placeholder text",
            }

    kb_lower = knowledge.lower()
    for match in LINK_PATTERN.findall(text):
        if match.rstrip(".,!?)").lower() not in kb_lower:
            return {
                "passed": False,
                "escalate": True,
                "reason": f"Reply contains link not in business.md: {match}",
            }

    for match in AMOUNT_PATTERN.findall(text):
        if match.lower() not in kb_lower:
            return {
                "passed": False,
                "escalate": True,
                "reason": f"Reply contains amount not in business.md: {match}",
            }

    return {"passed": True, "escalate": False, "reason": ""}
