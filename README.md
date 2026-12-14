# FlowPilot

**A secure workflow automation studio with simulation-first execution, allowlisted HTTPS actions, and AI assistance.**

🌐 **Live website:** [Open FlowPilot](https://flowpilot-albertisaacnoelmayele-8658.vercel.app) · [API documentation](https://flowpilot-albertisaacnoelmayele-8658.vercel.app/docs)


FlowPilot runs declarative JSON workflows with predictable steps, structured results, and a dry-run mode. It is designed as a readable foundation for personal automation and AI-assisted workflows—not as an unrestricted code executor.

## Features

- Declarative JSON workflow definitions
- Built-in `log`, `set`, and `http` steps
- Variable interpolation using `{{ dotted.path }}`
- Dry-run mode for inspecting actions without making network requests
- Explicit HTTP method and timeout configuration
- Unit tests and continuous integration

## Requirements

- Python 3.11+
- No runtime dependencies

## Quick start

```bash
python -m pip install -e .
flowpilot validate examples/welcome.json
flowpilot run examples/welcome.json --dry-run
flowpilot run examples/welcome.json
```

## Workflow format

```json
{
  "name": "welcome",
  "steps": [
    {"id": "hello", "type": "log", "message": "Hello {{ user.name }}!"},
    {"id": "save", "type": "set", "key": "status", "value": "ready"}
  ],
  "inputs": {"user": {"name": "Noel"}}
}
```

Supported step types:

| Type | Required fields | Behavior |
| --- | --- | --- |
| `log` | `message` | Adds a rendered message to the run log |
| `set` | `key`, `value` | Stores a value in workflow context |
| `http` | `url` | Performs an HTTP request (skipped in dry-run) |

HTTP steps accept optional `method`, `headers`, `json`, and `timeout` fields. Only use URLs and endpoints you trust.

## Safety

- Workflows are data, never Python code.
- FlowPilot does not use `eval`, shell execution, or dynamic imports.
- HTTP requests are explicit and can be inspected with `--dry-run`.
- Network calls use a finite timeout.

## Development

```bash
python -m pip install -e ".[dev]"
pytest
```

## Workflow execution security\n\nSee [Workflow execution](docs/WORKFLOW_EXECUTION.md) for the live-execution kill switch, exact-host HTTPS allowlist, limits, and API examples. The browser interface defaults to simulation; `/api/run` always simulates for backward compatibility.\n\n## Optional AI assistant

FlowPilot also provides an optional AI helper for summarization, classification, and task extraction. It uses an OpenAI-compatible API and requires an API key configured on the server or shell environment. See [AI assistant setup](docs/AI_ASSISTANT.md). The hosted web interface exposes these tools through the Assistant IA panel. Gemini is the default provider (`FLOWPILOT_GEMINI_API_KEY`); OpenAI remains available with `FLOWPILOT_AI_PROVIDER=openai` and `FLOWPILOT_AI_API_KEY`. See [AI assistant setup](docs/AI_ASSISTANT.md) for configuration.

## Roadmap

See [GitHub issues](https://github.com/noelmayele02-droid/assistant-ia/issues) for planned improvements.

## License

MIT
