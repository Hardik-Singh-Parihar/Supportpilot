from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.services.llm import LLMError, generate_json


def test_generate_json_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.llm.settings.gemini_api_key", "test-key")
    monkeypatch.setattr("app.services.llm.settings.gemini_model", "gemini-2.5-flash")

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text='{"intent": "question", "confidence": 0.95}'
    )

    with patch("app.services.llm.genai.Client", return_value=mock_client):
        result = generate_json("Classify this email")

    assert result == {"intent": "question", "confidence": 0.95}
    mock_client.models.generate_content.assert_called_once()


def test_generate_json_retries_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.llm.settings.gemini_api_key", "test-key")
    monkeypatch.setattr("app.services.llm.settings.gemini_model", "gemini-2.5-flash")

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        SimpleNamespace(text="not valid json"),
        SimpleNamespace(text='{"ok": true}'),
    ]

    with patch("app.services.llm.genai.Client", return_value=mock_client):
        result = generate_json("Return ok", max_retries=2)

    assert result == {"ok": True}
    assert mock_client.models.generate_content.call_count == 2


def test_generate_json_raises_after_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.llm.settings.gemini_api_key", "test-key")
    monkeypatch.setattr("app.services.llm.settings.gemini_model", "gemini-2.5-flash")

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = RuntimeError("API quota exceeded")

    with patch("app.services.llm.genai.Client", return_value=mock_client):
        with pytest.raises(LLMError, match="failed after 3 attempts"):
            generate_json("Return ok", max_retries=2)

    assert mock_client.models.generate_content.call_count == 3


def test_generate_json_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.llm.settings.gemini_api_key", "")
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        generate_json("Return ok")
