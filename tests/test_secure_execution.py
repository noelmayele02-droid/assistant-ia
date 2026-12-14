from unittest.mock import patch

import pytest

from flowpilot.engine import WorkflowEngine, WorkflowError


def http_workflow(url="https://hooks.example.com/notify"):
    return {
        "name": "http-demo",
        "steps": [{"id": "notify", "type": "http", "url": url, "method": "POST",
                   "json": {"message": "hello"}}],
    }


def test_live_http_requires_exact_allowlisted_host():
    engine = WorkflowEngine()
    with pytest.raises(WorkflowError, match="allowlist"):
        engine.run(http_workflow(), dry_run=False, allowed_http_hosts={"other.example.com"})


def test_live_http_rejects_private_dns_resolution():
    engine = WorkflowEngine()
    private_record = [(None, None, None, None, ("127.0.0.1", 443))]
    with patch("flowpilot.engine.socket.getaddrinfo", return_value=private_record):
        with pytest.raises(WorkflowError, match="non-public"):
            engine._check_live_target("https://hooks.example.com/notify", {"hooks.example.com"})


def test_live_http_requires_https():
    with pytest.raises(WorkflowError, match="HTTPS"):
        WorkflowEngine().validate(http_workflow("http://hooks.example.com/notify"))


def test_workflow_step_limit_is_enforced():
    workflow = {"name": "large", "steps": [
        {"id": f"step-{i}", "type": "log", "message": "ok"} for i in range(51)
    ]}
    with pytest.raises(WorkflowError, match="at most 50"):
        WorkflowEngine().validate(workflow)


def test_dry_run_never_requires_allowlist():
    result = WorkflowEngine().run(http_workflow(), dry_run=True)
    assert result.status == "dry-run"
    assert result.logs == ["DRY RUN: POST https://hooks.example.com/notify"]
