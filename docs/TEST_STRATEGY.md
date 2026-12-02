# Test Strategy

## Test layers

- **Unit:** domain validation, error mapping, repository invariants, services,
  configuration, authentication, prerequisite-provider loading, SQL repository
  behavior, and architecture import rules.
- **Integration:** CLI and API journeys, error handling, repository sharing,
  concurrent claims, and burst consistency.
- **PostgreSQL:** optional row-lock/concurrency tests use `TEST_DATABASE_URL`.
  The CI integration tier provisions PostgreSQL; these tests were skipped in
  this local run because no PostgreSQL service was available.

## Functional requirement coverage

| Requirement | Evidence | Passing test classes |
|---|---|---|
| FR-1: enroll with an available seat | Eligible enrollment records one enrolled learner. | `TestEnrollmentService`, `TestCoreJourneyIntegration` |
| FR-2: waitlist when full | Full offering queues an eligible learner in FIFO order. | `TestEnrollmentService`, `TestInMemoryOfferingRepository` |
| FR-3: prevent duplicate active records | Repeated enrollment preserves state and queue position; concurrent direct claims produce one success and conflicts for the rest. | `TestEnrollmentService`, `TestInMemoryOfferingRepository`, `ConcurrencyIT` |
| FR-4: enforce prerequisites | Ineligible enrollment is rejected; ineligible queued learners are skipped and retained on promotion. | `TestEnrollmentService`, `TestDropPromotionService` |
| FR-5: drop an enrolled learner | Drop succeeds and opens capacity within the service transition. | `TestDropPromotionService`, `TestCoreJourneyIntegration` |
| FR-6: FIFO eligible promotion | Earliest eligible waiter is promoted; retained ineligible waiters are reconsidered. | `TestDropPromotionService`, `TestCoreJourneyIntegration` |
| FR-7: reject invalid/repeated drops safely | Errors preserve state; CLI input and repeated-drop behavior are checked. | `TestDropPromotionService`, `TestLearnerIdValidation`, `TestCliCommandDispatchIntegration` |
| FR-8: maintain offering invariants | Capacity, uniqueness, rollback, and record/count consistency are exercised serially and concurrently. | `TestInMemoryOfferingRepository`, `ConcurrencyIT`, `BurstBehaviourIT`, `TestRegistrationEntities` |
| FR-9: return actionable results | Stable error codes and enrollment/drop/promotion outcomes are asserted. | `TestEnrollmentService`, `TestDropPromotionService`, `TestDomainErrorCatalogue`, `TestCliErrorHandler` |
| Production API and persistence | Authentication, readiness, sanitized failures, SQL persistence, and optional PostgreSQL locking behavior have focused coverage. | `ProductionApiIntegrationTest`, `SqlAlchemyOfferingRepositoryTest`, `PostgresConcurrencyIntegrationTest` |

`ArchitectureRulesTest` checks controller/service/domain import boundaries. The
test suite also includes CLI help/version, error sanitization, and deterministic
UTC clock coverage.

## Run and coverage checks

```sh
python -m compileall -q course_registration tests scripts
python -m unittest discover -s tests/unit -t .
python -m unittest discover -s tests/integration -t .
coverage run --branch -m unittest discover -s tests/unit -t .
coverage run --append --branch -m unittest discover -s tests/integration -t .
coverage json -o coverage.json
python scripts/check_coverage.py coverage.json
```

Verified on 2026-12-02: **67 unit tests** passed; **31 integration tests** were
discovered, with **29 passing** and **2 PostgreSQL concurrency tests skipped**
locally. Statement/line coverage was **96.4%** and branch coverage **86.6%**.
The project threshold is greater than 80% for both. Ruff lint/format, mypy,
`pip check`, Bandit, and pip-audit also passed. pip-audit reports the project
distribution itself as editable and therefore skipped; all scanned
dependencies had no known vulnerabilities.

## Local performance baseline

A service-level microbenchmark ran on Python 3.14.7, Darwin arm64, with one
enrolled learner and 1,000 ineligible waitlisted learners. It measured 50
enroll/drop pairs; every drop skipped the 1,000 ineligible entries. Results:

| Measurement | Result | Requirement target |
|---|---:|---:|
| Enrollment p95 | 0.054 ms | < 200 ms |
| Drop/promotion p95 | 1.151 ms | < 200 ms |
| Combined sequential throughput | 1,808.4 operations/s | >= 50 operations/s |

This is a small, uninstrumented, single-process local baseline—not a CI
performance test or production SLO. Hardware, interpreter, and host load affect
the result.

## Known gaps

- The original CLI's in-memory store is not durable and cannot coordinate
  multiple processes.
- PostgreSQL row-lock concurrency tests have not run locally; rely on the CI
  PostgreSQL integration tier only after observing a successful workflow.
- No real OIDC issuer or prerequisite-system adapter is configured in this
  workspace; provider integration and operational failure behavior need
  environment-specific verification.
- Docker is unavailable locally, so the container image has not been built.
- The CLI `list` command displays at most 50 records and has no pagination
  controls.
- Gitleaks is configured in CI with full history but was not run locally; the
  workflow fix still requires a successful remote scan before sign-off.
- The local performance baseline is not automatically repeated in CI.
- Production readiness Gate G-9 requires human review and is not signed off by
  these tests or measurements.
