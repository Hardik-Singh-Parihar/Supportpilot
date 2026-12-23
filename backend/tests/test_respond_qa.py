from unittest.mock import patch

from app.agents.qa import check_reply_qa
from app.agents.respond import draft_reply
from app.services.llm import LLMError

SAMPLE_KB = (
    "# Demo Store\n"
    "- Delivery takes 3 to 7 business days.\n"
    "- Support hours: Monday to Saturday, 10 AM to 6 PM IST.\n"
)


def test_draft_reply_supported() -> None:
    mock_resp = {
        "supported": True,
        "reply": "Delivery takes 3 to 7 business days.",
    }
    with patch("app.agents.respond.generate_json", return_value=mock_resp):
        res = draft_reply("Delivery time", "How long does delivery take?", SAMPLE_KB)

    assert res["supported"] is True
    assert res["escalate"] is False
    assert "3 to 7 business days" in res["reply"]


def test_draft_reply_unsupported_escalates() -> None:
    mock_resp = {"supported": False, "reply": ""}
    with patch("app.agents.respond.generate_json", return_value=mock_resp):
        res = draft_reply("Refund", "I want a refund.", SAMPLE_KB)

    assert res["supported"] is False
    assert res["escalate"] is True


def test_draft_reply_llm_error_escalates() -> None:
    with patch("app.agents.respond.generate_json", side_effect=LLMError("down")):
        res = draft_reply("Hours", "When are you open?", SAMPLE_KB)

    assert res["supported"] is False
    assert res["escalate"] is True


def test_qa_passes_valid_reply() -> None:
    res = check_reply_qa("Our delivery takes 3 to 7 business days.", SAMPLE_KB)
    assert res["passed"] is True
    assert res["escalate"] is False


def test_qa_fails_empty_and_short() -> None:
    assert check_reply_qa("", SAMPLE_KB)["escalate"] is True
    assert check_reply_qa("Hi", SAMPLE_KB)["escalate"] is True


def test_qa_fails_placeholders() -> None:
    res = check_reply_qa("Hello [Customer Name], delivery takes 3 days.", SAMPLE_KB)
    assert res["passed"] is False
    assert res["escalate"] is True


def test_qa_fails_invented_link_and_amount() -> None:
    link_res = check_reply_qa("Visit https://evil.example.com for help.", SAMPLE_KB)
    assert link_res["passed"] is False
    assert link_res["escalate"] is True

    amt_res = check_reply_qa("We will credit you $50 today.", SAMPLE_KB)
    assert amt_res["passed"] is False
    assert amt_res["escalate"] is True
