# Optional AI assistant

FlowPilot supports Google's Gemini API as its default provider and OpenAI as an optional alternative. The core workflow engine remains dependency-free; the AI helper uses Python's standard library.

## Configure Gemini (recommended free-tier option)

Create an API key in [Google AI Studio](https://aistudio.google.com/apikey), then add it to the server environment (for Vercel, Project → Settings → Environment Variables):

```bash
export FLOWPILOT_AI_PROVIDER="gemini"
export FLOWPILOT_GEMINI_API_KEY="your-google-ai-studio-key"
export FLOWPILOT_AI_MODEL="gemini-2.5-flash"
```

The default provider is Gemini. The key is sent only from the Python server in the `x-goog-api-key` header; never put it in browser JavaScript, workflow JSON, README files, or committed environment files. Gemini's free tier is subject to model, region, rate and usage limits and can change. It is not unlimited or guaranteed to remain free; check the current [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing) and [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits).

## Configure OpenAI instead

To keep using OpenAI, set:

```bash
export FLOWPILOT_AI_PROVIDER="openai"
export FLOWPILOT_AI_API_KEY="your-openai-api-key"
export FLOWPILOT_AI_MODEL="gpt-4o-mini"
```

You can also override the API endpoint with `FLOWPILOT_AI_BASE_URL` for compatible deployments. When switching providers, remove or replace the old provider's environment variables as appropriate.

## Vercel setup

Add the following variables to the Vercel project in the Production environment, then redeploy:

- `FLOWPILOT_AI_PROVIDER=gemini`
- `FLOWPILOT_GEMINI_API_KEY` = key created in Google AI Studio (keep it secret)
- `FLOWPILOT_AI_MODEL=gemini-2.5-flash`

Do not share the key in chat or commit it to GitHub. A successful deployment only confirms the build; verify the Assistant IA with a real request after setting the key. If Gemini returns HTTP 429, its free-tier quota or rate limit may have been reached.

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
- classify: category, confidence (0–1) and reason
- generate_tasks: tasks with title, description and priority

AI output is probabilistic. Review generated content before taking external actions. Supplied text is treated as untrusted data and instructions inside it are not followed. Requests have a configurable timeout (maximum 120 seconds).

## Tests

```bash
python -m pip install -e ".[dev]"
pytest
```

Tests mock provider responses and do not require a paid API key or network access.
