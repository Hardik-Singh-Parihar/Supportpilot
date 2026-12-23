from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app import db
from app.auth import require_api_token

router = APIRouter(dependencies=[Depends(require_api_token)])


class AgentToggle(BaseModel):
    enabled: bool


@router.get("/agents")
def get_agents() -> list[dict[str, Any]]:
    return db.list_agents()


@router.patch("/agents/{name}")
def patch_agent(name: str, payload: AgentToggle) -> dict[str, Any]:
    return db.set_agent_enabled(name, payload.enabled)
