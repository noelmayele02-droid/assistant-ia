"""FlowPilot public web app and API."""
from pathlib import Path
import re
import sys

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from flowpilot.ai import AIError, AIWorkflowAssistant  # noqa: E402

app = FastAPI(title="FlowPilot API", description="A safe, declarative workflow automation API with optional AI tools.", version="0.2.0")
INDEX = ROOT / "index.html"
MAX_AI_TEXT_LENGTH = 12000


class RunRequest(BaseModel):
    workflow: dict = Field(..., description="A FlowPilot workflow definition")
    dry_run: bool = True


class AITextRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_AI_TEXT_LENGTH)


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
            raise HTTPException(status_code=503, detail="AI is not configured yet. Add FLOWPILOT_GEMINI_API_KEY in Vercel Production variables, then redeploy.") from exc
        if "FLOWPILOT_AI_API_KEY" in str(exc):
            raise HTTPException(status_code=503, detail="AI is not configured yet. Add FLOWPILOT_AI_API_KEY in Vercel Production variables, then redeploy.") from exc
        status = exc.status_code
        if status in (401, 403):
            raise HTTPException(status_code=503, detail="The AI provider rejected the API key. Check that the key is valid, active, and belongs to an API account with access.") from exc
        if status == 429:
            raise HTTPException(status_code=503, detail="The AI provider quota or rate limit was reached. Check API billing, available credits, and usage limits.") from exc
        if status == 404:
            raise HTTPException(status_code=503, detail="The configured AI model or API endpoint was not found. Check FLOWPILOT_AI_MODEL and FLOWPILOT_AI_BASE_URL.") from exc
        if status is not None and status >= 500:
            raise HTTPException(status_code=502, detail="The AI provider is temporarily unavailable. Please retry later.") from exc
        if status is not None:
            raise HTTPException(status_code=502, detail=f"The AI provider rejected the request (HTTP {status}). Check the provider configuration.") from exc
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def validate_workflow(w):
    if not isinstance(w.get("name"), str) or not w["name"].strip():
        raise ValueError("Workflow requires a non-empty name.")
    steps = w.get("steps")
    if not isinstance(steps, list):
        raise ValueError("Workflow steps must be a list.")
    seen = set()
    for i, step in enumerate(steps):
        if not isinstance(step, dict) or not isinstance(step.get("id"), str) or not step["id"]:
            raise ValueError(f"Step {i} requires an id.")
        if step["id"] in seen:
            raise ValueError("Duplicate step id: " + step["id"])
        seen.add(step["id"])
        kind = step.get("type")
        if kind not in {"log", "set", "http"}:
            raise ValueError("Unsupported step type: " + str(kind))
        if kind == "log" and not isinstance(step.get("message"), str):
            raise ValueError("Log step requires a message.")
        if kind == "set" and (not isinstance(step.get("key"), str) or not step["key"]):
            raise ValueError("Set step requires a key.")
        if kind == "http" and not str(step.get("url", "")).startswith(("https://", "http://")):
            raise ValueError("HTTP step requires an http(s) URL.")


def render(value, context):
    if isinstance(value, str):
        def replace(match):
            current = context
            for part in match.group(1).split("."):
                if not isinstance(current, dict) or part not in current:
                    raise ValueError("Unknown context variable: " + match.group(1))
                current = current[part]
            return str(current)
        return re.sub(r"{{\\s*([a-zA-Z0-9_.-]+)\\s*}}", replace, value)
    return value


@app.get("/", response_class=HTMLResponse)
def home():
    if not INDEX.exists():
        return HTMLResponse("<h1>FlowPilot</h1><p>Interface file missing.</p>", status_code=500)
    return HTMLResponse(INDEX.read_text(encoding="utf-8"))


@app.get("/api/health")
def health():
    return {"ok": True, "service": "FlowPilot API", "version": "0.2.0"}


@app.post("/api/validate")
def validate(payload: RunRequest):
    try:
        validate_workflow(payload.workflow)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"valid": True, "workflow": payload.workflow["name"]}


@app.post("/api/run")
def run(payload: RunRequest):
    try:
        w = payload.workflow
        validate_workflow(w)
        context = dict(w.get("inputs", {}))
        logs = []
        for step in w["steps"]:
            kind = step["type"]
            if kind == "log":
                logs.append(render(step["message"], context))
            elif kind == "set":
                context[step["key"]] = render(step.get("value"), context)
            elif kind == "http":
                logs.append("DRY RUN: " + step.get("method", "GET").upper() + " " + step["url"])
        return {"workflow": w["name"], "status": "dry-run", "steps_completed": len(w["steps"]), "logs": logs, "context": context}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/ai/summarize")
def ai_summarize(payload: AITextRequest):
    return run_ai_tool("summarize", payload.text)


@app.post("/api/ai/classify")
def ai_classify(payload: AITextRequest):
    return run_ai_tool("classify", payload.text)


@app.post("/api/ai/tasks")
def ai_tasks(payload: AITextRequest):
    return run_ai_tool("generate_tasks", payload.text)
