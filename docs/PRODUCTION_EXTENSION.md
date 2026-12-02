# Production Service Extension

## Status

This is an approved scope expansion of the original single-offering CLI
assessment. It records the target production architecture separately so the
assessment's original constraints and results remain traceable. This document
does not claim that production readiness has been achieved.

## Approved defaults

- **API:** FastAPI over HTTPS at the deployment edge; the application itself
  must not be exposed directly to the public internet.
- **Persistence:** PostgreSQL as the system of record, SQLAlchemy for database
  access, and Alembic for reviewed schema migrations. Production must reject
  SQLite and missing database configuration.
- **Concurrency:** A database transaction locks the offering row while checking
  capacity and changing enrollment/waitlist state. Database uniqueness
  constraints remain the final duplicate-prevention guard.
- **Identity:** OIDC bearer-token validation using configured issuer, audience,
  and JWKS URI. No development bypass is permitted in production. Enrollment
  and drop operate on the authenticated learner; administrative reads require
  an explicit administrative scope.
- **Prerequisites:** An injected trusted prerequisite-provider interface
  evaluates the learner at enrollment and again before waitlist promotion.
  Client-supplied eligibility is never authoritative. If the provider is absent
  or unavailable, enrollment fails closed; a drop may complete while leaving
  the seat open if no eligibility decision can safely be made.
  Production adapters are installed as exactly one Python entry point named
  `production` in the `course_registration.prerequisite_providers` group. The
  adapter must use bounded-time, non-logging checks; it is called while the
  offering transition is serialized so the provider must not perform an
  unbounded network wait.
- **Observability:** Liveness and readiness endpoints, structured logs with a
  validated/generated correlation ID, request/error metrics, and bounded
  graceful shutdown. No cache is introduced; it is not required for
  correctness.
- **Deployment:** The project will provide a container build and local
  PostgreSQL development configuration. A real production deployment target,
  secret manager, TLS termination, backup policy, and SLO must be supplied by
  the project owner before deployment.

## Production acceptance gates

1. Production configuration requires PostgreSQL, OIDC issuer/audience/JWKS,
   and a trusted prerequisite provider; no test or permissive fallback may
   silently activate.
2. Authenticated learners can enroll and drop only their own registration.
   Administrative listing is separately authorized.
3. Capacity, uniqueness, FIFO ordering, and drop-plus-promotion invariants hold
   under concurrent requests across multiple application processes.
4. Readiness reports PostgreSQL and prerequisite-provider availability;
   liveness does not depend on downstream services.
5. Migrations are forward/backward reviewed, deployment rollback is documented,
   and the PostgreSQL integration suite runs in CI.
6. CI secret scanning, dependency scanning, static security analysis, tests,
   type checks, and formatting all pass on the target commit.
7. An authorized reviewer approves identity/prerequisite integration,
   operational ownership, backup/restore evidence, and the deployment-specific
   threat model.

## Explicitly unresolved external inputs

- The actual OIDC issuer, audience, JWKS endpoint, and required claim/scope
  mapping.
- The authoritative prerequisite system and its adapter contract.
- Hosting platform, TLS ingress, secrets manager, PostgreSQL service/HA policy,
  backups, retention, and recovery objectives.
- Product-approved latency, throughput, availability, and rate-limit targets.

Until these are configured and independently verified, this repository can
provide a production-oriented service foundation but must not be represented as
ready for real learner traffic.
