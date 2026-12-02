# Single-Offering Course Registration Architecture

> This document records the original assessment's CLI/in-memory fallback
> architecture. The subsequently approved production API/PostgreSQL extension
> has its own current design in
> [docs/PRODUCTION_ARCHITECTURE.md](docs/PRODUCTION_ARCHITECTURE.md); that
> extension supersedes the fallback technology decisions where they conflict,
> while the original assignment requirements remain unchanged.

## 1. Scope and architecture position

This design covers enrollment, drop, prerequisite checks, and FIFO waitlist
promotion for one course offering, as defined in [requirements.md](./requirements.md).
The repository currently contains no implementation, dependency manifest, or
database configuration. Therefore, the design is starter-first: reuse an existing
transport, runtime, persistence layer, and test conventions if subsequently
provided. Do not introduce a new database or deployment layer for this bounded
feature.

If no suitable starter implementation exists, use a small service/CLI and an
in-memory, process-local store. That fallback demonstrates the behavior but is
not durable or cross-process safe.

## 2. Layered architecture

```mermaid
flowchart TD
    Caller[Learner / Registration Service Caller]
    subgraph Transport[API / Transport]
        ExistingAPI[Existing application API, if present]
        CLI[Minimal CLI fallback, if needed]
    end
    subgraph Service[Application Boundary]
        Validation[Request validation and result mapping]
        Enrollment[Enrollment application service]
        Drop[Drop and promotion application service]
        Eligibility[Prerequisite eligibility evaluator]
    end
    subgraph State[Persistence / Cache]
        Repository[Offering state repository]
        Store[(Existing persistence as system of record)]
        Memory[(In-memory single-process fallback)]
        Cache[Cache: none]
    end

    Caller --> ExistingAPI
    Caller --> CLI
    ExistingAPI --> Validation
    CLI --> Validation
    Validation --> Enrollment
    Validation --> Drop
    Enrollment --> Eligibility
    Drop --> Eligibility
    Enrollment --> Repository
    Drop --> Repository
    Repository --> Store
    Repository -. only when no starter persistence exists .-> Memory
    Repository -. not used .-> Cache
```

### Core data model

Represent state for one offering. Map names to the starter's existing model where
possible; these are conceptual fields, not a required schema migration.

| Concept | Minimum information | Invariant |
|---|---|---|
| Offering | Offering identifier (or implicit single-offering scope), capacity | Capacity is positive and fixed for this feature; enrolled count never exceeds it. |
| Enrollment | Learner identifier, enrolled state, UTC `created_at` and `updated_at` timestamps | A learner is enrolled at most once and cannot also be waitlisted. |
| Waitlist entry | Learner identifier, stable enqueue sequence, UTC `created_at` and `updated_at` timestamps, eligibility input/reference if needed by the starter | One active entry per learner; order is stable across retries. Ineligible entries remain queued and may be rechecked later. |

Eligibility is a decision at enrollment and at promotion time. Use the existing
prerequisite source where available. In a no-model fallback, a boolean eligibility
input is sufficient. Do not persist a stale eligibility snapshot as the sole
promotion authority if the starter can determine current eligibility.

## 3. Component responsibilities and data flow

### Components

- **Composition root:** The `bootstrap` module constructs the clock, repository,
  application services, and CLI session. It is the only layer that wires
  infrastructure implementations into the transport.
- **API/Transport:** Existing API or minimal CLI receives enroll/drop requests;
  no new frontend is introduced. It translates command input/output only and
  depends on application services, not persistence or domain entities.
- **Validation and result mapping:** Validates learner identifier and required
  inputs before state mutation. Maps expected outcomes to stable result values
  and emits the transport-neutral JSON error envelope at the CLI boundary.
- **Enrollment application service:** Checks existing active state, evaluates
  eligibility, then enrolls if capacity remains or appends to the waitlist.
- **Drop/promotion application service:** Verifies an active enrollment, removes
  it, and selects the earliest currently eligible queued learner for the opened
  seat. Ineligible learners are skipped and retained.
- **Eligibility evaluator:** Applies the existing prerequisite rule; in the
  fallback, consumes the explicit eligibility input.
- **Offering state repository:** Encapsulates state access and the atomicity/
  locking behavior appropriate to the backing store. Enforces no duplicate active
  learner state, bounded pagination, FIFO queue ordering, and audit timestamps.
  The no-starter fallback uses a process-local lock and rollback-capable
  transaction context; it is not durable.
- **Persistence:** Existing starter persistence is authoritative when present.
  Otherwise a process-local in-memory store is the sole source of truth.
- **Cache:** None. Enrollment counts and queue positions are correctness-critical
  and should not be served from a second, potentially stale copy.
- **Background/reporting:** No background worker or reporting pipeline is
  required. Promotion is synchronous with the drop that opens a seat. Any
  operational logging follows existing conventions and must not expose sensitive
  learner data.

### Write path

1. Transport decodes the request; validation rejects malformed inputs before any
   state mutation.
