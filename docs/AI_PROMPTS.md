# AI Prompt and Decision Traceability

## Scope and evidence

This index records the available chronological project prompts from the local
session history, plus the Phase 8 scope choice and Phase 9 request. Long
assignment prompts are summarized, not reproduced verbatim; brief questions
and commands are summarized by intent. No credentials or personal account data
are recorded. The authoritative project decisions and AI-use dispositions are
also maintained in [AI_USE_RECORD.md](./AI_USE_RECORD.md).

## Chronological interaction log

| # | Prompt / request | AI response or outcome; artifacts informed |
|---:|---|---|
| 1 | Define requirements for the one-offering waitlist; do not write application code. | Produced `requirements.md`; froze one offering, prerequisite, FIFO, and skip-but-retain policy. |
| 2 | Generate architecture, ADRs, assumptions, risks, and `AGENTS.md`. | Produced `architecture.md`, `docs/DECISIONS.md`, `docs/ASSUMPTIONS.md`, `docs/RISKS_AND_TRADEOFFS.md`, and `AGENTS.md`; kept the no-starter fallback conditional. |
| 3 | Asked whether the requirements were understood. | Confirmed the bounded registration workflow and deliverables; no file changes. |
| 4 | Requested a short requirements summary. | Summarized one-offering enrollment/drop/FIFO promotion; no file changes. |
| 5 | Asked for a short stack summary. | Explained no stack was mandated by the assignment; no file changes. |
| 6 | Asked whether the requirements document named a stack. | Confirmed it did not; no file changes. |
| 7 | Asked for a best-suitable industry-standard stack. | Recommended a minimal Python CLI only if no suitable starter existed; no file changes. |
| 8 | Asked to note the stack and wait for next steps. | Recorded the provisional choice; no file changes. |
| 9 | Generate a phased implementation plan, dependency-ordered tasks, tests, critical path, and gates. | Produced `implementation-plan.md`; explicitly kept production deployment out of scope. |
| 10 | Set coverage and security quality expectations. | Recorded >80% statement/line and branch coverage and applicable security checks in project guidance. |
| 11 | Implement Phase 0 substrate/tooling (packaging, CI, quality tools, test clock, contribution guide). | Added Python packaging, lint/type/security/coverage tooling, Docker-free CI, deterministic test support, `.gitignore`, pre-commit setup, `scripts/check_coverage.py`, and `CONTRIBUTING.md`; rejected containers and new DB/cache services under the scope constraints. |
| 12 | Asked for implementation status. | Reported current progress; no independent feature change. |
| 13 | Asked to fix Phase 1 HTTP/gRPC contract and error-handling work. | Began a CLI-compatible contract/error boundary; did not add HTTP/gRPC or OpenAPI because the assignment excludes a new network API. |
| 14 | Reported a Copilot model DNS/`ENOTFOUND` error. | Explained it as a connectivity/DNS issue, not a repository defect; no source changes. |
| 15 | Repeated the Phase 1 contract/error-handling request. | Added `docs/API_CONTRACT.md`, stable errors, sanitized CLI handling, and validated service models; left HTTP/gRPC/OpenAPI absent. |
| 16 | Asked how to validate, run, and test. | Gave local run/test instructions; updated no feature code. |
| 17 | Asked for `course-registration --help`. | Verified the supported CLI help interface; no application change. |
| 18 | Requested Phase 2 migrations, persistence, repositories, clock, and Testcontainers. | Implemented validated entities, a lock-protected in-memory repository, bounded pagination, and injectable UTC clock; rejected SQL migrations/Testcontainers because the requirements prohibit a new DB unless a starter requires it. |
| 19 | Asked which language was being used. | Answered Python, the chosen no-starter fallback. |
| 20 | Asked whether Java could be used. | Explained either language could work, but the project had already selected Python; no file changes. |
| 21 | Asked which language was best. | Recommended the documented Python fallback given the starter and scope; no file changes. |
| 22 | Chose Python and asked how to test locally. | Supplied local setup/test commands; informed `CONTRIBUTING.md`. |
| 23 | Asked about compilation as well as tests. | Recommended Python bytecode compilation plus unit/integration suites. |
| 24 | Supplied the `compileall` command. | Ran the requested command with the available Python interpreter; no source changes. |
| 25 | Requested Phase 3 validation, core service, controllers, and Testcontainers end-to-end testing. | Completed the service/CLI journey and tests; retained CLI-only transport and in-memory transaction pattern rather than adding HTTP/Testcontainers. |
| 26 | Requested Phase 4 lifecycle/background work and Phase 5 cache/Redis resilience. | Kept synchronous promotion and no cache/queue per ADRs; did not add expiration, soft deletion, Redis, or worker infrastructure. |
| 27 | Requested Phase 6 SSRF, rate limiting, HTTP limits, privacy masking, and security review. | Added security review, input bounds, and sanitized internal error logging; documented network-only controls as inapplicable because no network surface exists. |
| 28 | Requested Phase 7 concurrency, burst/rate-limit/queue, and architecture tests. | Added `ConcurrencyIT`, in-memory `BurstBehaviourIT`, and `ArchitectureRulesTest`; introduced a composition root and service result separation. HTTP 429 and async saturation were rejected as unsupported by the approved design. |
| 29 | Re-ran compile and unit/integration commands. | Verified compilation and test suites; no source changes from the request itself. |
| 30 | Asked to commit changes on a feature branch. | Committed project implementation as `1ec0f95` on `course-registration-feature`; the worktree was clean at that point. |
| 31 | Asked to push to the remote. | First push failed because no GitHub credentials were available; no remote change then. |
| 32 | Asked for push status. | Reported the local branch had no upstream and the commit was not yet pushed. |
| 33 | Asked how to authenticate and push. | Recommended `gh auth login` and `git push -u`; no credentials were requested or recorded. |
| 34 | Asked why cloning did not authenticate the push. | Explained public/read access and write credentials are distinct. |
| 35 | Reissued `git push -u origin course-registration-feature`. | Push succeeded; branch now tracks `origin/course-registration-feature`. |
| 36 | Requested Phase 8 probes, metrics, correlation IDs, graceful shutdown, and dependency outage test. | Asked whether to preserve the approved CLI architecture or expand it. |
| 37 | Chose to preserve the CLI scope for Phase 8. | Added JSON error log messages, clean Ctrl-C exit, and `docs/OPERATIONS.md`; documented probes, HTTP metrics, correlation headers, outage tests, and server/queue draining as not applicable. |
| 38 | Requested Phase 9 setup/test/AI/review/summary/readiness/runbook docs and a root README. | Created the seven requested `docs/` guides and the root README with the 18-document handoff index, FR scenario matrix, verified CLI walkthrough, and explicit N/A/pending statuses. No HTTP endpoints or migrations are invented, and M-12/G-9 sign-off is not claimed without its required human review. |
| 39 | Asked to improve production readiness and authorized expanding beyond the original assignment scope. | Separated the production-service extension from the original assessment and documented its boundaries, assumptions, and remaining external dependencies. |
| 40 | Approved provider-neutral production defaults: FastAPI/PostgreSQL, OIDC JWT, and a fail-closed prerequisite-provider interface. | Added API/auth/config/provider ports, SQLAlchemy persistence, Alembic migration, container files, focused tests, and architecture/operations documentation. Reviewed a queue-fairness edge case and changed new enrollment to process earlier waiters before using open capacity. |
| 41 | Shared a failing Gitleaks workflow log, asked whether the issue was fixed, then requested commit and push. | Diagnosed the shallow checkout as the cause; changed the security job to fetch full history and pushed commit `b582be4`. A successful remote Gitleaks rerun has not been observed, so the scan is not reported as passing. |

