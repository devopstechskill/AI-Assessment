# Course Registration: Single-Offering Waitlist Requirements

> **Scope note:** This document preserves the original assessment contract. A
> user-approved production-service extension was added later; its additional
> API, PostgreSQL, OIDC, prerequisite-adapter, and operational requirements are
> documented in [docs/PRODUCTION_EXTENSION.md](docs/PRODUCTION_EXTENSION.md).
> The extension does not replace or rewrite the original assessment criteria.

## 1. Executive Summary & Problem Scope

This document defines a bounded service slice for enrolling learners in, dropping
learners from, and promoting waitlisted learners for **one course offering**.
The implementation must use the starter project’s existing data model,
interfaces, persistence, and test conventions where available. If the starter
provides no suitable service or persistence layer, a small service or command-line
prototype with an in-memory store is sufficient.

The service preserves enrollment capacity, prevents duplicate learner records,
checks the stated prerequisite rule, and promotes the earliest eligible learner
when a seat opens. It is not a complete registration platform.

### Operating assumptions

- The offering has a fixed, positive capacity for the lifetime of the service
  instance. Capacity is configured or supplied by the existing starter; changing
  it is not part of this feature.
- A learner is eligible if they satisfy the offering's prerequisite rule.
  Prerequisite data and its source follow the starter's existing model. If the
  starter has no such model, the minimal implementation may accept an explicit
  eligibility value at the service boundary; it must not invent an external
  identity or prerequisite integration.
- A learner can have at most one active registration state for this offering:
  enrolled or waitlisted. A learner with neither state may make a new request.
- The waitlist is ordered by successful initial waitlist-entry time (FIFO).
  Duplicate requests do not change a learner's place.
- When a seat opens, ineligible learners at the front of the waitlist are skipped
  for that promotion attempt and remain waitlisted. The service continues in
  queue order and promotes the first eligible learner it finds. A skipped learner
  may be reconsidered on a later promotion attempt if their eligibility changes.
- The offering is modeled as a single bounded service slice. Persistence and
  concurrency controls must match the starter's architecture; the minimal
  in-memory fallback is process-local and does not promise cross-process
  durability.

## 2. Functional Requirements

| Ref ID | Capability | Acceptance Criteria |
|---|---|---|
| FR-1 | Enroll when capacity is available | Given a valid learner who satisfies the prerequisite rule and an available seat, the service records the learner as enrolled and reports success. The enrolled count does not exceed capacity. |
| FR-2 | Add to a full offering's waitlist | Given a valid, eligible learner and no available seat, the service adds the learner to the end of the FIFO waitlist and reports waitlisted status. |
| FR-3 | Prevent duplicate active records | Repeated enrollment requests for a learner already enrolled or waitlisted do not create another record or change their waitlist position. The result clearly identifies the learner's existing state. |
| FR-4 | Enforce prerequisites | An ineligible learner is neither enrolled nor added to the waitlist. An ineligible waitlisted learner is not promoted. The service reports the eligibility failure clearly. |
| FR-5 | Drop an enrolled learner | A valid drop for a currently enrolled learner removes that enrollment, opens one seat, and triggers promotion processing for the offering. |
| FR-6 | Promote from the waitlist | After a seat opens, the service examines waitlisted learners in FIFO order and promotes the first eligible learner. It continues past ineligible learners, who remain queued, and stops when the seat is filled or no eligible learner remains. |
| FR-7 | Reject invalid or repeated drops safely | A malformed or unknown learner request, or a drop for a learner not enrolled, returns a clear failure result. It does not alter enrollment, capacity, or waitlist state. A repeated drop is reported as not enrolled and does not open another seat. |
| FR-8 | Maintain offering invariants | After every successful operation, enrolled count is at most capacity; no learner appears more than once in either active state; and a learner is not simultaneously enrolled and waitlisted. A seat opened by a drop is either occupied through promotion or remains available. |
| FR-9 | Return actionable operation results | Enrollment and drop operations return a result that distinguishes enrolled, waitlisted, already enrolled, already waitlisted, prerequisite failure, invalid request, and not-enrolled outcomes as applicable. Promotion results identify whether a learner was promoted or no eligible learner was available. |

### Required behavioral cases

- Available-capacity enrollment.
- Full-capacity waitlist insertion and FIFO ordering.
- Duplicate enrollment while enrolled and while waitlisted.
- Drop and FIFO promotion, including skipping an ineligible learner.
- Prerequisite failure on initial enrollment.
- Invalid learner requests and invalid/repeated drops, with state unchanged.
- Any starter-provided transactional or locking approach is preserved. If operations
  can run concurrently, the implementation must prevent over-capacity enrollment
  and duplicate active records under concurrent requests.

## 3. Non-Functional Requirements

These targets apply to the bounded service and should be validated in the context
of the starter's runtime and persistence. They do not imply a new deployment or
infrastructure requirement.

