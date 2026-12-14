# FlowPilot 0.3 — Workflow execution

FlowPilot supports deterministic `log`, `set`, and `http` steps. The public web app always starts in simulation mode.

## Safe-by-default behavior

- `POST /api/run` is backwards-compatible and always simulates.
- `POST /api/execute` accepts `dry_run: true` for simulation.
- Live execution requires both the server-side feature flag and an explicit confirmation string.
- HTTP actions require HTTPS and an exact hostname match in the server allowlist.
- Resolved IP addresses must be public; redirects are not followed.
- HTTP methods are limited to GET, POST, PUT, PATCH, DELETE.
- Each workflow is limited to 50 steps, request bodies to 64 KB, responses to 256 KB, and HTTP timeouts to 20 seconds.

## Server configuration

Do not enable live execution until you have reviewed the destination systems and their permissions.

| Variable | Default | Purpose |
| --- | --- | --- |
| `FLOWPILOT_LIVE_EXECUTION_ENABLED` | `false` | Server-side live execution kill switch |
| `FLOWPILOT_HTTP_ALLOWLIST` | empty | Comma-separated exact hostnames, e.g. `hooks.example.com,api.example.com` |

Keep these variables in Vercel Production. Do not put credentials in workflow JSON or browser code. Use only narrowly scoped, low-privilege endpoints. Do not add broad domains such as public URL shorteners or user-controlled hosting.

## API

### Validate
`POST /api/validate`

```json
{"workflow":{"name":"demo","steps":[{"id":"hello","type":"log","message":"Hello"}]}}
```

### Simulate or execute
`POST /api/execute`

Simulation:
```json
{"workflow":{"name":"demo","steps":[{"id":"hello","type":"log","message":"Hello"}]},"dry_run":true}
```

Live execution (only after server configuration and explicit confirmation):
```json
{"workflow":{"name":"notify","steps":[{"id":"send","type":"http","method":"POST","url":"https://hooks.example.com/notify","json":{"event":"ready"}}]},"dry_run":false,"confirmation":"EXECUTE"}
```

Live HTTP execution is disabled by default. A browser toggle cannot override the server-side kill switch.
