from fastapi import Header, HTTPException

from app.config import settings


def require_api_token(authorization: str | None = Header(default=None)) -> None:
    """Require Authorization: Bearer <API_TOKEN>."""
    if not settings.api_token or authorization != f"Bearer {settings.api_token}":
        raise HTTPException(status_code=401, detail="Unauthorized")
