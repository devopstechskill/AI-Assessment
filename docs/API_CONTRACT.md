# Service and API Contract

The CLI contract preserves the original assessment behavior. The user-approved
production extension adds an authenticated REST API backed by PostgreSQL; see
[PRODUCTION_EXTENSION.md](./PRODUCTION_EXTENSION.md) for the scope decision.
Both transports call the same enrollment/drop services and retain the one
offering FIFO policy: ineligible waiters are skipped and retained.

## CLI contract

Start a process-local demonstration session:

```sh
course-registration --capacity 2
```

| Command | Behavior |
|---|---|
| `enroll <learner-id> <eligible\|ineligible>` | Enrolls an eligible learner or queues them when full. |
| `drop <learner-id>` | Drops an enrollment and synchronously attempts FIFO promotion. |
| `list [enrolled\|waitlisted]` | Shows the first page of up to 50 records. |
| `help`, `quit`, `exit` | Prints help or exits. |

State is lost when the process exits. Learner IDs are limited to 1-64 ASCII
characters; CLI command lines are limited to 1,024 characters.

## HTTP API

Production mode requires PostgreSQL, OIDC configuration, and an installed
trusted prerequisite-provider adapter. The API does not accept a learner ID or
eligibility value from the self-service request body. The authenticated OIDC
`sub` identifies the learner.

| Method and path | Authorization | Success behavior |
|---|---|---|
| `GET /health/live` | None | `200 {"status":"alive"}`; checks process only. |
| `GET /health/ready` | None | `200` when required dependencies are ready, otherwise `503`. |
| `GET /metrics` | Network policy | Prometheus text format; deployment must restrict access. |
| `POST /v1/registrations` | Valid OIDC bearer token | `201` enrolled, `202` waitlisted, `200` existing active state. |
| `DELETE /v1/registrations/me` | Valid OIDC bearer token | `200` with drop and promotion outcome; only drops the caller's enrollment. |
| `POST /v1/registrations/promote` | `course-registration:admin` scope | Retries promotion into currently open seats after dependency recovery. |
| `GET /v1/registrations` | `course-registration:admin` scope | `200` with bounded pagination (`offset`, `limit` up to 100). |

Enrollment and drop are idempotent for a learner's current active state.
Capacity checks, uniqueness, drop, and promotion are serialized inside a
PostgreSQL transaction that locks the configured offering row. Waitlisted
learners are checked again by the trusted prerequisite provider at promotion.

### Example requests

```sh
curl -i http://localhost:8000/health/live
curl -i http://localhost:8000/health/ready
curl -i -H 'Authorization: Bearer <OIDC_ACCESS_TOKEN>' \
  -X POST http://localhost:8000/v1/registrations
curl -i -H 'Authorization: Bearer <OIDC_ACCESS_TOKEN>' \
  -X DELETE http://localhost:8000/v1/registrations/me
curl -i -H 'Authorization: Bearer <ADMIN_OIDC_ACCESS_TOKEN>' \
  'http://localhost:8000/v1/registrations?offset=0&limit=50'
```

Replace placeholders with tokens from the configured identity provider. Never
put real bearer tokens in committed files, shell history, or logs. `/metrics`
must not be exposed publicly.

### HTTP error responses

Application/domain errors use a sanitized envelope:

```json
{"error":{"code":"VALIDATION_FAILED","message":"Request validation failed."}}
```

| Status | Meaning |
|---:|---|
| `400` | Invalid request or query parameter. |
| `401` | Missing or invalid OIDC bearer token. |
| `403` | Prerequisite failure or insufficient administrative scope. |
| `404` | No current enrollment to drop, or requested resource absent. |
| `409` | Conflicting active state or capacity operation. |
| `429` | Reserved error code; rate limiting must be supplied by the deployment edge and is not implemented in-process. |
| `500` | Unexpected failure, returned without internal exception details. |
| `503` | Database, identity configuration, or prerequisite dependency unavailable. A failed prerequisite check does not create an enrollment. |

If a prerequisite outage occurs during drop-time promotion, the drop still
commits, the seat remains open, and the response reports
`ELIGIBILITY_CHECK_UNAVAILABLE`. It does not claim promotion succeeded. Once
the provider recovers, an admin can call `POST /v1/registrations/promote`; a
new enrollment also fills existing eligible waiters before admitting a newer
learner into an open seat.

## Service outcomes

Enrollment results are `ENROLLED`, `WAITLISTED`, `ALREADY_ENROLLED`, or
`ALREADY_WAITLISTED`. A drop result contains `dropped: true` and a promotion
outcome: `PROMOTED`, `NO_ELIGIBLE_WAITER`, or
`ELIGIBILITY_CHECK_UNAVAILABLE`.

The CLI uses compact JSON on stdout and a stable sanitized error envelope on
stderr. Unexpected CLI failures return only `INTERNAL_ERROR`; application logs
omit exception text and learner identifiers.
