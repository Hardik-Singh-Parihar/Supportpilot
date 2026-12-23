from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.auth import require_api_token
from app.config import settings
from app.routes import agents, tickets
from app.services.orchestrator import poll_and_process, process_message

app = FastAPI(title="SupportPilot API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tickets.router)
app.include_router(agents.router)


class SimulateRequest(BaseModel):
    sender: str = "customer@example.com"
    subject: str
    body: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/simulate", dependencies=[Depends(require_api_token)])
def simulate(payload: SimulateRequest) -> dict[str, Any]:
    return process_message(
        sender=payload.sender,
        subject=payload.subject,
        body=payload.body,
    )


@app.post("/poll")
def poll(
    authorization: str | None = Header(default=None),
    x_poll_secret: str | None = Header(default=None),
) -> dict[str, Any]:
    secret = settings.poll_secret
    if not secret:
        raise HTTPException(status_code=401, detail="POLL_SECRET not configured")
    if x_poll_secret != secret and authorization != f"Bearer {secret}":
        raise HTTPException(status_code=401, detail="Unauthorized")
    return poll_and_process()
