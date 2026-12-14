# Security policy

This is an early, local-only project without an independent security audit. Do not expose the HTTP service publicly. Use SSH forwarding, a trusted user, and a strong token. The HTTP server refuses to start without a token of at least 24 URL-safe ASCII characters. All API reads and writes require authentication. Static dashboard files remain public on loopback. The server limits concurrent connection workers to 16 and applies a 10-second socket inactivity timeout; this mitigates but does not eliminate local denial-of-service risk. The server rejects non-loopback Host headers, cross-site Origin and cross-site fetch metadata, and requires a custom JSON request header for changes. It uses a fixed executable argument list and validates service names; it provides no arbitrary shell endpoint. User-service restarts are opt-in and logged locally. No action is taken based on AI output.

Never use Docker group membership or root access simply to enable features. Logs can contain credentials despite masking. Optional external AI use sends limited metrics and service states, only after consent; a model may produce incorrect or unsafe suggestions. Audit logs are not tamper-resistant. Keep the host patched and restrict access.

Report vulnerabilities privately using GitHub private vulnerability reporting if enabled by the maintainer, or request a private reporting channel without posting exploit details or secrets in a public issue. Include version, a minimal reproduction, impact and proposed mitigation when possible. Do not test against systems you do not own or have permission to test.

History records local metrics and alert messages, which can include service names. Process names and IDs are visible locally, never added to the AI prompt. Store history in a private directory and do not publish database files. No external alerting is performed.

## v0.3 project catalog

Treat configuration as trusted operator input and keep it read-only to the service account. Health checks may contact internal or external HTTP(S) endpoints; only enable endpoints you own or are authorized to monitor. No request URL is accepted from the dashboard API, no credentials, redirects or proxies are used, and query strings are rejected. This is not an SSRF sandbox for malicious configuration authors. Project information is kept out of the anonymized AI prompt. The static root can be opened by a cross-site top-level document navigation; APIs still reject cross-site requests, require the configured token and validate the Host header.

## Beta 0.4
Optional GitHub requests are explicit, read-only, limited to configured repositories, fixed HTTPS host, no redirects/proxies, bounded response sizes and cooldown. Use a narrowly scoped read-only token if needed. Never add it to source or browser storage. Optional dashboard tab storage is a client-side convenience; browser storage is not a server-side session or revocation control. No independent audit has been performed.
