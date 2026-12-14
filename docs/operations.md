# Operations and configuration

Run as a dedicated unprivileged account. A dedicated user will not automatically have access to the PM2 daemon, user Systemd services, or journal of another account. Missing permissions should be resolved with carefully scoped access, not by starting the server as root. The application will not change permissions or install system packages.

| Configuration key | Meaning |
|---|---|
| `services` | Explicit system `.service` names, read-only |
| `user_services` | Explicit user Systemd units, read-only unless separately allowlisted |
| `action_services` | Subset of `user_services`; allows restart, requires token |
| `docker` | Optional Docker inventory; uses current user's Docker access |
| `pm2` | Optional PM2 inventory; may initialize PM2 daemon |
| `ai_model` | Exact model ID available to the operator's OpenAI API account; empty disables AI |

Configuration is strict. Each unit list allows up to 30 entries. The API and CLI never execute arbitrary user-entered shell commands. When enabled, restarts operate on the account's own Systemd user manager, not system services. Only allowlist services you own and can safely restart. A restart can cause downtime. Docker and PM2 are read-only collectors; Docker socket access itself is highly privileged.

Environment variables: `OPENDEVOPS_TOKEN` (mandatory for the HTTP server; URL-safe ASCII, at least 24 characters), `OPENAI_API_KEY`, `OPENDEVOPS_AUDIT_PATH` (default `~/.local/state/opendevops/audit.jsonl`). Use a private config/environment file with mode 0600 if making the service persistent. Never commit credentials. A user service example is in `examples/opendevops.service`; edit its absolute paths before use and load via `systemctl --user daemon-reload` and `systemctl --user start opendevops`. A login/user systemd manager is required. No automatic setup modifies your server.

## Optional API

Set `ai_model` to an API model your account supports, and set `OPENAI_API_KEY` and `OPENDEVOPS_TOKEN` securely. The UI requires explicit consent before posting an anonymized snapshot to `https://api.openai.com/v1/responses`, with `store:false` and an output limit of 1,200 tokens (including reasoning tokens where applicable). No logs, full command outputs, names or hostnames are included. A minimum 30-second request cooldown is enforced. The provider's data handling policies still apply; `store:false` does not guarantee zero retention. Review data sensitivity and API billing. The local prompt export does not require an API key.

## Resource usage and limitations

CPU sampling takes 150 ms; snapshots are cached for 5 seconds; the UI polls every 10 seconds while visible. The background sampler records metrics and local alert transitions every 30 seconds after collection finishes. Default database: `~/.local/state/opendevops/history.sqlite3` (0600). Use `serve --history-path PATH` to select a private database or `serve --no-history` to disable sampling. History is pruned hourly to 30 days and chart responses are aggregated to at most 600 buckets. Samples are not backfilled when the service is stopped. Linux host metrics are not cgroup quota-aware; containerized deployments can report host resource totals. Network rates are bytes/second between samples across non-loopback interfaces; virtual interfaces may double count. Process CPU is a lifetime average, RSS includes shared pages, and unavailable processes may be omitted. Local alert events reflect sampled threshold changes, not continuous incident detection or external notifications. Journal excerpts are limited to 80 lines/24,000 characters; the redaction patterns are best-effort and not guaranteed. Audit JSONL is local, append-only from the app's perspective, not tamperproof, and should be rotated manually. Service state is not a full application health check.
