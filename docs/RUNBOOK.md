# Local Operations Runbook

## Applicability

This runbook supports a local, synchronous CLI only. There is no HTTP service,
health endpoint, database, cache, background queue, or production deployment.
Do not treat these procedures as a production on-call runbook.

## Start

From the repository root:

```sh
source .venv/bin/activate
course-registration --version
course-registration --help
course-registration --capacity 2
```

Capacity is required to start a stateful session. There are no application
environment variables.

## Stop

- Enter `quit` or `exit` to stop with status 0.
- EOF stops the session with status 0.
- Ctrl-C stops the CLI with status 130.
- State is in memory only and is discarded on stop.

There are no in-flight network requests or background tasks to drain. A
repository transaction restores state if an exception interrupts a state
transition.

## Health diagnostics

There are no liveness/readiness URLs. Use process-level checks:

```sh
course-registration --version
python -m unittest discover -s tests/unit -t .
python -m unittest discover -s tests/integration -t .
```

For an end-to-end CLI smoke journey, see the verified command in
[SETUP.md](./SETUP.md). `curl` cannot diagnose this CLI because it exposes no
HTTP endpoints.

## Failure recovery

| Symptom | Action |
|---|---|
| Invalid command or learner ID | Read the JSON error code, correct the command, and retry. Validation errors do not mutate state. |
| `PREREQUISITE_NOT_MET` | Confirm the learner's eligibility input; no enrollment or waitlist entry was created. |
| `NOT_ENROLLED` on drop | Check the current process's active registrations; a failed drop does not open a seat. |
| `WAITLISTED` outcome | Capacity is full; the learner is queued. A drop synchronously attempts FIFO promotion. |
| `INTERNAL_ERROR` | The caller sees only a sanitized response. The log records a JSON event and exception type, not exception details. Preserve the command and environment information for local investigation; do not add learner PII or secrets to logs. |
| Process stopped or crashed | Restarting starts with empty state. There is no restore procedure; do not use for durable learner records. |
| Suspected database/cache outage | No database/cache dependency exists in this build. Check the owning host application only if this CLI has been integrated there. |

## Verified execution record

Verified locally on 2026-12-02 with Python 3.14.7 on Darwin arm64:

- CLI enroll → list → waitlist → drop → promotion walkthrough: passed.
- Unit tests: 46 passed. Integration tests: 14 passed.
- `python3 -m compileall -q course_registration tests scripts`: passed.
- Coverage: 96.0% statement/line, 85.1% branch.
- Ruff, mypy, and Bandit: passed.
- `pip-audit --skip-editable`: no known vulnerabilities in audited
  dependencies in the recorded Phase 7 verification.
- Local service-level 1,000-waiter baseline: enrollment p95 0.054 ms,
  drop/promotion p95 1.151 ms, combined sequential throughput 1,808.4
  operations/second. This is not a production SLO.

Gitleaks is configured in CI but was not run locally. Review its result before
human sign-off. See [PRODUCTION_READINESS.md](./PRODUCTION_READINESS.md);
Gate G-9 is not signed off.
