import hmac
import os
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from ai_agent.workflow import run_task


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

AGENT_API_KEY = os.environ["AGENT_API_KEY"]

app = FastAPI(title="Local AI Agent")


class TaskRequest(BaseModel):
    task: str = Field(min_length=1, max_length=10000)
    task_id: str | None = Field(default=None, min_length=1, max_length=100)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/tasks")
def create_task(
    request: TaskRequest,
    x_agent_token: str | None = Header(default=None, alias="X-Agent-Token"),
) -> dict:
    if x_agent_token is None or not hmac.compare_digest(
        x_agent_token,
        AGENT_API_KEY,
    ):
        raise HTTPException(status_code=401, detail="Invalid API token")

    task_id = request.task_id or str(uuid4())

    return run_task(
        task=request.task,
        task_id=task_id,
    )