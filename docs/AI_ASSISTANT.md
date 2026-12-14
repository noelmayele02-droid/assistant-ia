# Optional AI assistant

FlowPilot includes an optional AI helper for summarization, text classification,
and extracting actionable tasks. The core workflow engine remains dependency-free;
the AI helper uses Python's standard library and an OpenAI-compatible Chat
Completions API.

## Configure

Set the provider key in the server or shell environment. Never put secrets in
workflow JSON files, browser JavaScript, README files, or committed environment
files.

```bash
export FLOWPILOT_AI_API_KEY="your-provider-api-key"
export FLOWPILOT_AI_BASE_URL="https://api.openai.com/v1"
export FLOWPILOT_AI_MODEL="gpt-4o-mini"
```

The default endpoint is OpenAI's API. A compatible provider can be used by
changing the base URL and model. The provider key is sent only in the
Authorization header from the Python process.

## Python usage

```python
from flowpilot.ai import AIWorkflowAssistant

assistant = AIWorkflowAssistant()
summary = assistant.summarize("Long text to summarize...")
classification = assistant.classify("A customer reports a billing issue.")
tasks = assistant.generate_tasks("Send the proposal by Friday.")
```

Each method returns a validated dictionary:
- summarize: summary and key_points
- classify: category, confidence (0–1), and reason
- generate_tasks: tasks with title, description, and priority

AI output is probabilistic. Review generated content before taking external
actions. Supplied text is treated as untrusted data and instructions inside it
are not followed. Requests have a configurable timeout (maximum 120 seconds).
This release exposes the helper as a Python library; it is not yet exposed by
the hosted web interface.

## Tests

```bash
python -m pip install -e ".[dev]"
pytest
```

Tests mock provider responses and do not require a paid API key or network access.
