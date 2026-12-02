# Operations Runbook

## Runtime modes

- `course-registration --capacity N`: original in-memory CLI demonstration;
  state disappears when the process exits.
- `course-registration-api`: FastAPI service backed by configured PostgreSQL
  and OIDC. Production requires an installed trusted prerequisite provider.

Do not direct real learner traffic to the API until the production gates in
[PRODUCTION_READINESS.md](./PRODUCTION_READINESS.md) are closed.

## Start and stop the API

1. Provide secrets through the deployment secret manager; set `APP_ENV`,
   `DATABASE_URL`, `OFFERING_ID`, `OFFERING_CAPACITY`, and the three OIDC
   settings.
2. Install exactly one trusted prerequisite adapter entry point named
   `production` in `course_registration.prerequisite_providers`.
3. Apply the reviewed schema: `alembic upgrade head`.
4. Start `course-registration-api` behind TLS ingress with externally enforced
   rate limits and request-size limits.
5. On shutdown, send the platform's graceful termination signal. Uvicorn is
   configured to drain in-flight requests for up to 30 seconds; there are no
   background queues.

The container image runs as a non-root user and has a `/health/live`
healthcheck. It has not been built in this environment because Docker is not
available.

## Health and diagnostics

```sh
curl -i http://127.0.0.1:8000/health/live
curl -i http://127.0.0.1:8000/health/ready
curl -i http://127.0.0.1:8000/metrics
```

- **Liveness 200:** process is responding; this does not prove dependencies
  work.
- **Readiness 200:** PostgreSQL, OIDC configuration, and prerequisite adapter
  report ready.
- **Readiness 503:** do not route traffic to this instance. Check PostgreSQL
  connectivity, migration state, OIDC configuration, then provider readiness.
- **Metrics:** restrict to the monitoring network. The application exports
  request counts and latency; it does not report gateway rate-limit counts or
  cache/retry metrics.

Every response carries `X-Correlation-Id`. Valid caller IDs are adopted;
invalid or missing values are replaced. Use the returned ID to correlate
sanitized JSON application logs. Logs intentionally exclude learner IDs,
tokens, SQL, and exception messages.

## Failure response and recovery

| Symptom | Action |
|---|---|
| Database readiness failure | Check DB health, connection pool saturation, credentials, and migration status. Do not retry non-idempotent manual writes. API state transitions use transactions and surface failures. |
| OIDC token failures / key service unavailable | Verify issuer, audience, HTTPS JWKS URL, signing-key rotation, and token expiry. A key-service outage returns 503; invalid tokens return 401. |
| Prerequisite readiness failure | Check the installed adapter and its authoritative source. New enrollments fail closed. Do not manually mark learners eligible or bypass the provider. |
| Drop returns `ELIGIBILITY_CHECK_UNAVAILABLE` | The drop committed, but no promotion was attempted safely; a seat remains open. Restore the provider, confirm `/health/ready` returns 200, then call `POST /v1/registrations/promote` with an admin-scoped token. New enrollments also process earlier waiters before taking a free seat. |
| 500 response | Use the correlation ID. Application logs contain exception type but not sensitive details; collect protected diagnostics without adding tokens or learner data. |
| Capacity mismatch at startup | Align `OFFERING_CAPACITY` with the persisted offering through an approved capacity-change procedure. Startup intentionally does not rewrite capacity. |
| Migration failure | Stop rollout, retain the previous application, preserve database state, and follow the database owner's recovery plan. Do not run Alembic downgrade against live data without an approved backup/restore procedure. |

## CLI fallback

Run `course-registration --capacity 2`; enter `quit` or EOF to stop with status
0. Ctrl-C exits with status 130. The CLI has no recovery after process exit
because state is in memory only.

## Verification record

Latest local verification after the production foundation changes:

- 67 unit tests passed.
- 31 integration tests discovered; 29 passed and 2 PostgreSQL concurrency
  tests skipped locally because `TEST_DATABASE_URL` and a PostgreSQL service
  were unavailable.
- 96.4% statement/line and 86.6% branch coverage.
- Ruff lint/format, mypy, `pip check`, Bandit, and pip-audit passed. pip-audit
  skipped the editable project distribution and found no known dependency
  vulnerabilities.
- Alembic migration smoke test passed against a temporary SQLite database.
- PostgreSQL row-lock concurrency and container build still require CI/a
  container-capable host. Gitleaks must also be confirmed by a successful
  remote workflow run.

These are development checks, not production sign-off.
