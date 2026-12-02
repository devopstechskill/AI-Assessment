# Implementation Plan: Single-Offering Course Waitlist

This plan turns [architecture.md](./architecture.md) and
[docs/DECISIONS.md](./docs/DECISIONS.md) into an executable, dependency-ordered
roadmap. It assumes the repository remains without an implementation. Before
coding, Phase 0 must verify that assumption; if a suitable starter appears, its
interfaces, runtime, persistence, transaction, and test conventions take
precedence over the Python fallback.

The task identifiers are compact and sequential (T-001 onward); they are not a
request for 907 individual tasks. The final planned task is T-015.

## 1. Phased roadmap

Seven sequential milestones are used. "Production Packaging" means packaging
and verifying the bounded deliverable for integration; deployment and new
infrastructure remain out of scope.

| Phase | Milestone | Outcome | Tasks |
|---|---|---|---|
| Phase 0 | Substrate | Starter and worktree are inspected; toolchain and runnable entry point are confirmed. | T-001–T-002 |
| Phase 1 | Domain Contract and State | Registration states, results, eligibility boundary, repository, and invariants are defined and tested. | T-003–T-005 |
| Phase 2 | Enrollment | Enrollment, capacity, duplicate, and prerequisite behavior are implemented. | T-006 |
| Phase 3 | Drop and Promotion | Drop and synchronous FIFO promotion, including skip-but-retain eligibility behavior, are implemented. | T-007 |
| Phase 4 | CLI and Acceptance Integration | The selected service boundary is wired and end-to-end acceptance behavior is verified. | T-008–T-010 |
| Phase 5 | Concurrency and Reliability | Serialization, performance targets, explicit errors, and security/input handling are verified. | T-011–T-012 |
| Phase 6 | Production Packaging | Documentation, AI-use evidence, final checks, and integration-ready packaging are complete. No deployment is added. | T-013–T-015 |

## 2. Test class inventory

These are the exact class names planned for the Python fallback's `unittest`
suite. If a starter project supplies a different test framework, preserve its
conventions and map equivalent tests to these behavioral responsibilities.
Phase 0 has implemented `TestDeterministicClock`, `TestCliEntryPoint`,
`TestEnvironmentSmokeIntegration`, and `TestCliHelpIntegration`. Contract work
has implemented `TestDomainErrorCatalogue`, `TestCliErrorHandler`,
`TestRequestValidation`, `TestResponseDtos`, and
`TestInvalidArgumentsCliIntegration`. The in-memory persistence work has
implemented `TestRegistrationEntities`,
`TestInMemoryOfferingRepository`, and `TestRepositoryServiceIntegration`.
The core journey has implemented `TestEnrollmentService`,
`TestDropPromotionService`, `TestCoreJourneyIntegration`, and
`TestCliCommandDispatchIntegration`. Other listed classes remain planned for
later phases.

### Unit test classes

- `TestRegistrationModels`
- `TestRegistrationEntities`
- `TestInMemoryOfferingRepository`
- `TestRepositoryServiceIntegration`
- `TestDomainErrorCatalogue`
- `TestCliErrorHandler`
- `TestRequestValidation`
- `TestResponseDtos`
- `TestEnrollmentService`
- `TestDropPromotionService`
- `TestLearnerIdValidation`
- `TestPrerequisiteEligibility`
- `TestInMemoryOfferingRepository`
- `TestEnrollmentService`
- `TestDropPromotionService`
- `TestRegistrationInvariants`
- `TestCliResultMapping`
- `TestDeterministicClock`
- `TestCliEntryPoint`

### Integration test classes

- `TestEnvironmentSmokeIntegration`
- `TestCliHelpIntegration`
- `TestInvalidArgumentsCliIntegration`
- `TestRepositoryServiceIntegration`
- `TestCoreJourneyIntegration`
- `TestCliCommandDispatchIntegration`
- `TestEnrollmentCliIntegration`
- `TestDropPromotionCliIntegration`
- `TestInvalidRequestCliIntegration`
- `TestConcurrentEnrollmentIntegration`
- `TestConcurrentDropPromotionIntegration`
- `TestPerformanceTargetsIntegration`
- `TestFailurePropagationIntegration`
- `TestPackagingSmokeIntegration`

