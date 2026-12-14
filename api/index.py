"""Public HTTP API for FlowPilot, hosted as a Vercel Python function."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from flowpilot.engine import WorkflowEngine, WorkflowError

app = FastAPI(title="FlowPilot API", description="A safe, declarative workflow automation API.", version="0.1.0")

class RunRequest(BaseModel):
    workflow: dict = Field(..., description="A FlowPilot workflow definition")
    dry_run: bool = True

@app.get("/api/health")
def health():
    return {"ok": True, "service": "FlowPilot API", "version": "0.1.0"}

@app.post("/api/validate")
def validate(payload: RunRequest):
    try:
        WorkflowEngine().validate(payload.workflow)
    except WorkflowError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"valid": True, "workflow": payload.workflow["name"]}

@app.post("/api/run")
def run(payload: RunRequest):
    try:
        result = WorkflowEngine().run(payload.workflow, dry_run=payload.dry_run)
    except WorkflowError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "workflow": result.workflow,
        "status": result.status,
        "steps_completed": result.steps_completed,
        "logs": result.logs,
        "context": result.context,
    }
