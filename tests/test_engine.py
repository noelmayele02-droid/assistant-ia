import pytest

from flowpilot.engine import WorkflowEngine, WorkflowError


def test_runs_log_and_set_steps():
    workflow = {
        "name": "demo",
        "inputs": {"user": {"name": "Noel"}},
        "steps": [
            {"id": "hello", "type": "log", "message": "Hi {{ user.name }}"},
            {"id": "state", "type": "set", "key": "status", "value": "ready"},
            {"id": "done", "type": "log", "message": "{{ status }}"},
        ],
    }
    # This workflow contains no network actions, so exercise the engine's
    # successful execution path explicitly instead of relying on its safe default.
    result = WorkflowEngine().run(workflow, dry_run=False)
    assert result.status == "success"
    assert result.steps_completed == 3
    assert result.logs == ["Hi Noel", "ready"]
    assert result.context["status"] == "ready"


def test_dry_run_does_not_send_http_request():
    workflow = {
        "name": "network-preview",
        "steps": [{"id": "request", "type": "http", "url": "https://example.com"}],
    }
    result = WorkflowEngine().run(workflow, dry_run=True)
    assert result.status == "dry-run"
    assert result.logs == ["DRY RUN: GET https://example.com"]


def test_rejects_unknown_step_type():
    workflow = {"name": "bad", "steps": [{"id": "x", "type": "shell"}]}
    with pytest.raises(WorkflowError, match="Unsupported step type"):
        WorkflowEngine().validate(workflow)


def test_rejects_duplicate_ids():
    workflow = {
        "name": "bad",
        "steps": [
            {"id": "same", "type": "log", "message": "one"},
            {"id": "same", "type": "log", "message": "two"},
        ],
    }
    with pytest.raises(WorkflowError, match="Duplicate step id"):
        WorkflowEngine().validate(workflow)


def test_rejects_missing_template_variable():
    workflow = {"name": "bad", "steps": [{"id": "x", "type": "log", "message": "{{ missing }}"}]}
    with pytest.raises(WorkflowError, match="Unknown context variable"):
        WorkflowEngine().run(workflow)


def test_http_timeout_is_bounded():
    workflow = {
        "name": "bad-timeout",
        "steps": [{"id": "request", "type": "http", "url": "https://example.com", "timeout": 500}],
    }
    with pytest.raises(WorkflowError, match="timeout"):
        WorkflowEngine().validate(workflow)
