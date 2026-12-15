"""FlowPilot public web app and API."""
import os
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from typing import Literal

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from flowpilot.ai import AIError, AIWorkflowAssistant  # noqa: E402
from flowpilot.engine import WorkflowEngine, WorkflowError  # noqa: E402

VERSION = "0.3.0"
app = FastAPI(
    title="FlowPilot API",
    description="A secure, declarative workflow automation platform with dry-run, allowlisted HTTP execution and AI tools.",
    version=VERSION,
)
INDEX = ROOT / "index.html"
ABOUT = ROOT / "about.html"
CHAT = ROOT / "chat.html"
MAX_AI_TEXT_LENGTH = 12000
engine = WorkflowEngine()


class RunRequest(BaseModel):
    workflow: dict = Field(..., description="A FlowPilot workflow definition")
    dry_run: bool = True
    confirmation: str | None = None


class AITextRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_AI_TEXT_LENGTH)


class ChatMessage(BaseModel):
    role: Literal[\"user\", \"assistant\"]
    content: str = Field(..., min_length=1, max_length=MAX_AI_TEXT_LENGTH)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(..., min_length=1, max_length=20)


def get_ai_assistant() -> AIWorkflowAssistant:
    try:
        return AIWorkflowAssistant(timeout=25)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail="AI service configuration is invalid.") from exc


def run_ai_tool(method: str, text: str):
    if not text.strip():
        raise HTTPException(status_code=422, detail="Text must not be empty.")
    try:
        return getattr(get_ai_assistant(), method)(text)
    except AIError as exc:
        if "FLOWPILOT_GEMINI_API_KEY" in str(exc):
            raise HTTPException(status_code=503, detail="AI is not configured. Add FLOWPILOT_GEMINI_API_KEY to Production variables and redeploy.") from exc
        if "FLOWPILOT_AI_API_KEY" in str(exc):
            raise HTTPException(status_code=503, detail="AI is not configured. Add FLOWPILOT_AI_API_KEY to Production variables and redeploy.") from exc
        status = exc.status_code
        if status in (401, 403):
            raise HTTPException(status_code=503, detail="The AI provider rejected the API key. Verify the key and provider access.") from exc
        if status == 429:
            raise HTTPException(status_code=503, detail="The AI provider quota or rate limit was reached. Check provider usage limits.") from exc
        if status == 404:
            raise HTTPException(status_code=503, detail="The configured AI model or endpoint was not found. Check FLOWPILOT_AI_MODEL and FLOWPILOT_AI_BASE_URL.") from exc
        if status is not None and status >= 500:
            raise HTTPException(status_code=502, detail="The AI provider is temporarily unavailable. Please retry later.") from exc
        if status is not None:
            raise HTTPException(status_code=502, detail=f"The AI provider rejected the request (HTTP {status}).") from exc
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def execute_workflow(payload: RunRequest):
    try:
        engine.validate(payload.workflow)
        if not payload.dry_run:
            enabled = os.getenv("FLOWPILOT_LIVE_EXECUTION_ENABLED", "false").lower() == "true"
            if not enabled:
                raise HTTPException(status_code=403, detail="Live execution is disabled by the administrator. Enable FLOWPILOT_LIVE_EXECUTION_ENABLED only after configuring an HTTP host allowlist.")
            if payload.confirmation != "EXECUTE":
                raise HTTPException(status_code=400, detail="Explicit confirmation required: set confirmation to EXECUTE.")
        allowlist = {
            host.strip().lower().rstrip(".")
            for host in os.getenv("FLOWPILOT_HTTP_ALLOWLIST", "").split(",")
            if host.strip()
        }
        result = engine.run(payload.workflow, dry_run=payload.dry_run, allowed_http_hosts=allowlist)
        return {
            "workflow": result.workflow,
            "status": result.status,
            "mode": "simulation" if payload.dry_run else "live",
            "steps_completed": result.steps_completed,
            "logs": result.logs,
            "context": result.context,
        }
    except WorkflowError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/", response_class=HTMLResponse)
def home():
    if not INDEX.exists():
        return HTMLResponse("<h1>FlowPilot</h1><p>Interface file missing.</p>", status_code=500)
    return HTMLResponse(INDEX.read_text(encoding="utf-8"))


@app.get("/about.html", response_class=HTMLResponse)
def about():
    if not ABOUT.exists():
        return HTMLResponse("<h1>About page unavailable.</h1>", status_code=500)
    return HTMLResponse(ABOUT.read_text(encoding="utf-8"))


@app.get("/chat.html", response_class=HTMLResponse)
def chat_page():
    if not CHAT.exists():
        return HTMLResponse("<h1>Chat page unavailable.</h1>", status_code=500)
    return HTMLResponse(CHAT.read_text(encoding="utf-8"))


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "service": "FlowPilot API",
        "version": VERSION,
        "capabilities": {
            "workflow_validation": True,
            "dry_run": True,
            "live_http_execution": os.getenv("FLOWPILOT_LIVE_EXECUTION_ENABLED", "false").lower() == "true",
            "http_allowlist_configured": bool(os.getenv("FLOWPILOT_HTTP_ALLOWLIST", "").strip()),
            "ai_assistant": True,
        },
    }


@app.post("/api/validate")
def validate(payload: RunRequest):
    try:
        engine.validate(payload.workflow)
    except WorkflowError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"valid": True, "workflow": payload.workflow["name"], "steps": len(payload.workflow["steps"]), "version": VERSION}


@app.post("/api/run")
def run(payload: RunRequest):
    # Backwards-compatible endpoint: this route always simulates.
    payload.dry_run = True
    return execute_workflow(payload)


@app.post("/api/execute")
def execute(payload: RunRequest):
    return execute_workflow(payload)


@app.post("/api/ai/chat")
def ai_chat(payload: ChatRequest):
    transcript = "\\n".join(
        f"{message.role.upper()}: {message.content}" for message in payload.messages
    )
    return run_ai_tool("chat", transcript)


@app.post("/api/ai/summarize")
def ai_summarize(payload: AITextRequest):
    return run_ai_tool("summarize", payload.text)


@app.post("/api/ai/classify")
def ai_classify(payload: AITextRequest):
    return run_ai_tool("classify", payload.text)


@app.post("/api/ai/tasks")
def ai_tasks(payload: AITextRequest):
    return run_ai_tool("generate_tasks", payload.text)