| Attribute | Requirement |
|---|---|
| Latency | For the minimal in-memory implementation with up to 1,000 waitlisted learners, a single enrollment or drop operation should complete in under 200 ms at the 95th percentile in the local test environment. Persistence-backed starter implementations should document the measured environment and avoid unbounded queue scans or unnecessary network calls. |
| Throughput | The service should support at least 50 enrollment/drop operations per second for one offering in the local reference environment without violating invariants. This is a verification target, not a requirement to add load-testing infrastructure. |
| Reliability | Invalid operations must fail explicitly and leave state unchanged. A successful drop and its promotion decision must be treated as one consistent state transition according to the starter's persistence/transaction pattern. |
| Availability | No new availability or deployment target is introduced. The feature must be available whenever the containing starter application or CLI is running; the in-memory fallback is not durable across process restarts. |
| Security | Do not add credentials, secrets, identity integrations, or unnecessary personal data. Validate learner identifiers and operation inputs at the service boundary. Follow existing project security and data-handling conventions; do not expose internal errors or sensitive data in results. Run applicable static security analysis, dependency vulnerability, and secret-scanning checks using existing project tooling or suitable development-only tools. Resolve or formally disposition high/critical findings before sign-off. Authentication and authorization are outside this slice unless already provided by the starter. |
| Testability | Business behavior must be testable without external services. Automated tests must cover every functional requirement and the required behavioral cases, including state preservation on failures. Achieve **more than 80% statement/line coverage and more than 80% branch coverage** for application code, excluding test code and generated files; do not exclude business logic to reach the threshold. Concurrency behavior must have a focused test when the starter supports concurrent requests or provides locking/transaction semantics. Test commands, coverage results, scan commands, and scan results must be documented. |

## 4. Explicitly Out of Scope (Non-Goals)

- More than one offering, course catalog, terms, sections, or scheduling.
- A frontend, user-facing web application, or UI redesign.
- Payments, billing, identity providers, authentication, or account management.
- External prerequisite verification, configurable prerequisite rules, or a policy
  engine. Use the starter's existing model or the minimal explicit eligibility
  input described in the assumptions.
- Administrative waitlist management, manual priority overrides, queue reordering,
  notifications, reminders, or waitlist expiration.
- Automatic seat creation, capacity changes, or registration windows.
- New database infrastructure, deployment configuration, or distributed services.
- Cross-offering enrollment limits, conflicts, analytics, reporting, or audit
  platform features.
- Production-scale multi-tenant throughput or cross-process guarantees when using
  the permitted process-local in-memory fallback.

## 5. User Personas / Actors

| Actor | Role in this feature | Relevant needs |
|---|---|---|
| Learner | Requests enrollment and may drop their own enrollment through the service boundary. | Clear enrolled, waitlisted, duplicate, and prerequisite-failure outcomes; no duplicate active registration. |
| Registration service caller | Invokes enrollment and drop operations. This may be an existing application layer or a CLI in the fallback implementation. | Deterministic results, validation, and no partial state changes on failure. |
| Course offering service | Maintains capacity, enrollment state, FIFO waitlist, and performs promotion. | Enforce invariants and consistently apply eligibility and queue rules. |
| Test/maintenance engineer | Runs focused tests and reviews design and AI-use evidence. | Reproducible setup, clear assumptions, independently verifiable behavior, and documented limitations. |

No separate administrator persona or administrative workflow is introduced by
this scope.

## 6. Final Project Sign-Off Checklist

- [ ] The feature uses the starter's existing model, interfaces, persistence, and
  test conventions where available; any in-memory fallback is limited to one
  offering.
- [ ] Prerequisite and waitlist assumptions are documented, including the
  treatment of an ineligible learner at the front of the queue.
- [ ] Eligible enrollment succeeds when capacity remains and never exceeds
  capacity.
- [ ] An eligible learner joins a full offering's waitlist once, at the end of
  the queue.
- [ ] Duplicate requests do not create duplicate records or change FIFO position.
- [ ] Dropping an enrolled learner opens a seat and promotes the earliest eligible
  waitlisted learner; ineligible learners are skipped and remain queued.
- [ ] Ineligible learners are neither enrolled nor promoted.
- [ ] Invalid requests and invalid/repeated drops return clear results and do not
  corrupt state.
- [ ] Focused automated tests cover available capacity, full capacity, duplicate
  requests, FIFO promotion, prerequisite failure, invalid/repeated drops, and
  concurrency where applicable.
- [ ] Automated tests map to every functional requirement; application code
  exceeds 80% statement/line coverage and 80% branch coverage, with the measured
  report retained.
- [ ] Applicable static security, dependency vulnerability, and secret scans
  have run; high/critical findings are resolved or formally dispositioned, and
  commands/results are documented.
- [ ] The design specification describes service boundary, data/API design,
  invariants, promotion rule, concurrency/persistence approach, assumptions, and
  tradeoffs.
- [ ] The AI prompt/use record includes prompts, relevant response summaries,
  accepted/edited/rejected suggestions, affected decisions/files, and verification
  evidence; no credentials or unnecessary sensitive data are included.
- [ ] Setup and test commands are documented, and the focused test suite runs
  successfully.
- [ ] In-scope limitations and follow-up risks are stated without expanding the
  implementation into a full registration product.
