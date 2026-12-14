"""Workflow validation and execution."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

_PLACEHOLDER = re.compile(r"{{\s*([a-zA-Z0-9_.-]+)\s*}}")


class WorkflowError(ValueError):
    """Raised when a workflow is invalid or a step cannot be executed."""


@dataclass
class RunResult:
    workflow: str
    status: str
    context: dict[str, Any]
    logs: list[str] = field(default_factory=list)
    steps_completed: int = 0


class WorkflowEngine:
    """Execute a small, explicit set of declarative workflow operations."""

    SUPPORTED_TYPES = {"log", "set", "http"}

    def validate(self, workflow: dict[str, Any]) -> None:
        if not isinstance(workflow, dict):
            raise WorkflowError("Workflow must be a JSON object.")
        if not isinstance(workflow.get("name"), str) or not workflow["name"].strip():
            raise WorkflowError("Workflow requires a non-empty 'name'.")
        steps = workflow.get("steps")
        if not isinstance(steps, list):
            raise WorkflowError("Workflow 'steps' must be a list.")

        seen_ids: set[str] = set()
        for index, step in enumerate(steps):
            if not isinstance(step, dict):
                raise WorkflowError(f"Step {index} must be an object.")
            step_id = step.get("id")
            if not isinstance(step_id, str) or not step_id.strip():
                raise WorkflowError(f"Step {index} requires a non-empty 'id'.")
            if step_id in seen_ids:
                raise WorkflowError(f"Duplicate step id: {step_id}")
            seen_ids.add(step_id)
            kind = step.get("type")
            if kind not in self.SUPPORTED_TYPES:
                raise WorkflowError(f"Unsupported step type in '{step_id}': {kind}")
            if kind == "log" and not isinstance(step.get("message"), str):
                raise WorkflowError(f"Step '{step_id}' requires a string message.")
            if kind == "set" and (not isinstance(step.get("key"), str) or not step["key"]):
                raise WorkflowError(f"Step '{step_id}' requires a non-empty key.")
            if kind == "http":
                url = step.get("url")
                if not isinstance(url, str) or not url.startswith(("https://", "http://")):
                    raise WorkflowError(f"Step '{step_id}' requires an http(s) URL.")
                timeout = step.get("timeout", 10)
                if not isinstance(timeout, (int, float)) or not 0 < timeout <= 60:
                    raise WorkflowError(f"Step '{step_id}' timeout must be between 0 and 60 seconds.")

    @staticmethod
    def _lookup(path: str, context: dict[str, Any]) -> Any:
        value: Any = context
        for part in path.split("."):
            if not isinstance(value, dict) or part not in value:
                raise WorkflowError(f"Unknown context variable: {path}")
            value = value[part]
        return value

    def _render(self, value: Any, context: dict[str, Any]) -> Any:
        if isinstance(value, str):
            def replace(match: re.Match[str]) -> str:
                found = self._lookup(match.group(1), context)
                return str(found)
            return _PLACEHOLDER.sub(replace, value)
        if isinstance(value, list):
            return [self._render(item, context) for item in value]
        if isinstance(value, dict):
            return {key: self._render(item, context) for key, item in value.items()}
        return value

    def run(self, workflow: dict[str, Any], *, dry_run: bool = False) -> RunResult:
        self.validate(workflow)
        context = dict(workflow.get("inputs", {}))
        logs: list[str] = []
        completed = 0

        for step in workflow["steps"]:
            kind = step["type"]
            if kind == "log":
                logs.append(str(self._render(step["message"], context)))
            elif kind == "set":
                context[step["key"]] = self._render(step.get("value"), context)
            elif kind == "http":
                request_data = {
                    "method": step.get("method", "GET").upper(),
                    "url": self._render(step["url"], context),
                }
                if dry_run:
                    logs.append(f"DRY RUN: {request_data['method']} {request_data['url']}")
                else:
                    body = step.get("json")
                    data = json.dumps(self._render(body, context)).encode() if body is not None else None
                    headers = self._render(step.get("headers", {}), context)
                    if data is not None:
                        headers.setdefault("Content-Type", "application/json")
                    request = urllib.request.Request(
                        request_data["url"], data=data, headers=headers,
                        method=request_data["method"],
                    )
                    try:
                        with urllib.request.urlopen(request, timeout=step.get("timeout", 10)) as response:
                            context[step["id"]] = {
                                "status": response.status,
                                "body": response.read(1_000_000).decode("utf-8", errors="replace"),
                            }
                    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                        raise WorkflowError(f"HTTP step '{step['id']}' failed: {exc}") from exc
            completed += 1

        return RunResult(
            workflow=workflow["name"], status="dry-run" if dry_run else "success",
            context=context, logs=logs, steps_completed=completed,
        )


def load_workflow(path: str) -> dict[str, Any]:
    """Load a workflow JSON file from disk."""
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        raise WorkflowError(f"Could not load workflow: {exc}") from exc
    if not isinstance(data, dict):
        raise WorkflowError("Workflow file must contain a JSON object.")
    return data
