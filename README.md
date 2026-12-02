# Course Registration Waitlist

Bounded Python CLI for enrollment, dropping, and FIFO waitlist promotion for
one course offering. State is in-memory and lost when the process exits.
This project is an evaluation prototype, not a durable or remotely accessible
production registration service.

## Quickstart

Requires Python 3.12 or newer:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
course-registration --capacity 2
```

Commands:

```text
enroll <learner-id> <eligible|ineligible>
drop <learner-id>
list [enrolled|waitlisted]
help
quit
```

There are no application-specific environment variables. There is no HTTP or
gRPC API, so there are no endpoints or curl examples. The contract is
CLI/service-level; see [API_CONTRACT.md](./docs/API_CONTRACT.md).

### Service operation summary

| Operation | Result |
|---|---|
| `enroll(learner_id, eligible)` | `ENROLLED`, `WAITLISTED`, or the learner's existing active state. |
| `drop(learner_id)` | Drop result plus `PROMOTED` or `NO_ELIGIBLE_WAITER`. |
| `list([state])` | First page of up to 50 registrations, optionally filtered by state. |

Expected failures use stable codes such as `VALIDATION_FAILED`,
`PREREQUISITE_NOT_MET`, and `NOT_ENROLLED`; unexpected failures return a
sanitized `INTERNAL_ERROR`.

## Scenario coverage

| Requirement | Covered scenario | Test classes |
|---|---|---|
| FR-1 | Eligible learner enrolls with an open seat. | [TestEnrollmentService](./tests/unit/test_services.py), [TestCoreJourneyIntegration](./tests/integration/test_core_journey.py) |
| FR-2 | Eligible learner joins a full offering's FIFO waitlist. | [TestEnrollmentService](./tests/unit/test_services.py), [TestInMemoryOfferingRepository](./tests/unit/test_repository.py) |
| FR-3 | Duplicate active requests do not create or reorder records. | [TestEnrollmentService](./tests/unit/test_services.py), [ConcurrencyIT](./tests/integration/test_phase7.py) |
| FR-4 | Prerequisite failure; skip and retain ineligible waiter. | [TestEnrollmentService](./tests/unit/test_services.py), [TestDropPromotionService](./tests/unit/test_services.py) |
| FR-5 | Drop a current enrollment and open a seat. | [TestDropPromotionService](./tests/unit/test_services.py), [TestCoreJourneyIntegration](./tests/integration/test_core_journey.py) |
| FR-6 | Promote the earliest eligible waiter in FIFO order. | [TestDropPromotionService](./tests/unit/test_services.py), [TestCoreJourneyIntegration](./tests/integration/test_core_journey.py) |
| FR-7 | Invalid identifiers and repeated/invalid drops preserve state. | [TestLearnerIdValidation](./tests/unit/test_models.py), [TestDropPromotionService](./tests/unit/test_services.py), [TestCliCommandDispatchIntegration](./tests/integration/test_cli.py) |
| FR-8 | Capacity, uniqueness, rollback, and concurrency invariants. | [TestInMemoryOfferingRepository](./tests/unit/test_repository.py), [ConcurrencyIT](./tests/integration/test_phase7.py), [BurstBehaviourIT](./tests/integration/test_phase7.py) |
| FR-9 | Stable outcomes and sanitized error codes. | [TestEnrollmentService](./tests/unit/test_services.py), [TestDomainErrorCatalogue](./tests/unit/test_errors.py), [TestCliErrorHandler](./tests/unit/test_errors.py) |

## Test and quality commands

```sh
python -m compileall -q course_registration tests scripts
python -m unittest discover -s tests/unit -t .
python -m unittest discover -s tests/integration -t .
ruff check .
ruff format --check .
mypy
```

The verified local baseline, known limitations, and scan evidence are summarized
in [TEST_STRATEGY.md](./docs/TEST_STRATEGY.md).

## Documentation index

This README and the 17 linked core documents form the 18-document handoff:

1. [Requirements](./requirements.md)
2. [Architecture](./architecture.md)
3. [API/CLI contract](./docs/API_CONTRACT.md)
4. [Local setup](./docs/SETUP.md)
5. [Test strategy](./docs/TEST_STRATEGY.md)
6. [Assumptions](./docs/ASSUMPTIONS.md)
7. [Architecture decisions](./docs/DECISIONS.md)
8. [Risks and tradeoffs](./docs/RISKS_AND_TRADEOFFS.md)
9. [Security review](./docs/SECURITY_REVIEW.md)
10. [Operational lifecycle](./docs/OPERATIONS.md)
11. [Runbook](./docs/RUNBOOK.md)
12. [Production readiness](./docs/PRODUCTION_READINESS.md)
13. [Engineering review](./docs/ENGINEERING_REVIEW.md)
14. [Executive engineering summary](./docs/engineering-summary.md)
15. [AI prompt traceability](./docs/AI_PROMPTS.md)
16. [AI use record](./docs/AI_USE_RECORD.md)
17. [Contributing guide](./CONTRIBUTING.md)

Supplementary repository files: [AGENTS.md](./AGENTS.md) and
[implementation-plan.md](./implementation-plan.md).

## Review status

The implementation passed its automated checks. **M-12 is not defined in the
current plan, and Gate G-9 has not been signed off.** See
[PRODUCTION_READINESS.md](./docs/PRODUCTION_READINESS.md); no production
readiness claim is made.
