<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
    <img src="docs/assets/logo-light.svg" alt="OpenDevOps AI" width="520">
  </picture>
</p>

[![CI](https://github.com/victorftww/opendevops-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/victorftww/opendevops-ai/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/victorftww/opendevops-ai?include_prereleases)](https://github.com/victorftww/opendevops-ai/releases) [![MIT](https://img.shields.io/badge/license-MIT-22c55e)](LICENSE) ![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB) ![Status](https://img.shields.io/badge/status-public%20beta-orange)

# OpenDevOps AI

**A local-first Linux operations console for independent developers and AI-assisted debugging.**

[Português (Brasil)](README.pt-BR.md) · [Security](SECURITY.md) · [Roadmap](docs/roadmap.md) · [Contributing](CONTRIBUTING.md)

OpenDevOps AI addresses a narrow problem: when several applications share a small VPS, developers need to know what is healthy, what is failing, and what evidence to give an AI coding agent — without granting that agent shell or root access. This is an independent community project, not affiliated with OpenAI. Early release: v0.4.0-beta.2.

## Demo

![Monitoring dashboard with synthetic data](docs/assets/dashboard-demo.png)

*Screenshot of the beta frontend using mocked API responses. Not a live server.*

![Example project catalog](docs/assets/projects-demo.png)

**Initial validation:** 30 automated tests passed on an Ubuntu 24.04 VPS; initial CI passed on Python 3.10–3.13. The pilot recorded approximately 15 MiB of systemd-accounted memory; this is not a standardized benchmark.

## Features

- Real Linux CPU, memory, swap, root filesystem, uptime and load measurements, with a live browser dashboard and persistent chart.
- Local SQLite history sampled every 30 seconds even without an open browser, 30-day retention, bounded chart aggregation, network rates and top processes. Local alert transitions and recovery history.
- Configurable read-only Systemd inspection, plus optional Docker and PM2 inventory under the current user's permissions.
- Bounded journal excerpts with best-effort secret masking; always review before sharing.
- Local threshold-based diagnostics, JSON export, and a compact diagnostic prompt with service names removed. No network calls by default.
- Optional OpenAI Responses API diagnosis, explicitly approved per request; no model output is executed. The model and API key are operator-supplied. API billing is separate.
- Explicitly allowlisted **user-level** Systemd restarts only, disabled by default, with token authentication, confirmation, cooldown and local audit trail.
- English and Brazilian Portuguese dashboard labels, no frontend build or external runtime dependencies.

## Quick start (Linux, Python 3.10+)

Run as a normal, non-root user. The source works directly without pip installation:

```bash
git clone https://github.com/victorftww/opendevops-ai.git
cd opendevops-ai
export OPENDEVOPS_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
# Display privately for browser sign-in; do not share or record it.
printf '%s\n' "$OPENDEVOPS_TOKEN"
python3 -m opendevops --config examples/config.json serve
```

Open `http://127.0.0.1:8765`. The example lists nginx and PostgreSQL even if not installed; edit the JSON to match your actual service names. Unknown/unavailable services are not treated as healthy.

From a remote machine, create an SSH tunnel (replace the placeholders):

```bash
ssh -N -L 8765:127.0.0.1:8765 USER@SERVER_IP
```

Then open the same local URL. Do not expose the HTTP server to the public internet or run it behind a public reverse proxy. The dashboard binds to loopback and refuses root execution. The HTTP server requires a strong token (at least 24 URL-safe ASCII characters); loopback is not a multi-user security boundary.

### Protected access

```bash
export OPENDEVOPS_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
# Keep the generated token privately, for the browser sign-in.
python3 -m opendevops --config examples/config.json serve
```

In a separate trusted terminal, use `python3 -m opendevops snapshot` for JSON or `python3 -m opendevops prompt` to prepare context for Codex or any other coding agent. To use configured services, place `--config PATH` before the subcommand.

## Configuration and operations

Copy `examples/config.json` to `config.local.json` and edit it. See [operations guide](docs/operations.md). Do not commit local configuration, API keys or audit logs. Docker and PM2 are opt-in; do not grant membership in the Docker group just for monitoring (that group can provide root-equivalent access).

## Tests

```bash
python3 -m unittest discover -s tests -v
node --check opendevops/static/app.js  # optional JavaScript syntax check
```

HTTP integration tests use a loopback ephemeral port. Service operations and external AI calls are mocked; no real service is restarted and no live API credit is consumed. The repository includes CI for supported Python versions; CI runs after publication.

## Limitations

Early single-host prototype. No remote multi-server management, automatic deployment, backup/restore, external alerting, automatic GitHub synchronization or autonomous execution. No third-party security audit. Real Docker/PM2/Systemd behavior depends on the target machine, permissions and availability; use a staging server first. System-level service mutation is intentionally not supported. AI responses may be wrong, and logs/metrics can contain sensitive data even after masking. This is not a replacement for production monitoring.

## License

MIT. See [LICENSE](LICENSE). Please report bugs with sanitized reproductions and test contributions against a disposable Linux environment.

### Project catalog (v0.3)

Optional `projects` entries in the operator-owned configuration associate already monitored system services with a GitHub `owner/repo` link and up to eight HTTP health URLs across all projects. Example:

```json
{"services":["nginx.service"],"projects":[{"name":"Web application","services":["nginx.service"],"repository":"example/example","checks":["http://127.0.0.1:8080/health"]}]}
```

Use the actual service and endpoint on your own server; restart OpenDevOps after editing the config. A token is required for the catalog. The UI cannot create probes or change targets. Probes use HEAD, do not follow redirects, use no credentials or proxy, and run sequentially in a separate worker with a 60-second pause between sweeps. HTTP 2xx is healthy; 3xx, 4xx, 5xx and connection failures are marked failed. Choose endpoints that support HEAD. Socket operations have a three-second timeout; DNS resolution may take longer. Only configure trusted endpoints you are authorized to monitor: URLs may point to internal services. No probes run by default. Probe results are current-state only, not persistent. Repository links alone do not query the GitHub API; optional manual metadata requests are described below. Project names and URLs are not included in the anonymized AI prompt.

The dashboard now navigates between sections, displays timestamped history and the monitor's own RSS and lifetime process CPU. RSS is not equivalent to the service cgroup's memory usage. Opening the static root via external top-level navigation is allowed, while cross-site API requests and non-local Host headers remain rejected.

### Beta 0.4: optional GitHub and local installation

Set `"github_enabled": true` in the trusted operator configuration and configure an access token for the dashboard. The Projects page then offers a manual, consent-based query for configured repositories only: default branch, star count, up to three recent commits and five open pull requests. For a private repository, supply an optional `OPENDEVOPS_GITHUB_TOKEN` via the server environment, with minimum read-only repository permissions. No requests run automatically; the fixed GitHub API host receives the repository name and optional token. A 30-second cooldown applies. This does not manage CI/CD, releases, or deployments. The read-only repository lookup was also validated against a real public repository on an Ubuntu 24.04 VPS. Private repository access and the browser GitHub workflow have not yet been validated end to end; automated tests mock the network.

For a new non-root installation from the extracted source, run `bash scripts/install-local.sh` and then `~/.local/share/opendevops-ai/start.sh`. This does not install a Systemd service or alter firewall rules. Existing paths are not overwritten. Read the generated token privately from `~/.config/opendevops-ai/environment`. To remove the installation, stop the foreground process and remove only those two dedicated folders; history is kept separately under `~/.local/state/opendevops`. Back up any local configuration or history first. Existing pilot installs should not use this installer for upgrades.

Optional tab memory stores the dashboard bearer token in browser sessionStorage for a client-side eight-hour window, until sign-out or tab closure (browser restoration may retain it). This is not a server-side session or token revocation mechanism. Use only a trusted device; leave unchecked for memory-only authentication. Never share the token.
