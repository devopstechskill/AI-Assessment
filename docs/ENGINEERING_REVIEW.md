# Engineering Review

**Review date:** 2026-12-02

**Scope:** One-offering Python CLI, in-memory repository, tests, and handoff
documentation. This is an engineering review, not production approval.

This review covers only the original assessment implementation. The separately
approved FastAPI/PostgreSQL extension is described in
[PRODUCTION_ARCHITECTURE.md](./PRODUCTION_ARCHITECTURE.md); its readiness and
unresolved deployment gates are tracked in
[PRODUCTION_READINESS.md](./PRODUCTION_READINESS.md).

## Pass 1 — Requirements

- The implementation matches the bounded one-offering workflow and maps
  functional requirements FR-1 through FR-9 to tests in
  [TEST_STRATEGY.md](./TEST_STRATEGY.md).
- Prerequisite failure, duplicate enrollment, FIFO promotion, skip-but-retain
  eligibility, invalid drops, and state preservation have focused coverage.
- Local performance measurements were taken for 1,000 ineligible waitlist
  entries. They meet the documented local latency and throughput targets but
  are not production SLO evidence.
- New HTTP endpoints, a database, cache, identity service, or background queue
  would violate the accepted scope.

**Pass result:** Requirements are documented and test-mapped. HTTP endpoint and
network performance criteria are not applicable to this CLI.

## Pass 2 — Architecture

- `bootstrap.py` is the composition root; the CLI calls application services
  and does not construct repositories.
- Services coordinate repository transactions; the in-memory repository
  serializes updates with an `RLock` and restores state if a transition raises.
- Counts are derived from repository state. Promotion is synchronous and skips
  ineligible waiters without removing or reordering them.
- The architecture test checks import boundaries; concurrency and burst tests
  cover the in-memory locking behavior.

**Finding ER-01 — CLI listing is page-bounded.** `list` currently returns the
repository's first 50 records and has no offset/next-page CLI option. This is
not an FR-1–FR-9 failure, but it can surprise users with more than 50 records.
The limitation is documented in [SETUP.md](./SETUP.md) and
[TEST_STRATEGY.md](./TEST_STRATEGY.md). Follow-up: add explicit CLI pagination
only if operational inspection of larger queues becomes an approved need.

## Pass 3 — Risks

- **Durability and multi-process use:** state is lost when the process exits;
  no shared lock or persistent recovery exists.
- **Trust boundary:** no authentication or authorization exists; do not expose
  this CLI as a remote service.
- **Operations:** no HTTP health checks, exporter, cache, rate limiter, or
  external dependency to monitor or fail over.
- **Supply chain:** Bandit and pip-audit passed in the recorded local checks.
  Gitleaks is configured in CI but was not run locally; its target-branch result
  remains to be reviewed.
- **Read scale:** FIFO eligibility scans are straightforward and local
  measurements are fast at 1,000 waiters, but the result is not a capacity
  guarantee for other hardware or larger queues.

**Pass result:** Risks are visible and bounded. These limitations preclude
production-readiness approval for a durable or remotely accessible registration
service.

## Pass 4 — Assumptions

- One offering with positive, fixed capacity per process.
- Python 3.12+ fallback; the current local verification used Python 3.14.7.
- Prerequisite eligibility is supplied at the service boundary because no
  prerequisite source exists in the starter.
- Ineligible waitlisted learners are skipped and retained, then reconsidered on
  later promotion attempts.
- The store is single-process, in-memory, and intentionally non-durable.

**Pass result:** Assumptions agree with [requirements.md](../requirements.md),
[ASSUMPTIONS.md](./ASSUMPTIONS.md), and the code.

## Findings and remediation log

| ID | Severity | Finding | Remediation / disposition | Status |
|---|---|---|---|---|
| ER-01 | Low | CLI `list` shows only the first 50 registrations. | Disclosed in setup/test docs; pagination is a future scope decision. | Open, accepted limitation |
| ER-02 | Informational | Requested curl walkthroughs and dependency-outage tests have no endpoint/dependency to exercise. | Documented CLI walkthrough and why network/outage cases are not applicable. | Closed as N/A |
| ER-03 | High | M-12 is not defined in the current implementation plan; G-9 requires human confirmation of integration readiness. | Do not claim a pass. Request a named reviewer to define/confirm M-12 and review G-9 evidence. | Pending human owner |
| ER-04 | Medium | Gitleaks was not executed locally. | Review the configured CI Gitleaks result before merge or sign-off. | Pending CI evidence |
| ER-05 | High | No durable persistence, authentication, backup, or deployment target exists. | Retain CLI/prototype designation; a separate approved architecture is required before production use. | Scope blocker for production |

## Review conclusion

Automated behavior, architecture-boundary, compilation, static analysis, and
local performance checks pass. The bounded service is suitable for evaluation
as a single-process prototype. **This review does not grant M-12 sign-off or
Gate G-9 production readiness.** The human reviewer and the owning application
must decide whether the accepted non-durable, unauthenticated CLI is suitable
for their integration context.
