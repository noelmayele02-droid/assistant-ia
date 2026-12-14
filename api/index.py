"""FlowPilot public web app and API."""
from pathlib import Path
import re
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

app = FastAPI(title="FlowPilot API", description="A safe, declarative workflow automation API.", version="0.1.1")
INDEX = Path(__file__).resolve().parent.parent / "index.html"

class RunRequest(BaseModel):
    workflow: dict = Field(..., description="A FlowPilot workflow definition")
    dry_run: bool = True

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
        return re.sub(r"{{\s*([a-zA-Z0-9_.-]+)\s*}}", replace, value)
    return value

@app.get("/", response_class=HTMLResponse)
def home():
    if not INDEX.exists():
        return HTMLResponse("<h1>FlowPilot</h1><p>Interface file missing.</p>", status_code=500)
    return HTMLResponse(INDEX.read_text(encoding="utf-8"))

@app.get("/api/health")
def health():
    return {"ok": True, "service": "FlowPilot API", "version": "0.1.1"}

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
