"""Secure workflow validation and execution engine."""
from __future__ import annotations

import ipaddress
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any

_PLACEHOLDER = re.compile(r"{{\\s*([a-zA-Z0-9_.-]+)\\s*}}")


class WorkflowError(ValueError):
    """Raised when a workflow is invalid or a step cannot be executed."""


@dataclass
class RunResult:
    workflow: str
    status: str
    context: dict[str, Any]
    logs: list[str] = field(default_factory=list)
    steps_completed: int = 0


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class WorkflowEngine:
    """Execute explicit declarative steps; live HTTP requires a host allowlist."""

    SUPPORTED_TYPES = {"log", "set", "http"}
    MAX_STEPS = 50
    MAX_RESPONSE_BYTES = 256_000
    ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}

    def validate(self, workflow: dict[str, Any]) -> None:
        if not isinstance(workflow, dict):
            raise WorkflowError("Workflow must be a JSON object.")
        if not isinstance(workflow.get("name"), str) or not workflow["name"].strip():
            raise WorkflowError("Workflow requires a non-empty 'name'.")
        steps = workflow.get("steps")
        if not isinstance(steps, list):
            raise WorkflowError("Workflow 'steps' must be a list.")
        if len(steps) > self.MAX_STEPS:
            raise WorkflowError(f"A workflow may contain at most {self.MAX_STEPS} steps.")
        if not isinstance(workflow.get("inputs", {}), dict):
            raise WorkflowError("Workflow inputs must be a JSON object.")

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
                if not isinstance(url, str):
                    raise WorkflowError(f"Step '{step_id}' requires a URL.")
                parsed = urllib.parse.urlsplit(url)
                if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                    raise WorkflowError(f"Step '{step_id}' must use an HTTPS URL without embedded credentials.")
                method = step.get("method", "GET")
                if not isinstance(method, str) or method.upper() not in self.ALLOWED_METHODS:
                    raise WorkflowError(f"Step '{step_id}' uses an unsupported HTTP method.")
                timeout = step.get("timeout", 10)
                if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout <= 20:
                    raise WorkflowError(f"Step '{step_id}' timeout must be between 0 and 20 seconds.")
                if not isinstance(step.get("headers", {}), dict):
                    raise WorkflowError(f"Step '{step_id}' headers must be an object.")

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
            return _PLACEHOLDER.sub(lambda m: str(self._lookup(m.group(1), context)), value)
        if isinstance(value, list):
            return [self._render(item, context) for item in value]
        if isinstance(value, dict):
            return {key: self._render(item, context) for key, item in value.items()}
        return value

    @staticmethod
    def _check_live_target(url: str, allowed_hosts: set[str]) -> None:
        parsed = urllib.parse.urlsplit(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        if parsed.scheme != "https" or not host or host not in allowed_hosts:
            raise WorkflowError(
                f"Live HTTP target is not in the configured allowlist "
                f"(FLOWPILOT_HTTP_ALLOWLIST): {host or 'invalid host'}."
            )
        try:
            addresses = {item[4][0] for item in socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)}
            if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
                raise WorkflowError("Live HTTP target resolves to a non-public IP address.")
        except socket.gaierror as exc:
            raise WorkflowError("Live HTTP target hostname could not be resolved.") from exc

    def run(self, workflow: dict[str, Any], *, dry_run: bool = True,
            allowed_http_hosts: set[str] | None = None) -> RunResult:
        self.validate(workflow)
        context = dict(workflow.get("inputs", {}))
        logs: list[str] = []
        completed = 0
        allowed = {host.lower().strip().rstrip(".") for host in (allowed_http_hosts or set()) if host.strip()}

        for step in workflow["steps"]:
            kind = step["type"]
            if kind == "log":
                logs.append(str(self._render(step["message"], context)))
            elif kind == "set":
                context[step["key"]] = self._render(step.get("value"), context)
            elif kind == "http":
                method = step.get("method", "GET").upper()
                url = self._render(step["url"], context)
                if dry_run:
                    logs.append(f"DRY RUN: {method} {url}")
                else:
                    self._check_live_target(url, allowed)
                    body = step.get("json")
                    data = json.dumps(self._render(body, context)).encode("utf-8") if body is not None else None
                    if data is not None and len(data) > 64_000:
                        raise WorkflowError("HTTP request body exceeds 64 KB.")
                    headers = self._render(step.get("headers", {}), context)
                    if any(str(key).lower() in {"host", "content-length", "connection"} for key in headers):
                        raise WorkflowError("Host, Content-Length and Connection headers are managed by FlowPilot.")
                    if data is not None:
                        headers.setdefault("Content-Type", "application/json")
                    request = urllib.request.Request(url, data=data, headers=headers, method=method)
                    opener = urllib.request.build_opener(_NoRedirect())
                    try:
                        with opener.open(request, timeout=step.get("timeout", 10)) as response:
                            raw = response.read(self.MAX_RESPONSE_BYTES + 1)
                            if len(raw) > self.MAX_RESPONSE_BYTES:
                                raise WorkflowError("HTTP response exceeds 256 KB.")
                            context[step["id"]] = {
                                "status": response.status,
                                "body": raw.decode("utf-8", errors="replace"),
                            }
                            logs.append(f"{method} {urllib.parse.urlsplit(url).hostname}: HTTP {response.status}")
                    except urllib.error.HTTPError as exc:
                        raise WorkflowError(f"HTTP step '{step['id']}' returned HTTP {exc.code}; redirects are not followed.") from exc
                    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
                        raise WorkflowError(f"HTTP step '{step['id']}' failed: {type(exc).__name__}.") from exc
            completed += 1

        return RunResult(workflow=workflow["name"], status="dry-run" if dry_run else "success",
                         context=context, logs=logs, steps_completed=completed)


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