2. The application service obtains the offering's serialization mechanism
   (transaction, row lock, or process-local lock, depending on the starter).
3. Enrollment checks duplicate state and current eligibility, then updates the
   enrollment or appends a uniquely ordered waitlist entry.
4. Drop verifies the learner is enrolled, removes that record, and evaluates the
   queue in FIFO order until it finds the first eligible learner or exhausts the
   queue.
5. Removal and promotion decision/state update commit as one logical operation.
   The operation returns its explicit outcome after commit.

### Read path

The CLI has a read operation for the current registrations. Its query service
reads the authoritative repository and returns application-level view values;
the CLI performs JSON mapping without accessing repository entities. No separate
reporting store or cache is added.

### Background and reporting paths

There are no required asynchronous paths. Promotion occurs inside the drop
operation so that a caller does not observe an opened seat while required
promotion work is still pending. If an existing persistence system makes that
atomic transition impossible, surface the limitation and use its established
transaction/outbox pattern rather than silently pretending the update is atomic.

## 4. Technology stack selection

The repository currently has no code or manifest to identify an existing runtime.
For the permitted no-starter fallback, the selected stack is Python 3 with
standard-library facilities, a small CLI boundary, in-memory state, and
`unittest`. If a runnable starter is supplied, its established runtime and
conventions take precedence.

| Concern | Selection | Rationale | Explicitly rejected alternatives |
|---|---|---|---|
| Runtime/language | Python 3; reuse a different starter runtime if one is provided. | Readable, widely supported for small services and CLI tools; standard library is sufficient for this bounded feature and avoids dependency overhead. | Introducing a new language/framework if a suitable starter stack exists. |
| Transport | Existing application boundary if supplied; otherwise a minimal Python CLI. | The requirement is a service slice, not a frontend or new public API. | New frontend, standalone network API, or API gateway. |
| Persistence/system of record | Existing starter persistence, if any; otherwise one process-local Python in-memory store. | Respects supplied architecture while keeping the fallback minimal. | New database, distributed cache, or dual-write state. |
| Cache | None. | Capacity and FIFO ordering are correctness-sensitive; an independent cache adds invalidation risk without a stated read workload. | Redis or local cache for enrollment/waitlist state. |
| Concurrency | Preserve existing transaction/locking pattern; fallback serializes state transitions with a process-local lock where concurrent calls are supported. | Prevents over-capacity enrollment and duplicate state while matching the repository. | Optimistic uncoordinated read/write or distributed lock infrastructure. |
| Testing | Existing test framework and conventions; fallback uses Python's `unittest`. | Built into Python and supports focused tests without external services or dependencies. | Adding a third-party test framework for this small slice. |
| Build and quality tooling | `pyproject.toml` with setuptools packaging; optional development tools: Ruff, mypy, Bandit, coverage.py, pip-audit, pre-commit, and Gitleaks in CI. | Keeps runtime dependencies empty while providing repeatable lint, formatting, strict typing, coverage, and security checks. | Web/ORM/DB/cache/Testcontainers dependencies and added runtime libraries; all are unnecessary for this slice. |
| Observability | JSON-formatted unexpected-error logs containing only event and exception type; no metrics backend or correlation headers. | Makes failures explicit without expanding the deployment footprint or logging learner-sensitive data. | New monitoring stack or logging of learner-sensitive data. |

## 5. Core transaction sequences

### Journey 1: Enroll with an available seat

```mermaid
sequenceDiagram
    actor Learner
    participant T as API/CLI
    participant V as Validation
    participant S as Enrollment Service
    participant E as Eligibility Evaluator
    participant R as Offering Repository

    Learner->>T: Enroll(learnerId)
    T->>V: Validate request
    V-->>T: Valid
    T->>S: Enroll(learnerId)
    S->>R: Begin serialized state transition
    S->>R: Check existing active state and available capacity
    S->>E: Check prerequisite
    E-->>S: Eligible
    S->>R: Add enrollment
    S->>R: Commit
    S-->>T: Enrolled
    T-->>Learner: Enrollment confirmed
```

### Journey 2: Enroll when full and join the waitlist

```mermaid
sequenceDiagram
    actor Learner
    participant T as API/CLI
    participant V as Validation
    participant S as Enrollment Service
    participant E as Eligibility Evaluator
    participant R as Offering Repository

    Learner->>T: Enroll(learnerId)
    T->>V: Validate request
    V-->>T: Valid
    T->>S: Enroll(learnerId)
    S->>R: Begin serialized state transition
    S->>R: Check existing state and capacity
    R-->>S: Full
    S->>E: Check prerequisite
    E-->>S: Eligible
    S->>R: Append one FIFO waitlist entry
    S->>R: Commit
    S-->>T: Waitlisted(position/result)
    T-->>Learner: Waitlist confirmation
```

### Journey 3: Duplicate request

