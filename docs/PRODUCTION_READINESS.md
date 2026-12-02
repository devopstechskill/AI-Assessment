# Production Readiness Checklist

**Status:** Not production-ready; Gate G-9 is **not passed**. The repository
contains a production-oriented service foundation, but the external identity,
prerequisite, hosting, and operational integrations have not been supplied or
verified. A human reviewer must own any final sign-off.

## Sixteen-point checklist

| # | Control | Status | Evidence / remaining work |
|---:|---|---|---|
| 1 | Scope, assumptions, and non-goals approved | PASS for prototype | The original single-offering CLI scope and its FIFO skip-but-retain policy are documented separately from the approved production extension. |
| 2 | Layer boundaries reviewed | PASS for prototype | API, services, ports, and repositories are separated; AST architecture tests cover the original boundaries. |
| 3 | Capacity, uniqueness, and FIFO invariants | PARTIAL | Unit/API/SQLite repository tests and in-memory concurrency tests pass. PostgreSQL row-lock concurrency tests were skipped locally and still need a successful CI result. |
| 4 | Input validation and safe error responses | PASS for tested paths | Learner IDs, API inputs, authentication failures, and unexpected errors have focused tests; real-provider behavior remains unverified. |
| 5 | Unit and integration suites | PARTIAL | 67 unit tests passed; 29 of 31 integration tests passed and 2 PostgreSQL concurrency tests were skipped locally. |
| 6 | Coverage thresholds | PASS | 96.4% statement/line and 86.6% branch coverage exceed the project threshold of 80%. |
| 7 | Compilation and code quality | PASS for local checks | `compileall`, Ruff lint/format, and mypy passed. |
| 8 | Performance targets | PARTIAL | The documented local benchmark measures the original in-memory service only. No production API/PostgreSQL load test or approved SLO exists. |
| 9 | Static security and dependency scans | PARTIAL | Bandit and pip-audit passed locally. The Gitleaks full-history checkout fix is pushed, but a successful remote scan has not been observed. |
| 10 | Authentication and authorization | PARTIAL | OIDC validation and learner/admin route boundaries have tests, but no real issuer, claim mapping, or administrative scope integration is configured. |
| 11 | Durable persistence and multi-instance coordination | PARTIAL | PostgreSQL repository code, constraints, and offering-row locking are implemented. PostgreSQL execution and multi-process behavior remain unverified locally. |
| 12 | Database migration rollout | PARTIAL | An Alembic initial migration exists and passed a temporary SQLite smoke test. PostgreSQL migration execution, compatibility review, and rollout sequencing still need verification. |
| 13 | Backup and recovery | BLOCKED | No database backup/restore policy or recovery exercise is defined. |
| 14 | Health endpoints and production metrics | PARTIAL | Liveness, dependency readiness, and Prometheus metrics have API tests. Network restriction, monitoring, and alerting depend on the unselected hosting environment. |
| 15 | Production runbook, deployment rollback, and monitoring | BLOCKED | A service runbook exists, but no deployment target, TLS ingress, secrets manager, operational owner, or tested rollback/recovery procedure is selected. |
| 16 | Human M-12 / G-9 review and approval | PENDING | An authorized reviewer must define/confirm M-12, review deployment-specific security and recovery evidence, inspect CI results, and explicitly approve or reject readiness. |

## Migration rollout strategy

The service includes an Alembic-managed initial schema. The migration was
smoke-tested against temporary SQLite, not PostgreSQL. Before production, run
the migration against the target PostgreSQL version in CI/staging, review
forward compatibility and deployment ordering, and take a verified backup.
The application intentionally does not create schema automatically in
production. Do not treat a successful SQLite smoke test as PostgreSQL rollout
evidence.

## Safe rollback

No live deployment or database rollback has been tested. Before deployment,
the owner must choose and rehearse a compatible rollback or roll-forward
strategy, including application/schema compatibility and restoration of
registration records and waitlist sequence. Do not run Alembic downgrade against
live learner data without an approved backup/restore procedure. Gate G-9
remains blocked until external integrations, operational controls, and human
review are complete.