Test classes are referenced per task below. "N/A" means the task is inspection or
documentation only and has no test class of its own.

## 3. Dependency-ordered task breakdown

### Phase 0 — Substrate

#### T-001 — Inspect starter and confirm implementation substrate

- **Requirements/ADR references:** Requirements scope and candidate expectations;
  AD-1, AD-2, AD-3, AD-5.
- **Depends on:** None.
- **Definition of Done:**
  - Inspect the complete worktree, existing source, interfaces, persistence,
    transaction/locking patterns, test tooling, and current uncommitted changes.
  - Confirm whether implementation files or a runnable starter now exist; do not
    assume the earlier file listing remains current.
  - Record the selected transport and system of record. Use Python 3, a minimal
    CLI, standard library, in-memory store, and `unittest` only if no suitable
    starter exists.
  - Confirm no new database, frontend, or deployment infrastructure is needed.
- **Unit test classes:** N/A (inspection only).
- **Integration test classes:** `TestEnvironmentSmokeIntegration`.

#### T-002 — Establish minimal runnable project and test entry point

- **Requirements/ADR references:** Requirements runnable-code/test deliverables;
  AD-1, AD-2, AD-10.
- **Depends on:** T-001.
- **Definition of Done:**
  - Follow the starter structure if present; otherwise create a small Python
    package and CLI entry point with no third-party runtime dependencies.
  - Configure optional development-only lint, format, typing, security, and
    coverage tools in `pyproject.toml`.
  - Establish the standard test-discovery command and a basic CLI help/usage
    response.
  - Keep configuration limited to the single offering's positive capacity and
    the minimum required service inputs.
  - Verify the documented run and test commands from a clean process.
- **Unit test classes:** `TestDeterministicClock`, `TestCliEntryPoint`.
- **Integration test classes:** `TestCliHelpIntegration`.

### Phase 1 — Domain Contract and State

#### T-003 — Define registration state and operation result types

- **Requirements/ADR references:** FR-3, FR-8, FR-9; AD-1, AD-6, AD-9.
- **Depends on:** T-001.
- **Definition of Done:**
  - Define typed concepts for offering capacity, learner identifiers,
    enrollment, waitlist entries, and operation outcomes, mapped to starter
    models where available.
  - Represent waitlist order with a stable enqueue sequence or equivalent
    deterministic FIFO ordering.
  - Encode or clearly enforce that a learner cannot be both enrolled and
    waitlisted and cannot have duplicate active entries.
  - Keep types transport-neutral; do not introduce a database schema or
    framework-specific response type.
- **Unit test classes:** `TestRegistrationModels`, `TestRegistrationEntities`,
  `TestResponseDtos`.
- **Integration test classes:** N/A.

#### T-004 — Implement input validation and prerequisite evaluation boundary

- **Requirements/ADR references:** FR-1, FR-2, FR-4, FR-7; AD-8, AD-9.
- **Depends on:** T-003.
- **Definition of Done:**
  - Reuse the starter's canonical learner identifier and prerequisite rules if
    present.
  - For the fallback, reject empty/malformed identifiers before mutation and
    accept explicit eligibility without adding an external prerequisite lookup.
  - Define stable enrollment/drop request and response DTOs at the
    transport-neutral service boundary. Do not add HTTP/gRPC endpoints or an
    OpenAPI schema under the bounded requirements.
  - Provide one consistent eligibility decision path for initial enrollment and
    promotion-time re-evaluation.
  - Define stable `ErrorCode` values and a CLI exception boundary that emits a
    safe JSON error envelope; redact unexpected exception details from output.
  - Return explicit expected validation/prerequisite outcomes; do not swallow
    unexpected failures.
- **Unit test classes:** `TestRequestValidation`, `TestDomainErrorCatalogue`,
  `TestCliErrorHandler`.
- **Integration test classes:** `TestInvalidArgumentsCliIntegration`.

#### T-005 — Implement authoritative offering repository and serialization

