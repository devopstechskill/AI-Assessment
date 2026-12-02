# Production Readiness Checklist

**Status:** Not production-ready; Gate G-9 is **not passed**. This 16-point
checklist distinguishes verified prototype controls from blockers and
not-applicable infrastructure. A human reviewer must own any final sign-off.

## Sixteen-point checklist

| # | Control | Status | Evidence / remaining work |
|---:|---|---|---|
| 1 | Scope, assumptions, and non-goals approved | PASS for prototype | One-offering scope and skip-but-retain policy are documented. |
| 2 | Layer boundaries reviewed | PASS for prototype | Composition root and AST architecture tests are present. |
| 3 | Capacity, uniqueness, and FIFO invariants | PASS | Unit, integration, and concurrency tests cover the in-memory state. |
| 4 | Input validation and safe error responses | PASS | Learner IDs and capacity are validated; errors are sanitized. |
| 5 | Unit and integration suites | PASS | 46 unit and 14 integration tests passed on 2026-12-02. |
| 6 | Coverage thresholds | PASS | 96.0% statement/line and 85.1% branch coverage exceed the project threshold. |
| 7 | Compilation and code quality | PASS | `compileall`, Ruff, and mypy passed. |
| 8 | Local performance target | PASS for measured environment only | 1,000-waiter service-level benchmark is recorded in `TEST_STRATEGY.md`; not a production SLO. |
| 9 | Static security and dependency scans | PARTIAL | Bandit and pip-audit passed; Gitleaks CI result still needs target-branch review. |
| 10 | Authentication and authorization | BLOCKED for remote use | No identity or ownership model exists. Keep local-only; design and integrate before exposure. |
| 11 | Durable persistence and multi-instance coordination | BLOCKED | State is process-local and lost at exit. A host application's supported durable system is required. |
| 12 | Database migration rollout | NOT APPLICABLE | This deliverable adds no database or migration files. No schema rollout has been tested. |
| 13 | Backup and recovery | BLOCKED | In-memory registrations cannot be backed up or restored. Production use requires a durable system and tested recovery plan. |
| 14 | Health endpoints and production metrics | NOT APPLICABLE | No HTTP server, database, cache, request path, or exporter exists. |
| 15 | Production runbook, deployment rollback, and monitoring | BLOCKED | The CLI runbook covers local operation only; there is no deployment target or operational monitoring integration. |
| 16 | Human M-12 / G-9 review and approval | PENDING | M-12 is not defined in the current plan; an authorized reviewer must define/confirm scope, review CI evidence, and explicitly approve or reject readiness. |

## Migration rollout strategy

There is no database schema or migration to roll out in this repository. Do not
create a production migration for the in-memory model. If the feature is later
integrated into an application with an existing database, that application's
owner must provide the authoritative schema, migration runner, compatibility
policy, backup procedure, and deployment sequencing. No migration steps have
been verified here.

## Safe rollback

There is no supported production deployment or database rollback procedure for
this prototype. For local evaluation, exit with `quit`, EOF, or Ctrl-C and
restart the previous package version; all in-memory state is discarded on exit
and cannot be restored. Do not claim this is a safe rollback for learner data.

Before any durable deployment, the owning application must define and test
backup/restore, schema compatibility, rollback/roll-forward choice, and recovery
of enrollment and waitlist ordering. Gate G-9 remains blocked until those
application-specific controls and human review exist.
