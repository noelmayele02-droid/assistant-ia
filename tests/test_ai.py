import io
import json
from unittest.mock import patch

import pytest

from flowpilot.ai import AIError, AIWorkflowAssistant


def openai_response(content):
    body = json.dumps({"choices": [{"message": {"content": json.dumps(content)}}]}).encode()
    return io.BytesIO(body)


def gemini_response(content):
    body = json.dumps({
        "candidates": [{"content": {"parts": [{"text": json.dumps(content)}]}}]
    }).encode()
    return io.BytesIO(body)


def test_gemini_is_default_and_uses_google_api_key_header():
    expected = {"summary": "Résumé", "key_points": ["Point"]}
    assistant = AIWorkflowAssistant(api_key="gemini-test")
    assert assistant.provider == "gemini"
    with patch("flowpilot.ai.urllib.request.urlopen", return_value=gemini_response(expected)) as call:
        result = assistant.summarize("Un texte.")
    request = call.call_args.args[0]
    assert request.full_url.endswith("/models/gemini-2.5-flash:generateContent")
    assert request.get_header("X-goog-api-key") == "gemini-test"
    assert result == expected


def test_openai_remains_available_as_explicit_option():
    expected = {"summary": "A short summary.", "key_points": ["Point one"]}
    assistant = AIWorkflowAssistant(api_key="openai-test", provider="openai")
    with patch("flowpilot.ai.urllib.request.urlopen", return_value=openai_response(expected)) as call:
        result = assistant.summarize("A useful paragraph.")
    request = call.call_args.args[0]
    assert request.full_url == "https://api.openai.com/v1/chat/completions"
    assert request.get_header("Authorization") == "Bearer openai-test"
    assert result == expected


def test_requires_gemini_key_by_default():
    with pytest.raises(AIError, match="FLOWPILOT_GEMINI_API_KEY"):
        AIWorkflowAssistant(api_key="").summarize("A paragraph.")


def test_rejects_unknown_provider():
    with pytest.raises(ValueError, match="FLOWPILOT_AI_PROVIDER"):
        AIWorkflowAssistant(api_key="test-key", provider="unknown")


def test_classify_rejects_confidence_out_of_range():
    assistant = AIWorkflowAssistant(api_key="test-key", provider="openai")
    bad = {"category": "support", "confidence": 1.5, "reason": "Support issue"}
    with patch("flowpilot.ai.urllib.request.urlopen", return_value=openai_response(bad)):
        with pytest.raises(AIError, match="invalid schema"):
            assistant.classify("I need help.")


def test_generate_tasks_accepts_empty_task_list():
    assistant = AIWorkflowAssistant(api_key="test-key")
    expected = {"tasks": []}
    with patch("flowpilot.ai.urllib.request.urlopen", return_value=gemini_response(expected)):
        assert assistant.generate_tasks("A general status update.") == expected


def test_rejects_empty_text_before_network_call():
    assistant = AIWorkflowAssistant(api_key="test-key")
    with patch("flowpilot.ai.urllib.request.urlopen") as call:
        with pytest.raises(ValueError, match="non-empty"):
            assistant.summarize("  ")
    call.assert_not_called()


def test_timeout_must_be_bounded():
    with pytest.raises(ValueError, match="timeout"):
        AIWorkflowAssistant(api_key="test-key", timeout=500)



def test_generate_workflow_returns_structured_safe_workflow():
    assistant = AIWorkflowAssistant(api_key="test-key")
    expected = {"workflow": {"name": "Daily digest", "inputs": {}, "steps": [{"id": "start", "type": "log", "message": "Prepare digest"}]}, "explanation": "A simple local workflow.", "warnings": ["No external action is executed."]}
    with patch("flowpilot.ai.urllib.request.urlopen", return_value=gemini_response(expected)):
        result = assistant.generate_workflow("Create a daily digest workflow.")
    assert result == expected


def test_generate_workflow_rejects_invalid_schema():
    assistant = AIWorkflowAssistant(api_key="test-key")
    invalid = {"workflow": [], "explanation": "bad", "warnings": []}
    with patch("flowpilot.ai.urllib.request.urlopen", return_value=gemini_response(invalid)):
        with pytest.raises(AIError, match="invalid schema"):
            assistant.generate_workflow("Make a workflow.")
