# Production Service Architecture

## Boundary

The original assessment CLI remains available as a process-local demonstration.
The approved production extension adds a single-offering REST service backed by
PostgreSQL. It does not add a catalog, frontend, multi-term registration, or
payment workflow.

```text
Learner / staff client
        |
 TLS ingress, WAF and deployment-owned rate limits
        |
 FastAPI transport
   | OIDC JWT authentication
   | learner self-service routes / admin-scoped list route
   | correlation and metrics middleware
        |
 Enrollment / drop-promotion services
   | authoritative prerequisite-provider port
   | one SQL transaction per state transition
        |
 PostgreSQL
   | offering row lock serializes capacity transitions
   | uniqueness and check constraints guard persisted state
   | Alembic-managed schema
```

## Data and concurrency

- One configured `offering_id` is seeded at API startup. Its capacity must match
  the value persisted in PostgreSQL; a mismatch fails startup rather than
  silently changing capacity.
- The `registrations` table stores one active row per learner for this
  single-offering service. Waitlisted rows have a unique monotonic sequence;
  enrollment rows have no queue sequence.
- Every enrollment, drop, and promotion transition locks the offering row with
  `SELECT ... FOR UPDATE`, then commits or rolls back as one transaction.
  Multiple API processes therefore serialize against the shared database.
- Learner IDs come from the validated OIDC `sub` claim. No endpoint accepts a
  caller-selected learner ID for self-service enrollment or dropping.
- Eligibility is not stored as caller-authoritative data. A trusted installed
  adapter provides a bounded synchronous current eligibility decision; the
  adapter is rechecked at promotion time. It is invoked during the serialized
  drop/promotion transaction, so adapters must not perform unbounded network
  waits.
- An eligibility outage blocks new enrollment. A drop still commits, leaves the
  seat open, and returns `ELIGIBILITY_CHECK_UNAVAILABLE` when the queue cannot
  safely be evaluated.
- Once the provider recovers, the admin-scoped promotion endpoint retries
  filling open seats. New enrollments also process earlier eligible waiters
  before using any remaining capacity, preventing newcomers from bypassing the
  existing FIFO queue.

## API and security

- OIDC tokens are checked for RS256 signature, issuer, audience, expiry, and
  subject. Production issuer and JWKS URLs must use HTTPS.
- Learners can enroll or drop only the identity represented by their token.
  `GET /v1/registrations` requires `course-registration:admin`.
- Production mode fails closed when PostgreSQL or OIDC configuration is absent.
  A prerequisite adapter is loaded only from the installed Python entry-point
  group `course_registration.prerequisite_providers` under the name `production`.
  Without it, readiness remains false and enrollment returns 503.
- `/metrics` is unauthenticated for Prometheus compatibility and must be
  network-restricted by the deployment. The API binds to all container
  interfaces; it must sit behind TLS ingress and must not be exposed directly.
- Rate limiting and request-size limits are deployment-edge controls. They are
  not implemented in-process because no distributed gateway or rate-limit
  backend was selected.

## Operational behavior

- `/health/live` reports process liveness only.
- `/health/ready` checks PostgreSQL, OIDC configuration, and prerequisite-adapter
  readiness.
- Structured JSON application logs include a validated/generated correlation
  ID and omit learner identifiers, token values, SQL, and exception messages.
- Uvicorn is configured for a 30-second graceful shutdown window.
- Database schema changes use Alembic. Production startup does not create
  tables automatically; migrations must run before the service starts.
- No cache or asynchronous queue is used. Cache hit/miss and retry metrics are
  not applicable; deployment-level rate-limit metrics are not available to the
  application.

## Deployment blockers

This repository does not identify a real OIDC issuer, prerequisite source,
hosting provider, TLS ingress, secret manager, database HA/backup policy, or
availability SLO. The provider interface and container build are foundations,
not proof that those integrations exist. Production traffic remains blocked
until those inputs are supplied, a provider adapter is installed and tested, the
PostgreSQL CI job passes, and an authorized review signs off the deployment
threat model and recovery procedures.