- **Requirements/ADR references:** FR-8; AD-3, AD-4, AD-5, AD-7.
- **Depends on:** T-003.
- **Definition of Done:**
  - Reuse existing persistence and transaction/locking patterns if present;
    otherwise implement a process-local repository for the single offering.
  - Provide atomic operations needed for active-state lookup, capacity checks,
    enrollment changes, FIFO waitlist access, and promotion.
  - Serialize check-and-mutate operations using the starter's mechanism or a
    process-local lock where concurrent calls are supported.
  - For the no-starter fallback, provide a rollback-capable in-memory transaction,
    UTC audit timestamps, stable waitlist sequence ordering, and bounded
    pagination. Do not add SQL migrations or Testcontainers.
  - Preserve deterministic FIFO order and make the in-memory restart and
    multi-process limitations explicit.
  - No cache or second source of truth is introduced.
- **Unit test classes:** `TestInMemoryOfferingRepository`,
  `TestRegistrationEntities`.
- **Integration test classes:** `TestRepositoryServiceIntegration`.

### Phase 2 — Enrollment

#### T-006 — Implement enrollment and waitlist-entry workflow

- **Requirements/ADR references:** FR-1, FR-2, FR-3, FR-4, FR-8, FR-9; AD-5,
  AD-6, AD-8, AD-9.
- **Depends on:** T-004, T-005.
- **Definition of Done:**
  - Within the appropriate serialized transition, check for existing active
    learner state before making changes.
  - Reject an ineligible learner without enrollment or waitlist mutation.
  - Enroll an eligible learner when capacity is available; otherwise append one
    FIFO waitlist entry.
  - Return distinct outcomes for newly enrolled, newly waitlisted, already
    enrolled, already waitlisted, prerequisite failure, and invalid input.
  - Duplicate waitlist requests preserve the original queue position.
  - Verify capacity and single-active-state invariants after every outcome.
- **Unit test classes:** `TestEnrollmentService`.
- **Integration test classes:** `TestCoreJourneyIntegration`,
  `TestCliCommandDispatchIntegration`.

### Phase 3 — Drop and Promotion

#### T-007 — Implement safe drop and synchronous FIFO promotion

- **Requirements/ADR references:** FR-4, FR-5, FR-6, FR-7, FR-8, FR-9; AD-5,
  AD-7, AD-8, AD-9.
- **Depends on:** T-004, T-005, T-006.
- **Definition of Done:**
  - Reject malformed or non-enrolled learner drops without state mutation or
    opening a seat; repeated drops return the same clear not-enrolled outcome.
  - On a valid drop, remove the enrollment and scan waitlist entries in stable
    FIFO order within one logical serialized transition.
  - Skip ineligible entries without removing or reordering them; promote the
    first eligible learner, or leave the opened seat available if none qualify.
  - Commit/drop and any promotion consistently according to the backing store;
    do not return success if an unexpected state update fails.
  - Verify final capacity, uniqueness, and non-overlap invariants.
- **Unit test classes:** `TestDropPromotionService`.
- **Integration test classes:** `TestCoreJourneyIntegration`,
  `TestCliCommandDispatchIntegration`.

### Phase 4 — CLI and Acceptance Integration

#### T-008 — Wire the service boundary and map operation results

- **Requirements/ADR references:** FR-9 and runnable-code deliverable; AD-1,
  AD-2, AD-9.
- **Depends on:** T-002, T-006, T-007.
- **Definition of Done:**
  - Reuse an existing transport if present; otherwise expose the minimal
    process-local CLI session required for one offering; do not add HTTP/gRPC.
  - Validate/parse transport input before calling application services.
  - Map every expected outcome to a clear, stable CLI result without leaking
    internal exceptions or adding a new public network API.
  - Keep domain behavior out of argument parsing and output formatting.
- **Unit test classes:** `TestCliResultMapping`.
- **Integration test classes:** `TestCliCommandDispatchIntegration`.

#### T-009 — Add invariant and edge-case unit coverage

- **Requirements/ADR references:** FR-3, FR-4, FR-6, FR-7, FR-8; AD-5 through
  AD-9.
