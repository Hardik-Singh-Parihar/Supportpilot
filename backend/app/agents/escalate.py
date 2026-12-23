import re

ESCALATION_RULES: dict[str, tuple[str, ...]] = {
    "legal_threat": (
        "sue",
        "lawsuit",
        "legal action",
        "lawyer",
        "attorney",
        "court",
        "litigation",
    ),
    "safety_issue": (
        "safety",
        "injury",
        "injured",
        "hurt",
        "burn",
        "burned",
        "fire",
        "smoke",
        "shock",
        "electric shock",
        "hazard",
        "dangerous",
        "recall",
    ),
    "fraud_or_security": (
        "fraud",
        "scam",
        "hacked",
        "hack",
        "breach",
        "unauthorized",
        "stolen",
        "phishing",
        "identity theft",
        "compromised",
    ),
}


def check_escalation_keywords(text: str) -> str | None:
    """Return an escalation reason if text matches a whole-word/phrase rule, else None."""
    if not text:
        return None

    for category, phrases in ESCALATION_RULES.items():
        for phrase in phrases:
            pattern = rf"\b{re.escape(phrase)}\b"
            if re.search(pattern, text, flags=re.IGNORECASE):
                return f"Matched {category} keyword: '{phrase}'"

    return None
