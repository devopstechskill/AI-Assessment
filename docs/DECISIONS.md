# Architecture Decision Records

These ADR-lite records define the default design for the bounded feature in
[requirements.md](../requirements.md). They remain subordinate to an existing
starter contract when the repository provides one. The repository currently
contains no application stack or persistence configuration, so decisions marked
as fallback are provisional and must not be mistaken for deployed infrastructure.

## AD-1: Keep the service boundary to one offering

- **Status:** Accepted
- **Context:** The assignment explicitly limits the feature to one offering.
- **Decision:** Implement only enrollment, drop, prerequisite evaluation, and FIFO
  promotion for one offering. Reuse an existing application boundary or provide
  a minimal CLI if none exists.
- **Consequences:** The service is small and testable; offering discovery,
  multi-term behavior, and administrative workflows are not supported.
- **Alternatives:** Build a general course-registration platform; rejected as
  outside scope.

## AD-2: Use Python 3 for the no-starter fallback

- **Status:** Accepted, conditional on no runnable starter
- **Context:** The project currently provides no manifest or implementation to
  identify a specific stack. The assignment permits a small service or CLI with
  an in-memory store when no suitable starter is provided.
- **Decision:** Use Python 3, standard-library facilities, a minimal CLI, and
  `unittest` for the no-starter fallback. Reuse an existing starter runtime,
  interfaces, dependencies, persistence, and tests if implementation files are
  supplied before coding.
- **Consequences:** The fallback has no third-party runtime dependencies;
  optional third-party development tools provide linting, typing, coverage, and
  security checks. Python is a project choice, not a requirement imposed by the
  assignment; it must yield to any suitable starter stack.
- **Alternatives:** Add a web framework, external database, or third-party test
  framework now; rejected because none is needed for the bounded slice.

## AD-3: Use existing persistence as system of record; otherwise in-memory

- **Status:** Accepted, conditional
- **Context:** Requirements prohibit adding a new database unless the starter
  requires it, while allowing an in-memory fallback.
- **Decision:** Existing starter persistence is authoritative if it exists. If it
  does not, store the single offering state in process-local memory.
- **Consequences:** The fallback loses state on restart and cannot coordinate
  multiple processes. A production integration must use the application's
  existing durable source if one is available.
- **Alternatives:** Add a new relational or document database; rejected for the
  current assignment scope.

## AD-4: Do not add a cache

- **Status:** Accepted
- **Context:** Capacity and waitlist ordering are correctness-critical; the
  feature has no independent read/reporting workload.
- **Decision:** Read enrollment and waitlist state from the authoritative
  repository for every state-changing decision. Do not cache counts, queue
  positions, or eligibility.
- **Consequences:** State transitions are simpler and avoid cache invalidation.
  If a future workload needs read caching, it requires a separate consistency
  design and is outside this scope.
- **Alternatives:** Add local or distributed cache; rejected due to stale-state
  risk and lack of demonstrated need.

## AD-5: Serialize capacity-changing state transitions

- **Status:** Accepted
- **Context:** Concurrent enrollments or drops can violate capacity and
  uniqueness if they interleave unsafely.
- **Decision:** Preserve the starter's transaction/locking pattern and place
  duplicate checks, capacity checks, and resulting mutations in that
  serialization boundary. The in-memory fallback uses one process-local critical
  section for a transition.
- **Consequences:** Concurrent requests observe a consistent offering state
  within the guarantees of the backing store. In-memory locking does not provide
  cross-process safety.
- **Alternatives:** Perform uncoordinated check-then-write operations; rejected
  because of race conditions. Add distributed locks; rejected as unnecessary for
  this bounded feature.

## AD-6: Treat enrollment requests as semantically idempotent

- **Status:** Accepted
- **Context:** A learner may retry or repeat an enrollment request, and the
  requirements prohibit duplicate active records or waitlist position changes.
- **Decision:** Under the serialized transition, check the learner's active state
  before mutation. Return their existing enrolled/waitlisted state without
  creating a duplicate or changing queue order. Do not require a separate
  idempotency-key service.
- **Consequences:** Retries are safe for the same learner and offering while
  their active state exists. This does not create a durable request ledger or
  distinguish separate historical requests.