- **Depends on:** T-004, T-005, T-006, T-007.
- **Definition of Done:**
  - Add tests proving capacity never exceeds its limit, no learner has duplicate
    or conflicting active states, and a failed operation leaves state unchanged.
  - Cover a queue containing one or more ineligible entries ahead of an eligible
    learner; assert skip, retention, FIFO promotion, and stable ordering.
  - Cover no eligible waiter, duplicate requests in both active states,
    prerequisite failure, and repeated/invalid drop.
  - Ensure tests map to every FR-1 through FR-9 and achieve more than 80%
    statement/line coverage and more than 80% branch coverage for application
    code; exclude only test code and generated files, not business logic.
  - Save the coverage report and record the measurement command.
  - Ensure assertions check observable state and results, not just internal
    implementation details.
- **Unit test classes:** `TestRegistrationInvariants`, plus complete coverage in
  `TestEnrollmentService` and `TestDropPromotionService`.
- **Integration test classes:** N/A.

#### T-010 — Verify CLI acceptance journeys end to end

- **Requirements/ADR references:** FR-1 through FR-9; AD-1, AD-6 through AD-9.
- **Depends on:** T-008, T-009.
- **Definition of Done:**
  - Exercise supported commands through the actual CLI/service boundary with
    isolated offering state.
  - Verify available-seat enrollment, full-capacity queueing, duplicate
    idempotency, prerequisite rejection, drop and promotion, skipped-but-retained
    ineligible waiters, and invalid/repeated drop outcomes.
  - Confirm each response is clear and state changes match the documented
    contract; no test depends on execution order or leaked shared state.
- **Unit test classes:** N/A (unit behavior is covered in T-009).
- **Integration test classes:** `TestEnrollmentCliIntegration`,
  `TestDropPromotionCliIntegration`, `TestInvalidRequestCliIntegration`.

### Phase 5 — Concurrency and Reliability

#### T-011 — Verify serialization and local performance targets

- **Requirements/ADR references:** FR-8 and latency/throughput requirements;
  AD-5, AD-7.
- **Depends on:** T-005, T-006, T-007, T-010.
- **Definition of Done:**
  - If the starter accepts concurrent operations, preserve its transaction or
    locking mechanism and add focused concurrent enrollment/drop tests.
  - For the in-memory fallback, exercise simultaneous enrollment attempts at the
    last seat and concurrent duplicate requests; assert no over-capacity or
    duplicate active state.
  - Verify concurrent drop/promotion leaves one consistent result and state.
  - Measure local behavior at the required 1,000-waiter / p95 under 200 ms and
    50 operations/second targets; record environment and results. Treat the
    measurements as local evidence, not a production SLO or flaky hard-coded
    timing assertion.
- **Unit test classes:** N/A (serialization is verified through the operation
  boundary).
- **Integration test classes:** `TestConcurrentEnrollmentIntegration`,
  `TestConcurrentDropPromotionIntegration`, `TestPerformanceTargetsIntegration`.

#### T-012 — Complete error, input, and security review

- **Requirements/ADR references:** FR-4, FR-7, FR-9 and security NFR; AD-9,
  AD-10.
- **Depends on:** T-008, T-010.
- **Definition of Done:**
  - Verify invalid inputs are rejected before mutation and business failures are
    distinguishable from unexpected failures.
  - Verify unexpected repository/service failures are surfaced and never
    converted to success-shaped outcomes.
  - Preserve any starter authorization boundary; do not add identity features,
    secrets, unnecessary personal data, or sensitive identifiers to logs.
  - Review errors and CLI output for accidental internal details.
  - Run applicable static security analysis, dependency vulnerability scanning,
    and secret scanning. Reuse repository tooling where available; for the
    Python fallback, suitable development-only options include Bandit for SAST,
    pip-audit for dependency checks, and Gitleaks for secret scanning.
  - Resolve or formally disposition every high/critical finding; document
    commands, tool versions, results, and any accepted findings. Scanning tools
    must not become runtime dependencies.
