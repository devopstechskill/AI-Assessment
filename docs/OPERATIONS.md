# Operational Lifecycle

The CLI remains an in-memory assessment path. The approved production
extension adds a synchronous FastAPI service, PostgreSQL, OIDC, and a
trusted prerequisite-provider port. It has no cache or background queue.
Deployment-specific TLS, rate limits, secrets, backups, and monitoring access
remain the operator's responsibility.

| Concern | API behavior |
|---|---|
| Liveness | `GET /health/live` checks only that the process can respond. |
| Readiness | `GET /health/ready` checks PostgreSQL, OIDC configuration, and the prerequisite provider. It returns `503` until all critical dependencies are ready. |
| Metrics | `/metrics` exposes request counters and request-latency histograms. It must be network-restricted. No cache-hit/miss or retry metrics exist because the service has no cache or retry loop. |
| Rate limiting | Not implemented in-process. Apply shared limits at the TLS ingress/API gateway; `RATE_LIMITED` remains a reserved error code. |
| Correlation | A validated `X-Correlation-Id` is adopted; malformed or absent values are replaced with a generated ID and returned in the response header. A context variable propagates it to structured application logs. |
| Logging | JSON application logs contain event, severity, and correlation ID. Unexpected failures add the exception type only; learner IDs, token values, SQL, and exception messages are excluded. Uvicorn access logs are disabled to avoid raw request logging. |
| Dependency outages | Database failure causes readiness to fail; state-changing transaction errors are surfaced and rolled back. Prerequisite failure blocks enrollment. During drop, an unavailable eligibility decision leaves the seat open and returns `ELIGIBILITY_CHECK_UNAVAILABLE`. |
| Graceful shutdown | Uvicorn waits up to 30 seconds for in-flight requests. There is no background queue to drain. |
| Cache | None. The authoritative database is read for decisions; cache degradation/fail-open behavior is not applicable. |

## Database lifecycle

Production schema is managed with Alembic. The API does not auto-create tables
in production. Apply reviewed migrations before deploying the new application
version. The configured offering is inserted once; a capacity mismatch is a
startup error. Application rollback should retain a backward-compatible schema
and must not use a destructive downgrade against live registrations.

## Verification commands

```sh
curl -i http://127.0.0.1:8000/health/live
curl -i http://127.0.0.1:8000/health/ready
curl -i http://127.0.0.1:8000/metrics
python -m unittest discover -s tests/unit -t .
python -m unittest discover -s tests/integration -t .
```

PostgreSQL outage behavior and cross-connection concurrency run in CI with a
disposable PostgreSQL service. The local SQLite tests verify API response and
transaction behavior but do not prove PostgreSQL locking semantics.

## Current operational blockers

- No real OIDC issuer, audience, JWKS endpoint, or scope mapping is configured.
- No production prerequisite-provider adapter is supplied or installed.
- No hosting platform, ingress/TLS policy, secrets manager, rate-limit policy,
  database HA/backup plan, or recovery objective is specified.
- The image build has not been run locally because Docker is unavailable.

Until these are supplied and exercised, this is a production-oriented
application foundation, not a production deployment.
