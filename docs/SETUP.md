# Setup and Run Guide

## Requirements

- Python 3.12 or newer.
- PostgreSQL for production or PostgreSQL integration tests.
- Docker is optional for building the container image; it is not required for
  the CLI or SQLite-backed tests.

## Install

From the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pip check
```

Runtime dependencies include FastAPI, SQLAlchemy, Alembic, Psycopg, PyJWT,
Prometheus client, and Uvicorn. Development tools include Ruff, mypy, Bandit,
coverage, pip-audit, and the Starlette-compatible API test client.

## Run the original CLI

```sh
course-registration --capacity 2
```

Use `enroll <learner-id> <eligible|ineligible>`, `drop <learner-id>`,
`list [enrolled|waitlisted]`, `help`, or `quit`. This mode is intentionally
process-local and remains useful for the original assessment.

## Run the API locally

Development mode defaults to SQLite and creates its tables at startup:

```sh
export APP_ENV=development
export DATABASE_URL='sqlite+pysqlite:///./course-registration.db'
export OFFERING_ID='local-offering'
export OFFERING_CAPACITY='2'
course-registration-api
```

The local API starts with no identity or prerequisite provider configured.
`GET /health/live` should return `200`; readiness should return `503`, and
registration requests fail closed until an OIDC verifier and trusted prerequisite
provider are configured. This default is deliberate: there is no fake local
identity or client-supplied eligibility bypass.

The trusted prerequisite adapter must be installed as one Python entry point
named `production` in the `course_registration.prerequisite_providers` group.
It must implement `is_eligible(learner_id)` and `check_ready()`. Eligibility
checks run within the serialized drop/promotion transaction and therefore must
be bounded and must not perform unbounded network waits.

## Production environment variables

| Variable | Required | Purpose |
|---|---|---|
| `APP_ENV` | Yes | Set to `production`; disables automatic schema creation and interactive API docs. |
| `DATABASE_URL` | Yes | PostgreSQL URL using `postgresql+psycopg://...`. |
| `OFFERING_ID` | Yes | Stable identifier for the single configured offering. |
| `OFFERING_CAPACITY` | Yes | Positive integer; must match the persisted offering capacity. |
| `OIDC_ISSUER` | Yes | Exact token issuer; HTTPS required. |
| `OIDC_AUDIENCE` | Yes | Audience expected in access tokens. |
| `OIDC_JWKS_URL` | Yes | Signing-key set URL; HTTPS required. |

Use the deployment secret manager for database credentials and do not commit
tokens, passwords, private keys, or production configuration. The API validates
RS256 signatures and checks issuer, audience, expiry, and subject. Learners can
only act on their own OIDC subject; admin listing requires
`course-registration:admin`.

Before starting in production, run reviewed migrations:

```sh
APP_ENV=production DATABASE_URL="$DATABASE_URL" alembic upgrade head
course-registration-api
```

Do not run Alembic downgrade against live registration data as an application
rollback strategy. Prefer a compatible application rollback and retain the
forward schema; any destructive schema operation requires an approved backup
and recovery plan.

## Health and API walkthrough

Start the API with the local development settings above, then:

```sh
curl -i http://127.0.0.1:8000/health/live
curl -i http://127.0.0.1:8000/health/ready
curl -i http://127.0.0.1:8000/metrics
```

Expected locally before providers are configured: liveness `200`, readiness
`503`, and metrics `200`. The authenticated registration commands below require
real tokens and a configured trusted provider; placeholders are not credentials:

```sh
curl -i -H 'Authorization: Bearer <OIDC_ACCESS_TOKEN>' \
  -X POST http://127.0.0.1:8000/v1/registrations
curl -i -H 'Authorization: Bearer <OIDC_ACCESS_TOKEN>' \
  -X DELETE http://127.0.0.1:8000/v1/registrations/me
curl -i -H 'Authorization: Bearer <ADMIN_OIDC_ACCESS_TOKEN>' \
  'http://127.0.0.1:8000/v1/registrations?offset=0&limit=50'
```

Do not expose `/metrics` publicly. Put the API behind TLS ingress with
deployment-level rate limiting and request-size limits. `/docs` and OpenAPI
are disabled in production.

## Tests and checks

```sh
python -m compileall -q course_registration tests scripts
python -m unittest discover -s tests/unit -t .
python -m unittest discover -s tests/integration -t .
ruff check .
ruff format --check .
mypy
bandit -c pyproject.toml -r course_registration
pip-audit --skip-editable
```

Set `TEST_DATABASE_URL` to a disposable PostgreSQL database to run the
multi-connection concurrency integration tests. CI provisions PostgreSQL for
that test tier. Never point tests at a database containing real registrations.

## Container

Build the API image with:

```sh
docker build -t course-registration:local .
```

The image runs as a non-root user and has an HTTP liveness health check. Docker
was not available in the implementation environment, so this build command
still requires verification on a container-capable host.