- **Unit test classes:** `TestLearnerIdValidation`, `TestCliResultMapping`.
- **Integration test classes:** `TestFailurePropagationIntegration`,
  `TestInvalidRequestCliIntegration`.

### Phase 6 — Production Packaging

#### T-013 — Complete design, setup, assumptions, and AI-use evidence

- **Requirements/ADR references:** All design/documentation/AI-use deliverables;
  AD-1 through AD-10.
- **Depends on:** T-001, T-003, T-007, T-008, T-011.
- **Definition of Done:**
  - Keep `architecture.md`, `docs/DECISIONS.md`, `docs/ASSUMPTIONS.md`, and
    `docs/RISKS_AND_TRADEOFFS.md` aligned with actual code and observed starter
    behavior.
  - Document exact setup, run, and test commands and the chosen service
    boundary, state invariants, eligibility policy, and persistence/concurrency
    semantics.
  - Record prompts used, relevant AI response summaries, accepted/edited/rejected
    suggestions, affected files/decisions, and independent verification evidence.
  - Record limitations, including process-local non-durability if the fallback
    is used. Do not claim tests or measurements that were not run.
- **Unit test classes:** N/A (documentation-only).
- **Integration test classes:** N/A (documentation-only).

#### T-014 — Run final verification and obtain gate sign-offs

- **Requirements/ADR references:** All acceptance criteria, testability NFR, and
  final sign-off checklist; AD-5 through AD-10.
- **Depends on:** T-009, T-010, T-011, T-012, T-013.
- **Definition of Done:**
  - Run the documented focused unit and integration test commands from the
    project root and record results.
  - Confirm statement/line and branch coverage each exceed 80% for application
    code, with every functional requirement mapped to tests.
  - Run and record applicable static security, dependency, and secret scans;
    confirm no high/critical findings remain unresolved or undispositioned.
  - Run the project's lint/type-check commands when configured and resolve
    errors introduced by the feature.
  - Confirm all acceptance cases and final sign-off checklist items have
    evidence; resolve regressions rather than weakening assertions.
  - Verify documentation commands and reported outcomes match the actual
    project.
  - Obtain human review of G-1 through G-9 evidence; automated checks alone do
    not approve gates.
- **Unit test classes:** `TestRegistrationModels`, `TestLearnerIdValidation`,
  `TestPrerequisiteEligibility`, `TestInMemoryOfferingRepository`,
  `TestEnrollmentService`, `TestDropPromotionService`,
  `TestRegistrationInvariants`, `TestCliResultMapping`,
  `TestDomainErrorCatalogue`, `TestCliErrorHandler`, `TestRequestValidation`,
  `TestResponseDtos`,
  `TestDeterministicClock`, `TestCliEntryPoint`.
- **Integration test classes:** `TestEnvironmentSmokeIntegration`,
  `TestCliHelpIntegration`, `TestRepositoryServiceIntegration`,
  `TestInvalidArgumentsCliIntegration`, `TestCliCommandDispatchIntegration`,
  `TestEnrollmentCliIntegration`,
  `TestDropPromotionCliIntegration`, `TestInvalidRequestCliIntegration`,
  `TestConcurrentEnrollmentIntegration`,
  `TestConcurrentDropPromotionIntegration`,
  `TestPerformanceTargetsIntegration`, `TestFailurePropagationIntegration`.

#### T-015 — Package the bounded feature for handoff

- **Requirements/ADR references:** Runnable-code, setup/run, and limitation
  deliverables; AD-1, AD-2, AD-3, AD-10.
- **Depends on:** T-014.
- **Definition of Done:**
  - Ensure the project can be run and tested using only documented prerequisites
    and commands.
  - Confirm no new database, frontend, deployment configuration, or unrelated
    feature has been added.
  - Include a concise handoff summary of implementation scope, verification
    evidence, and accepted limitations.
  - Treat packaging as integration readiness only; do not deploy or claim
    production certification.
- **Unit test classes:** N/A (release/handoff task).
- **Integration test classes:** `TestPackagingSmokeIntegration`.

## 4. Dependency matrix

