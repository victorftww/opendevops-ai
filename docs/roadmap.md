# Roadmap

Priorities are proposals, not promised release dates. Validate with actual users before expanding scope.

| Milestone | Status | Scope |
|---|---|---|
| 0.1 | Initial implementation | Single-host dashboard, metrics, allowlisted systemd reads, optional inventories, sanitized diagnostic context, optional AI, tests |
| 0.2 | Validated on one pilot VPS | Persistent metrics with bounded retention, network rates, top processes, local alert transitions |
| 0.2.x | Proposed | Rule customization, opt-in notification webhooks |
| 0.3 | Validated on one pilot VPS | Project catalog, health probes, self-monitoring, separate dashboard pages |
| 0.4 beta.1 | Candidate; awaiting pilot validation | Local installer, opt-in GitHub read-only metadata, tab memory, UI fixes |
| Future | Proposed | Backup verification, recovery workflows, CI/CD metadata, pluggable agent integrations |
| 1.0 | Proposed | Multi-host architecture only after a threat model, independent review and real deployment feedback |

## Community validation

Publish a working demo on a disposable VPS, invite a small group of real operators, record reproducible feedback and prioritize issues accordingly. Measure installation success, time to diagnose an actual incident, resource overhead and false positive rates. Document results only once measured. Stars and forks are not substitutes for genuine usage.
