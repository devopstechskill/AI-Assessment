# Course Registration Waitlist

Single-offering enrollment, drop, and FIFO waitlist promotion. The project
retains the original Python CLI assessment and now also contains a
production-oriented FastAPI/PostgreSQL service foundation, added with explicit
user approval.

**The production service is not ready for learner traffic yet.** The real OIDC
issuer, trusted prerequisite adapter, deployment target, TLS ingress, secrets
management, and recovery policy have not been supplied. Until configured and
reviewed, production readiness must remain pending...

## CLI assessment quickstart

Requires Python 3.12 or newer:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
course-registration --capacity 2
```

Commands: `enroll <learner-id> <eligible|ineligible>`, `drop <learner-id>`,
`list [enrolled|waitlisted]`, `help`, and `quit`. CLI state is process-local and
disappears on exit. This preserves the original assessment behavior.

## API service foundation

Install the package and configure PostgreSQL, OIDC, and a trusted prerequisite
provider before production use. Production requires `DATABASE_URL`,
`OFFERING_CAPACITY`, `OFFERING_ID`, `OIDC_ISSUER`, `OIDC_AUDIENCE`, and
`OIDC_JWKS_URL`; OIDC URLs must use HTTPS. The prerequisite adapter is installed
as the `production` entry point in the
`course_registration.prerequisite_providers` group. Without it, readiness stays
false and enrollments fail closed.

```sh
export APP_ENV=production
export DATABASE_URL='postgresql+psycopg://<user>@<host>/<database>'
export OFFERING_ID='<offering-id>'
export OFFERING_CAPACITY='<positive-integer>'
export OIDC_ISSUER='https://<issuer>/'
export OIDC_AUDIENCE='<api-audience>'
export OIDC_JWKS_URL='https://<issuer>/.well-known/jwks.json'
.venv/bin/alembic upgrade head
course-registration-api
```

Do not put real credentials in shell history or commit them; use the deployment
platform's secret manager. The service must sit behind TLS ingress and
deployment-owned rate and request-size limits. `/metrics` must be restricted to
the monitoring network.

## HTTP API summary

| Method and path | Access | Behavior |
|---|---|---|
| `GET /health/live` | Unauthenticated | Process liveness only. |
| `GET /health/ready` | Unauthenticated | Readiness for database, identity configuration, and prerequisite adapter. |
| `GET /metrics` | Network-restricted | Prometheus-compatible request counters and latency histogram. |
| `POST /v1/registrations` | OIDC learner token | Enrolls the token subject or joins the waitlist; eligibility is checked by the trusted adapter. |
| `DELETE /v1/registrations/me` | OIDC learner token | Drops only the token subject's enrollment and attempts FIFO promotion. |
| `POST /v1/registrations/promote` | `course-registration:admin` scope | Retries promotion into any open seats after prerequisite recovery. |
| `GET /v1/registrations` | `course-registration:admin` scope | Lists a bounded, paginated view of registrations. |

See [docs/API_CONTRACT.md](./docs/API_CONTRACT.md) for request/response and error
semantics, and [docs/PRODUCTION_ARCHITECTURE.md](./docs/PRODUCTION_ARCHITECTURE.md)
for transaction and security boundaries.

## Verification

```sh
python -m compileall -q course_registration tests scripts
python -m unittest discover -s tests/unit -t .
python -m unittest discover -s tests/integration -t .
ruff check .
ruff format --check .
mypy
```

The local PostgreSQL concurrency tests run when `TEST_DATABASE_URL` is set; CI
provides a PostgreSQL service for that integration tier. SQLite-backed tests
cover API behavior and local repository semantics, not PostgreSQL row-lock
behavior.

## Requirement and scenario coverage

The original functional requirements FR-1 through FR-9 are preserved in
[requirements.md](./requirements.md). Their original CLI-level mapping is in
[docs/TEST_STRATEGY.md](./docs/TEST_STRATEGY.md); the production extension adds
API authentication, persistence, readiness, and outage cases.

## Documentation index

- [Original requirements](./requirements.md)
- [Original assessment architecture](./architecture.md)
- [Production extension scope](./docs/PRODUCTION_EXTENSION.md)
- [Production architecture](./docs/PRODUCTION_ARCHITECTURE.md)
- [Implementation plan](./implementation-plan.md)
- [API contract](./docs/API_CONTRACT.md)
- [Local setup](./docs/SETUP.md)
- [Test strategy](./docs/TEST_STRATEGY.md)
- [Architecture decisions](./docs/DECISIONS.md)
- [Assumptions](./docs/ASSUMPTIONS.md)
- [Risks and tradeoffs](./docs/RISKS_AND_TRADEOFFS.md)
- [Security review](./docs/SECURITY_REVIEW.md)
- [Operational lifecycle](./docs/OPERATIONS.md)
- [Runbook](./docs/RUNBOOK.md)
- [Production readiness](./docs/PRODUCTION_READINESS.md)
- [Engineering review](./docs/ENGINEERING_REVIEW.md)
- [AI prompt traceability](./docs/AI_PROMPTS.md)
- [AI use record](./docs/AI_USE_RECORD.md)
- [Contributing guide](./CONTRIBUTING.md)
- [Repository agent guidance](./AGENTS.md)