Dependencies indicate actual prerequisites, not merely the order in which tasks
are listed. Tasks with no dependency relationship may proceed in parallel within
their phase, subject to the phase gate.

| Task | Required predecessors |
|---|---|
| T-001 | — |
| T-002 | T-001 |
| T-003 | T-001 |
| T-004 | T-003 |
| T-005 | T-003 |
| T-006 | T-004, T-005 |
| T-007 | T-004, T-005, T-006 |
| T-008 | T-002, T-006, T-007 |
| T-009 | T-004, T-005, T-006, T-007 |
| T-010 | T-008, T-009 |
| T-011 | T-005, T-006, T-007, T-010 |
| T-012 | T-008, T-010 |
| T-013 | T-001, T-003, T-007, T-008, T-011 |
| T-014 | T-009, T-010, T-011, T-012, T-013 |
| T-015 | T-014 |

## 5. Critical path analysis

The structural critical path is:

**T-001 → T-003 → T-004/T-005 → T-006 → T-007 → (T-008 and T-009 in parallel)
→ T-010 → T-011 → T-013 → T-014 → T-015**

T-004 and T-005 are independent after the domain contract (T-003) and can be
worked in parallel, but both must finish before enrollment (T-006). After the
core behavior is complete, CLI wiring (T-008) and broader invariant tests
(T-009) can proceed independently; acceptance integration (T-010) waits for
both. Concurrency/performance verification, documentation evidence, final
sign-off, and packaging follow.

T-002 can run in parallel with T-003 after substrate inspection, but must be
complete before CLI wiring. T-012's error/security review can proceed alongside
T-011 once the CLI and acceptance integration tests exist. No duration estimates
are asserted; actual critical-path duration depends on starter inspection and
test feedback.

## 6. Quality gates by milestone

Gate names and global exit expectations are defined in
[architecture.md](./architecture.md). Each milestone must meet the applicable
gate criteria before work proceeds.

| Milestone | Required gates | Milestone exit criteria |
|---|---|---|
| Phase 0 — Substrate | **G-1 Contract Freeze**, **G-2 Architecture and Data Review** | Starter/runtime/persistence assumptions are verified; scope and skip-but-retain policy are frozen; runnable/test entry point is established without unrelated infrastructure. |
| Phase 1 — Domain Contract and State | **G-2 Architecture and Data Review**, **G-3 Security and Input Review** | Domain types, validated input boundary, authoritative repository, and serialized state model align with the ADRs; state invariants are explicit and tested. |
| Phase 2 — Enrollment | **G-4 Implementation Review**, **G-5 Unit and Invariant Tests** | Eligible enrollment, full-capacity queueing, duplicate idempotency, prerequisite rejection, and capacity limits pass focused tests; measured application statement/line and branch coverage exceed 80%. |
| Phase 3 — Drop and Promotion | **G-4 Implementation Review**, **G-5 Unit and Invariant Tests**, **G-6 Concurrency and Persistence Review** | Valid drops promote earliest eligible FIFO learner; ineligible entries are skipped but retained; invalid/repeated drops preserve state; transition matches backing-store guarantees; coverage thresholds remain met. |
| Phase 4 — CLI and Acceptance Integration | **G-3 Security and Input Review**, **G-7 Integration and Runtime Verification** | Supported commands produce clear expected outcomes; every functional requirement is mapped to a test; required journeys pass through the service boundary; errors expose no internal details. |
| Phase 5 — Concurrency and Reliability | **G-3 Security and Input Review**, **G-5 Unit and Invariant Tests**, **G-6 Concurrency and Persistence Review**, **G-7 Integration and Runtime Verification** | Concurrent operations preserve capacity and uniqueness where applicable; local performance evidence and error propagation are recorded; applicable security scans finish with high/critical findings resolved or formally dispositioned; no cache or unapproved infrastructure is added. |
| Phase 6 — Production Packaging | **G-8 Documentation and AI-Use Evidence**, **G-9 Production Readiness Review** | Setup/run/test instructions, coverage report, security scan evidence, AI-use record, risks, and verification evidence are accurate; human reviewers confirm integration readiness and accepted limitations. No deployment or uptime certification is implied. |