- **Alternatives:** Add an idempotency-key database and expiry policy; rejected
  because learner state already provides the required bounded deduplication.

## AD-7: Make drop and promotion one logical transition

- **Status:** Accepted
- **Context:** A successful drop opens one seat and must promote the earliest
  eligible learner without exposing an inconsistent intermediate result.
- **Decision:** Remove enrollment, scan the queue, and apply promotion within the
  same transaction/lock boundary. Commit the drop and promotion decision
  together. If no eligible learner exists, commit the drop and leave the seat
  available.
- **Consequences:** A caller receives a definitive promotion outcome. If an
  existing persistence system cannot support this transition atomically, the
  implementation must use its established mechanism and disclose the resulting
  semantics.
- **Alternatives:** Promote asynchronously after returning from drop; rejected
  because it can expose a temporarily unfilled seat and complicates correctness.

## AD-8: Skip, but retain, ineligible waitlist entries

- **Status:** Accepted
- **Context:** The requirement asks to promote the earliest eligible learner and
  explicitly requests a consistent policy for an ineligible learner at the
  queue front.
- **Decision:** Examine entries in FIFO order; skip an ineligible entry for that
  promotion attempt without removing or reordering it. Continue until the first
  eligible entry is found. Re-evaluate eligibility on a later promotion attempt.
- **Consequences:** Eligible learners behind an ineligible entry are not blocked.
  Retained learners can later become eligible; repeated queue scans may be needed.
- **Alternatives:** Stop promotion at the first ineligible entry; rejected because
  it blocks eligible learners. Remove ineligible learners permanently; rejected
  because eligibility may change and requirements do not mandate deletion.

## AD-9: Use explicit operation outcomes, not success-shaped fallbacks

- **Status:** Accepted
- **Context:** Callers need to distinguish enrolled, waitlisted, duplicate,
  prerequisite failure, invalid request, and not-enrolled outcomes.
- **Decision:** Return a typed/stable result for expected business outcomes.
  Transport adapters may map these to existing response conventions. Unexpected
  failures remain errors and must not be reported as successful enrollment/drop.
- **Consequences:** Callers can respond deterministically and tests can assert
  behavior without coupling to a specific HTTP framework. Exact wire format
  follows the starter if one exists.
- **Alternatives:** Return only a boolean; rejected because it loses necessary
  outcome detail. Invent a new HTTP error schema without an API; rejected.

## AD-10: Keep resilience and observability proportional

- **Status:** Accepted
- **Context:** The slice has no external service dependency or required
  asynchronous workflow.
- **Decision:** Use existing logging/error-handling conventions, make failures
  visible, and do not add retries, circuit breakers, background workers, a
  telemetry platform, or a distributed deployment layer. No broad catch should
  convert an error into a successful-looking result.
- **Consequences:** Operational behavior stays simple; the in-memory fallback
  remains process-local and has no recovery after restart.
- **Alternatives:** Introduce queueing, retry infrastructure, or high-availability
  components; rejected because no such dependency or availability target exists
  in the requirements.

## AD-11: Add a provider-neutral production service baseline

- **Status:** Accepted by the user on 2026-12-02
- **Context:** The user explicitly expanded the request from the bounded
  assessment CLI to a production-oriented service and asked for recommended
  defaults. The original assessment requirements remain preserved as the
  assessment contract.
- **Decision:** Add a FastAPI service, PostgreSQL persistence with SQLAlchemy and
  Alembic, generic OIDC JWT validation, and an injected prerequisite-provider
  interface loaded from the `course_registration.prerequisite_providers`
  `production` entry point. Production mode fails closed when required
  configuration or providers are missing. Keep the CLI available as an
  assessment/demo path.
- **Consequences:** This is a scope expansion and adds runtime dependencies and
  operational responsibilities. External identity, prerequisite data, hosting,
  and recovery configuration remain deployment-specific and are not fabricated.
  No production-readiness claim is made until those integrations and gates are
  verified.
- **Alternatives:** Keep only the CLI; rejected for the new production-service
  request. Accept caller-supplied eligibility or disable auth by default;
  rejected as unsafe for a production API.
