# AI Use Record

## Phase 7: concurrency and architecture fitness

**Prompt used:** Implement Phase 7 with concurrent duplicate-claim and counter
integrity tests, burst behavior tests, and automated architecture-boundary tests.

**AI contribution:** Identified that the accepted design has no HTTP endpoint,
mutable counter, or asynchronous queue. It proposed testing the actual
in-memory concurrency guarantees and using import-boundary tests rather than
adding excluded infrastructure.

**Disposition:**

- **Accepted:** Add a composition root, keep repository construction out of the
  CLI, use service methods that accept validated primitives, and verify
  architectural dependencies with AST-based tests.
- **Edited:** The concurrency assertions verify repository-derived counts and
  record totals; no mutable counter was introduced because counts are derived
  from synchronized state. The burst test checks capacity and record integrity.
- **Rejected:** HTTP 429 and async-queue saturation tests, because neither
  mechanism exists in the approved in-memory CLI scope.

**Files and decisions informed:** `course_registration/bootstrap.py`,
`course_registration/cli.py`, `course_registration/services.py`,
`course_registration/results.py`, `tests/unit/test_architecture_rules.py`,
`tests/integration/test_phase7.py`, and the Phase 7 verification boundary in
`architecture.md`.

**Independent verification:** Unit and integration suites passed (46 and 13
tests). Statement/line coverage was 96.4% and branch coverage was 85.1%.
Ruff, mypy, compilation, Bandit, and pip-audit passed; the installed CLI help
and version commands also passed. The tests verify one successful duplicate
claim with 23 conflicts, no capacity overrun during concurrent enrollment, and
record/count consistency during a 250-request burst.

## Phase 8: observability and operational lifecycle

**Prompt used:** Implement Phase 8 health/readiness probes, Prometheus/Micrometer
metrics, structured logs with correlation propagation, graceful shutdown, and
a dependency-outage integration test.

**AI contribution:** Identified that the requested probes, dependency checks,
headers, and queue draining require a server and dependencies absent from the
approved CLI/in-memory architecture; asked whether to preserve or expand scope.

**Disposition:**

- **Accepted:** Preserve the existing CLI scope; emit sanitized JSON for
  unexpected-error logs and handle Ctrl-C with a clean CLI exit.
- **Edited:** Documented which Phase 8 criteria do not apply and why in
  `docs/OPERATIONS.md` and `architecture.md`. Existing synchronous state and
  transaction rollback remain the lifecycle boundary.
- **Rejected:** Adding a web server, database, cache, metrics exporter,
  correlation-header/MDC plumbing, asynchronous worker, or simulated
  dependency-outage test.

**Files and decisions informed:** `course_registration/cli_errors.py`,
`course_registration/cli.py`, `tests/unit/test_errors.py`,
`tests/integration/test_cli.py`, `docs/OPERATIONS.md`, `architecture.md`, and
`README.md`.

**Independent verification:** 46 unit tests and 14 integration tests passed.
Python compilation, Ruff, mypy, and Bandit passed. Tests verify JSON log fields
exclude exception details and Ctrl-C returns exit status 130 without a traceback.

## Phase 9: documentation and engineering review

**Prompt used:** Generate the setup, test strategy, chronological AI prompt
trace, four-pass engineering review, executive summary, production checklist,
runbook, and root README.

**AI contribution:** Drafted the requested documents against inspected source,
requirements, tests, and recorded session history; measured a local
1,000-waiter service-level baseline and executed the CLI walkthrough to ground
the evidence.

**Disposition:**

- **Accepted:** Create the seven review/operations documents, standardize the
  root entry point as `README.md`, and link the core handoff documents.
- **Edited:** “Live curl walkthroughs” are documented as not applicable because
  the application has no HTTP endpoints. Environment variables are listed as
  none. Migration rollout/rollback is marked not applicable, with process-local
  state loss stated. Production checklist and summary mark G-9/M-12 as pending,
  not passed, because M-12 is absent from the plan and G-9 requires human
  approval.
- **Rejected:** Any claim that production readiness, migration execution, or
  human sign-off has occurred.

**Files and decisions informed:** `README.md`, `docs/SETUP.md`,
`docs/TEST_STRATEGY.md`, `docs/AI_PROMPTS.md`,
`docs/ENGINEERING_REVIEW.md`, `docs/engineering-summary.md`,
`docs/PRODUCTION_READINESS.md`, `docs/RUNBOOK.md`, and this record.

**Independent verification:** All seven documentation files were reconciled
with the actual CLI and test classes. The CLI walkthrough ran successfully.
Python compilation and 46 unit / 14 integration tests passed; the recorded
coverage is 96.0% statement/line and 85.1% branch. The local benchmark on Python
3.14.7 / Darwin arm64 measured 0.054 ms enrollment p95, 1.151 ms drop p95 with
1,000 ineligible waiters, and 1,808.4 sequential operations/second.

## Approved production-service extension

**Prompt/request summary:** The user asked to improve production readiness,
approved expanding beyond the original CLI assessment, chose recommended
defaults, and approved a provider-neutral boundary using FastAPI/PostgreSQL,
OIDC JWT validation, and a fail-closed prerequisite provider.

**AI contribution:** Inspected the existing interfaces and tests, then added
the API, authentication/configuration boundary, SQLAlchemy repository,
PostgreSQL locking and constraints, Alembic migration, container files,
focused tests, and production architecture/operations documentation. A later
review identified that a prerequisite outage could leave an open seat while a
new enrollment bypassed earlier waiters; the service was edited so new
enrollment processes earlier eligible waiters first, and an admin-scoped
promotion retry was added for provider recovery.

**Disposition:**

- **Accepted:** Provider-neutral API/persistence/identity defaults; production
  configuration fails closed when required providers are missing; database
  transitions use offering-row locking and persisted constraints.
- **Edited:** The repository provides interfaces and tests rather than
  claiming integration with a real OIDC issuer or prerequisite system.
  Production readiness is explicitly blocked until those dependencies,
  deployment controls, recovery procedures, and human review exist.
- **Rejected:** Claiming production deployment, successful PostgreSQL
  concurrency verification, successful Gitleaks rerun, or container-build
  verification without evidence.

**Files and decisions informed:** `course_registration/api.py`,
`course_registration/auth.py`, `course_registration/config.py`,
`course_registration/prerequisites.py`, `course_registration/sql_repository.py`,
`migrations/`, `tests/integration/test_production_api.py`,
`tests/integration/test_postgres_concurrency.py`,
`docs/PRODUCTION_ARCHITECTURE.md`, and
`docs/PRODUCTION_READINESS.md`.

**Independent verification:** 67 unit tests passed; 29 of 31 integration tests
passed, with 2 PostgreSQL concurrency tests skipped locally. Statement/line
coverage was 96.4% and branch coverage 86.6%. Ruff lint/format, mypy,
`pip check`, Bandit, and pip-audit passed. A live local API check returned 200
for liveness and metrics and the expected 503 readiness response while identity
and prerequisite providers were unconfigured. Workflow YAML parsed; Docker,
PostgreSQL execution, and the remote Gitleaks rerun remain unverified.
