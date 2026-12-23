from unittest.mock import patch

from app.agents.classify import classify_email
from app.services.llm import LLMError


def test_classify_email_valid_high_confidence() -> None:
    mock_response = {
        "intent": "question",
        "product": "delivery",
        "problem_type": "delay",
        "confidence": 0.92,
        "needs_human": False,
        "reason": "Customer asks about a delayed delivery.",
    }
    with patch("app.agents.classify.generate_json", return_value=mock_response):
        result = classify_email("Late package", "Where is my order?")

    assert result["intent"] == "question"
    assert result["product"] == "delivery"
    assert result["problem_type"] == "delay"
    assert result["confidence"] == 0.92
    assert result["needs_human"] is False


def test_classify_email_low_confidence_sets_needs_human() -> None:
    mock_response = {
        "intent": "request",
        "product": "other",
        "problem_type": "other",
        "confidence": 0.55,
        "needs_human": False,
        "reason": "Unclear request.",
    }
    with patch("app.agents.classify.generate_json", return_value=mock_response):
        result = classify_email("Help", "Something is off.")

    assert result["needs_human"] is True


def test_classify_email_invalid_value_sets_needs_human() -> None:
    mock_response = {
        "intent": "invalid_intent",
        "product": "order",
        "problem_type": "refund",
        "confidence": 0.95,
        "needs_human": False,
        "reason": "Bad enum.",
    }
    with patch("app.agents.classify.generate_json", return_value=mock_response):
        result = classify_email("Refund", "I want a refund.")

    assert result["needs_human"] is True
    assert result["intent"] == "other"
    assert result["confidence"] == 0.0


def test_classify_email_llm_error_sets_needs_human() -> None:
    with patch(
        "app.agents.classify.generate_json", side_effect=LLMError("API down")
    ):
        result = classify_email("Login", "Cannot log in.")

    assert result["needs_human"] is True
    assert "Classification failed" in result["reason"]
