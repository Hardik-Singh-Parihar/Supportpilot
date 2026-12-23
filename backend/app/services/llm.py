import json
from typing import Any

from google import genai
from google.genai import types

from app.config import settings


class LLMError(Exception):
    """Raised when the Gemini API call fails or returns invalid JSON."""


def generate_json(prompt: str, max_retries: int = 2) -> dict[str, Any]:
    """Call Gemini and return parsed JSON, retrying on transient or parse errors."""
    if not settings.gemini_api_key:
        raise LLMError("GEMINI_API_KEY is not set in backend/.env")
    if not settings.gemini_model:
        raise LLMError("GEMINI_MODEL is not set in backend/.env")

    client = genai.Client(api_key=settings.gemini_api_key)
    last_error: Exception | None = None

    for _ in range(max_retries + 1):
        try:
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                ),
            )
            if not response.text:
                raise LLMError("Gemini returned an empty response")
            return json.loads(response.text)
        except Exception as exc:
            last_error = exc

    raise LLMError(
        f"Gemini request failed after {max_retries + 1} attempts: {last_error}"
    ) from last_error