```mermaid
sequenceDiagram
    actor Learner
    participant T as API/CLI
    participant S as Enrollment Service
    participant R as Offering Repository

    Learner->>T: Repeat enroll(learnerId)
    T->>S: Enroll(learnerId)
    S->>R: Begin serialized state transition
    S->>R: Find active learner state
    R-->>S: Already enrolled or waitlisted
    S->>R: End without mutation
    S-->>T: Existing state (no duplicate)
    T-->>Learner: Existing state reported
```

### Journey 4: Drop and promote, skipping an ineligible learner

```mermaid
sequenceDiagram
    actor Learner
    participant T as API/CLI
    participant D as Drop/Promotion Service
    participant R as Offering Repository
    participant E as Eligibility Evaluator

    Learner->>T: Drop(learnerId)
    T->>D: Drop(learnerId)
    D->>R: Begin serialized state transition
    D->>R: Verify enrollment and remove it
    loop Waitlist in FIFO order
        D->>R: Read next queued learner
        R-->>D: Learner and queue sequence
        D->>E: Check current prerequisite
        E-->>D: Eligible or ineligible
        Note over D,R: Ineligible entries remain queued; continue to next entry
    end
    D->>R: Enroll first eligible learner, if any
    D->>R: Commit drop and promotion state
    D-->>T: Dropped; promotion outcome
    T-->>Learner: Drop result
```

### Journey 5: Invalid or repeated drop

```mermaid
sequenceDiagram
    actor Learner
    participant T as API/CLI
    participant V as Validation
    participant D as Drop/Promotion Service
    participant R as Offering Repository

    Learner->>T: Drop(malformed or non-enrolled learnerId)
    T->>V: Validate request
    alt Malformed input
        V-->>T: Invalid request
    else Valid identifier
        V->>D: Drop(learnerId)
        D->>R: Check enrollment
        R-->>D: Not enrolled
        D-->>V: Not enrolled; no mutation
        V-->>T: Not enrolled result
    end
    T-->>Learner: Clear failure result
```

## 6. Quality gates

The gates are sequential review checkpoints for this bounded feature. Passing a
gate does not authorize scope expansion, and G-9 is not a deployment requirement.

| Gate | Name | Exit evidence |
|---|---|---|
| G-1 | Contract Freeze | Scope, operation outcomes, assumptions, eligibility rule, and ineligible-skip policy are reviewed against `requirements.md`; no unresolved behavioral ambiguity blocks implementation. |
| G-2 | Architecture and Data Review | Existing interfaces/persistence have been inspected; chosen state model, system of record, transaction boundary, and fallback limitations are documented. |
| G-3 | Security and Input Review | Learner inputs are validated; no secrets or unnecessary personal data are introduced; errors do not disclose internal details. Existing authorization boundaries are preserved. Applicable static security, dependency vulnerability, and secret scans are completed, with high/critical findings resolved or formally dispositioned. |
| G-4 | Implementation Review | Service responsibilities are separated consistently with the starter; duplicate handling, capacity enforcement, drop, and promotion follow the frozen contract. |
| G-5 | Unit and Invariant Tests | Focused tests cover every functional requirement, including state preservation on errors and ineligible queue skipping/retention. Application code exceeds 80% statement/line and 80% branch coverage; generated/test code is excluded, not business logic. |
| G-6 | Concurrency and Persistence Review | Existing transaction/locking behavior is preserved and tested where applicable; in-memory fallback limitations are explicit. |
| G-7 | Integration and Runtime Verification | Project build/run, test, and applicable lint/type-check commands succeed in the starter environment; end-to-end operation results are checked through the supported service/CLI boundary. Coverage results and security scan outputs are reproducible and documented. |
| G-8 | Documentation and AI-Use Evidence | Setup/test instructions, design, assumptions, risks, AI prompts/use decisions, and verification evidence are complete and agree with implementation. |
| G-9 | Production Readiness Review | Reviewer confirms no known invariant-breaking issue, accepted limitations are visible, logs/errors are safe, required coverage thresholds are met, and no high/critical security findings remain unresolved or without formal disposition. The feature is suitable for integration into its containing application. Deployment, uptime certification, and production infrastructure are explicitly outside this assignment. |

### Phase 7 verification boundary

The concurrency tests exercise serialized in-memory enrollment and verify
capacity and record counts under duplicate and burst requests. Counts are
derived from synchronized repository state; the implementation has no mutable
counter that could lose increments. HTTP 429 behavior and async-queue saturation
are not testable here because the approved design has no HTTP endpoint, rate
limiter, or background queue.

### Phase 8 operational boundary

The CLI emits sanitized JSON logs for unexpected failures and exits cleanly on
EOF, `quit`, or Ctrl-C. HTTP health/readiness probes, Prometheus/Micrometer
metrics, `X-Correlation-Id`/MDC propagation, dependency-outage tests, and
server/queue draining are not applicable: this implementation has no network
server, database, cache, or asynchronous worker. See
[docs/OPERATIONS.md](./docs/OPERATIONS.md) for the phase-by-phase disposition.