## Engineering prompt dispositions

| Suggestion or requested direction | Disposition | Evidence / files |
|---|---|---|
| Use a language/framework/database based on assumed production needs. | **Amended:** User selected Python; the supplied project contained no app starter, so Python standard library and an in-memory CLI were used. | `requirements.md`, `architecture.md`, `docs/DECISIONS.md` |
| Add HTTP/gRPC endpoints, DTO/OpenAPI generation, and transport controllers. | **Rejected for this scope:** The assignment requires a CLI fallback, not a new network product. | `docs/API_CONTRACT.md` |
| Add SQL migrations, a new database, or Testcontainers. | **Rejected for this scope:** No starter persistence requires them; process-local repository remains the documented fallback. | `course_registration/repository.py`, `docs/DECISIONS.md` |
| Add cache/Redis, async workers, queue saturation tests, rate limiting, SSRF controls, or HTTP body/header bounds. | **Rejected or marked not applicable:** Those mechanisms have no corresponding dependency or network surface. | `requirements.md`, `docs/SECURITY_REVIEW.md`, `docs/OPERATIONS.md` |
| Phase 7 concurrent mutable-counter, HTTP burst, and queue tests. | **Edited:** Assert repository-derived counts and records under concurrent/burst in-memory enrollment; no mutable counter or HTTP/queue added. | `tests/integration/test_phase7.py`, `architecture.md` |
| Phase 8 full observability and server lifecycle. | **Human amendment:** User chose the preserve-scope option. Implemented JSON error log messages and CLI Ctrl-C handling; server-specific parts were documented as N/A. | `course_registration/cli_errors.py`, `course_registration/cli.py`, `docs/OPERATIONS.md` |
| Phase 9 live curl walkthroughs, migration strategy, and G-9/M-12 sign-off. | **Edited for factual accuracy:** Setup gives a verified CLI walkthrough; readiness marks absent endpoints/migrations N/A and human sign-off pending. | `SETUP.md`, `PRODUCTION_READINESS.md`, `RUNBOOK.md`, `engineering-summary.md` |
| Production service defaults. | **Accepted with explicit scope expansion:** Implemented the provider-neutral FastAPI/PostgreSQL/OIDC/prerequisite-provider foundation. **Edited:** Readiness is still blocked on real integrations, deployment controls, PostgreSQL CI evidence, and human review. | `PRODUCTION_EXTENSION.md`, `PRODUCTION_ARCHITECTURE.md`, `PRODUCTION_READINESS.md`, API/repository/provider modules and tests |
| Gitleaks failure from unavailable base revision. | **Accepted:** Fetch full Git history in the security job. **Not claimed as resolved end-to-end:** The remote scan must still be rerun and observed passing. | `.github/workflows/ci.yml`, commit `b582be4` |

## Verification trail

Verification evidence and accepted limitations are recorded in
[AI_USE_RECORD.md](./AI_USE_RECORD.md), [TEST_STRATEGY.md](./TEST_STRATEGY.md),
and [RUNBOOK.md](./RUNBOOK.md). This trace does not represent a human production
approval; G-9 remains owned by the designated reviewer.
