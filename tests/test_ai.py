import io
import json
from unittest.mock import patch
import pytest
from flowpilot.ai import AIError, AIWorkflowAssistant

def provider_response(content):
    body = json.dumps({"choices": [{"message": {"content": json.dumps(content)}}]}).encode()
    return io.BytesIO(body)

def test_requires_api_key():
    with pytest.raises(AIError, match="FLOWPILOT_AI_API_KEY"):
        AIWorkflowAssistant(api_key="").summarize("A paragraph.")

def test_summarize_uses_provider_and_validates_result():
    assistant = AIWorkflowAssistant(api_key="test-key")
    expected = {"summary": "A short summary.", "key_points": ["Point one"]}
    with patch("flowpilot.ai.urllib.request.urlopen", return_value=provider_response(expected)) as call:
        result = assistant.summarize("A useful paragraph.")
    assert result == expected
    request = call.call_args.args[0]
    assert request.full_url == "https://api.openai.com/v1/chat/completions"
    assert request.get_header("Authorization") == "Bearer test-key"

def test_classify_rejects_confidence_out_of_range():
    assistant = AIWorkflowAssistant(api_key="test-key")
    bad = {"category": "support", "confidence": 1.5, "reason": "Support issue"}
    with patch("flowpilot.ai.urllib.request.urlopen", return_value=provider_response(bad)):
        with pytest.raises(AIError, match="invalid schema"):
            assistant.classify("I need help.")

def test_generate_tasks_accepts_empty_task_list():
    assistant = AIWorkflowAssistant(api_key="test-key")
    expected = {"tasks": []}
    with patch("flowpilot.ai.urllib.request.urlopen", return_value=provider_response(expected)):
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
