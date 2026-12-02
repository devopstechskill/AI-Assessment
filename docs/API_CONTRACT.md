# Service and CLI Contract

## Scope and transport

This contract follows the assignment's bounded service/CLI scope. It defines
transport-neutral operations and the minimal CLI boundary; **it does not define
HTTP endpoints, gRPC services, HTTP status codes, or an OpenAPI document**.
Adding a network API or generated OpenAPI snapshot would introduce a new public
transport not required by the assignment.

The service operates on one offering. It uses the starter's existing model and
eligibility source when present. In the no-starter fallback, capacity and
eligibility are supplied to the service; state is process-local and in-memory.

Start the stateful CLI session with:

```sh
course-registration --capacity 2
```

The CLI accepts one command per prompt:

| Command | Behavior |
|---|---|
| `enroll <learner-id> <eligible\|ineligible>` | Enrolls an eligible learner or queues them when full; ineligible learners receive a prerequisite error. |
| `drop <learner-id>` | Drops an enrolled learner and synchronously promotes the earliest eligible waiter. |
| `list [enrolled\|waitlisted]` | Reads the first page of up to 50 current registrations, optionally filtered by state; the CLI has no pagination option. |
| `help` | Prints supported commands. |
| `quit` / `exit` | Ends the process and discards in-memory state. |

Commands and state exist only for the lifetime of this process. Starting a new
CLI process starts a fresh offering state. Each command line is limited to 1,024
characters; learner identifiers are separately limited to 64 valid ASCII
characters.

## Service operations

### Enroll

- **Service operation:** `EnrollmentService.enroll(learner_id, eligible)`.
- **Inputs:** `learner_id` is a string of 1-64 characters; it starts with an
  ASCII letter or digit and contains only letters, digits, `.`, `_`, `:`, or
  `-`. `eligible` is a boolean supplied by the no-starter fallback; an existing
  prerequisite source remains authoritative when present.
- **Behavior:** A valid, eligible learner is enrolled if a seat is available or
  added once to the end of the FIFO waitlist if full. Ineligible learners are
  neither enrolled nor waitlisted.
- **Result:** `EnrollmentResult`, with `learner_id` and an `outcome` of
  `ENROLLED`, `WAITLISTED`, `ALREADY_ENROLLED`, or `ALREADY_WAITLISTED`.
- **Duplicate behavior:** Returns existing active state without mutation or
  waitlist position change.

The CLI command maps to this operation and emits the result as compact JSON:

```json
{"learner_id":"learner-17","outcome":"WAITLISTED"}
```

### Drop

- **Service operation:** `DropPromotionService.drop(learner_id)`.
- **Input:** `learner_id`, validated by the same rule as enrollment.
- **Behavior:** Drops only a currently enrolled learner. A valid drop opens one
  seat and synchronously promotes the earliest eligible waitlisted learner,
  skipping but retaining ineligible entries. If no eligible learner exists, the
  seat remains open.
- **Result:** `DropResult`, with `learner_id`, `dropped: true`, and
  `promotion` equal to `PROMOTED` or `NO_ELIGIBLE_WAITER`.
- **Failure behavior:** A learner not currently enrolled produces `NOT_ENROLLED`
  and does not mutate state.

The CLI maps the operation result to compact JSON:
```json
{"learner_id":"learner-17","dropped":true,"promotion":"PROMOTED"}
```

## Error catalogue

All service-boundary errors use the stable machine-readable `ErrorCode` enum.
Messages are safe for callers and must not contain exception details, stack
traces, SQL, file paths, or secrets.

| Code | Meaning | CLI exit code |
|---|---|---:|
| `VALIDATION_FAILED` | Input is syntactically invalid or required data is absent. | 2 |
| `PREREQUISITE_NOT_MET` | Learner does not satisfy the prerequisite rule. | 3 |
| `RESOURCE_NOT_FOUND` | Requested offering or resource does not exist. | 3 |
| `CONFLICT` | Operation conflicts with current offering state. | 3 |
| `ALREADY_ENROLLED` | Learner is already enrolled; no mutation occurred. | 3 |
| `ALREADY_WAITLISTED` | Learner is already waitlisted; queue position is unchanged. | 3 |
| `NOT_ENROLLED` | Drop requested for a learner who is not enrolled. | 3 |
| `RATE_LIMITED` | Reserved for an existing caller boundary that already enforces limits; no rate limiter is added by this feature. | 3 |
| `INTERNAL_ERROR` | Unexpected failure; details are logged locally and omitted from the caller response. | 1 |

`ErrorResponse` serializes as the following compact JSON envelope on CLI stderr:

```json
{"error":{"code":"VALIDATION_FAILED","message":"Request validation failed."}}
```

Domain failures must use the defined `DomainError` hierarchy. At the CLI
exception boundary, domain errors map to their stable code and a code-specific
safe message. Unexpected exceptions return only the generic `INTERNAL_ERROR`
envelope; the internal logger records only the exception type, not its message
or traceback. No SQL, raw learner ID, or secret is written to caller-facing
errors or application logs.

## Versioning and compatibility

The current service contract is version `0.1.0`, matching the package version.
There is no network protocol version or HTTP compatibility promise. Changes to error-code meanings, service inputs, or outcomes require updating
this document and the corresponding unit tests.

## OpenAPI / schema snapshot

Not applicable: this deliverable exposes no HTTP API. Typed application result
objects and the CLI's explicit JSON mapping form the current contract. If a
future approved scope introduces HTTP, define the protocol and schema-generation
tool in a separate architecture decision before adding OpenAPI artifacts.
