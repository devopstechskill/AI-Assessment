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
