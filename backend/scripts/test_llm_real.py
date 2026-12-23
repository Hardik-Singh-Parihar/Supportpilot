"""Small script to verify a real Gemini JSON call using backend/.env."""

from app.services.llm import generate_json

if __name__ == "__main__":
    result = generate_json(
        'Return a JSON object with a single key "ok" set to true.'
    )
    print("Gemini response:", result)
