# Changelog

## 0.4.0-beta.2
- Require a strong bearer token for HTTP server startup and all API requests.
- Bound concurrent HTTP connection workers to 16 and set a 10-second socket inactivity timeout.

## 0.4.0-beta.1
- Fix static HEAD support and consistent process RSS metrics.
- Dynamic page titles and optional tab-scoped authentication memory.
- Optional explicit read-only GitHub metadata requests. Public repository lookup validated on Ubuntu 24.04; private repository and browser GitHub workflows remain unvalidated.
- Generic unprivileged local installer; remove pilot-specific updater from distribution.

## 0.3.0
- Operator-configured project catalog, GitHub repository links and optional bounded HTTP HEAD probes.
- Separate dashboard sections, history time labels and pointer readout, dynamic threshold colors, and self-monitoring RSS/CPU.
- Allow external top-level navigation to the static root, retain API and Host checks.
- No privileged integrations or live GitHub API access added.


## 0.2.0

- Background SQLite sampling, 30-day retention and bounded chart aggregation.
- Network rates, bounded process inventory and local alert transition history.
- Authenticated telemetry/history/event endpoints and five additional automated tests.
- Existing configuration remained compatible in the pilot VPS upgrade.

## 0.1.0 — Initial implementation

- Local-only Linux dashboard and CLI, live metrics and chart.
- Configured Systemd inspection; optional Docker and PM2 inventory.
- Local diagnostics, masked journal, export and optional OpenAI API integration.
- Opt-in user service restart and audit log, security boundaries, tests and bilingual documentation.

The initial version was validated on a single Ubuntu 24.04 VPS. No independent security audit.
