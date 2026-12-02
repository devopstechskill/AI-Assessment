from concurrent.futures import ThreadPoolExecutor

from course_registration.errors import (
    NotEnrolledError,
    PrerequisiteNotMetError,
    ValidationError,
)
from course_registration.models import RegistrationState
from course_registration.repository import InMemoryOfferingRepository
from course_registration.results import EnrollmentOutcome, PromotionOutcome
from course_registration.services import DropPromotionService, EnrollmentService
from tests.support.base import BaseTestCase


class TestEnrollmentService(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.repository = InMemoryOfferingRepository(capacity=1, clock=self.clock)
        self.service = EnrollmentService(self.repository)

    def test_eligible_learner_enrolls_when_capacity_is_available(self) -> None:
        result = self.service.enroll("learner-1", eligible=True)

        self.assertEqual(result.outcome, EnrollmentOutcome.ENROLLED)
        self.assertEqual(self.repository.enrolled_count, 1)

    def test_eligible_learner_joins_waitlist_when_full(self) -> None:
        self.service.enroll("learner-1", eligible=True)

        result = self.service.enroll("learner-2", eligible=True)

        self.assertEqual(result.outcome, EnrollmentOutcome.WAITLISTED)
        self.assertEqual(self.repository.waitlist_count, 1)

    def test_duplicate_enrollment_returns_existing_state_without_mutation(self) -> None:
        self.service.enroll("learner-1", eligible=True)
        waitlisted = self.service.enroll("learner-2", eligible=True)
        queued_before = self.repository.find_by_learner_id("learner-2")

        duplicate_enrolled = self.service.enroll("learner-1", eligible=True)
        duplicate_waitlisted = self.service.enroll("learner-2", eligible=True)

        self.assertEqual(waitlisted.outcome, EnrollmentOutcome.WAITLISTED)
        self.assertEqual(duplicate_enrolled.outcome, EnrollmentOutcome.ALREADY_ENROLLED)
        self.assertEqual(
            duplicate_waitlisted.outcome,
            EnrollmentOutcome.ALREADY_WAITLISTED,
        )
        self.assertEqual(
            self.repository.find_by_learner_id("learner-2"),
            queued_before,
        )

    def test_prerequisite_failure_does_not_change_state(self) -> None:
        with self.assertRaises(PrerequisiteNotMetError):
            self.service.enroll("learner-1", eligible=False)

        self.assertEqual(self.repository.enrolled_count, 0)
        self.assertEqual(self.repository.waitlist_count, 0)

    def test_non_boolean_eligibility_is_rejected_without_state_change(self) -> None:
        with self.assertRaises(ValidationError):
            self.service.enroll("learner-1", eligible=1)  # type: ignore[arg-type]

        self.assertEqual(self.repository.enrolled_count, 0)
        self.assertEqual(self.repository.waitlist_count, 0)

    def test_concurrent_enrollment_requests_preserve_capacity(self) -> None:
        def enroll(index: int) -> EnrollmentOutcome:
            response = self.service.enroll(f"learner-{index}", eligible=True)
            return response.outcome

        with ThreadPoolExecutor(max_workers=12) as executor:
            outcomes = list(executor.map(enroll, range(24)))

        self.assertEqual(outcomes.count(EnrollmentOutcome.ENROLLED), 1)
        self.assertEqual(outcomes.count(EnrollmentOutcome.WAITLISTED), 23)
        self.assertEqual(self.repository.enrolled_count, 1)
        self.assertEqual(self.repository.waitlist_count, 23)


class TestDropPromotionService(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.repository = InMemoryOfferingRepository(capacity=1, clock=self.clock)
        self.enrollment = EnrollmentService(self.repository)
        self.service = DropPromotionService(self.repository)

    def test_drop_promotes_earliest_eligible_waiter(self) -> None:
        self.enrollment.enroll("occupant", eligible=True)
        self.enrollment.enroll("waiter-1", eligible=True)
        self.enrollment.enroll("waiter-2", eligible=True)

        result = self.service.drop("occupant")

        self.assertTrue(result.dropped)
        self.assertEqual(result.promotion, PromotionOutcome.PROMOTED)
        self.assertEqual(
            self.repository.find_by_learner_id("waiter-1").state,
            RegistrationState.ENROLLED,
        )
        self.assertEqual(
            self.repository.find_by_learner_id("waiter-2").waitlist_sequence,
            2,
        )

    def test_ineligible_waiter_is_skipped_and_retained(self) -> None:
        self.enrollment.enroll("occupant", eligible=True)
        self.enrollment.enroll("waiter-1", eligible=True)
        self.enrollment.enroll("waiter-2", eligible=True)
        self.repository.refresh_waitlist_eligibility("waiter-1", eligible=False)

        result = self.service.drop("occupant")

        waiter_one = self.repository.find_by_learner_id("waiter-1")
        waiter_two = self.repository.find_by_learner_id("waiter-2")
        self.assertEqual(result.promotion, PromotionOutcome.PROMOTED)
        self.assertEqual(waiter_one.state, RegistrationState.WAITLISTED)
        self.assertFalse(waiter_one.eligible)
        self.assertEqual(waiter_two.state, RegistrationState.ENROLLED)

    def test_retained_waiter_is_reconsidered_after_eligibility_changes(self) -> None:
        self.enrollment.enroll("occupant", eligible=True)
        self.enrollment.enroll("waiter-1", eligible=True)
        self.enrollment.enroll("waiter-2", eligible=True)
        self.repository.refresh_waitlist_eligibility("waiter-1", eligible=False)
        self.service.drop("occupant")
        self.repository.refresh_waitlist_eligibility("waiter-1", eligible=True)

        result = self.service.drop("waiter-2")

        self.assertEqual(result.promotion, PromotionOutcome.PROMOTED)
        self.assertEqual(
            self.repository.find_by_learner_id("waiter-1").state,
            RegistrationState.ENROLLED,
        )

    def test_no_eligible_waiter_leaves_seat_open(self) -> None:
        self.enrollment.enroll("occupant", eligible=True)
        self.enrollment.enroll("waiter", eligible=True)
        self.repository.refresh_waitlist_eligibility("waiter", eligible=False)

        result = self.service.drop("occupant")

        self.assertEqual(result.promotion, PromotionOutcome.NO_ELIGIBLE_WAITER)
        self.assertEqual(self.repository.enrolled_count, 0)
        self.assertEqual(self.repository.waitlist_count, 1)

    def test_invalid_or_repeated_drop_preserves_state(self) -> None:
        self.enrollment.enroll("occupant", eligible=True)

        with self.assertRaises(NotEnrolledError):
            self.service.drop("unknown")

        self.service.drop("occupant")
        with self.assertRaises(NotEnrolledError):
            self.service.drop("occupant")
        self.assertEqual(self.repository.enrolled_count, 0)

    def test_drop_and_promotion_roll_back_together_on_unexpected_failure(self) -> None:
        self.enrollment.enroll("occupant", eligible=True)
        self.enrollment.enroll("waiter", eligible=True)
        original_promote = self.repository.promote

        def fail_promotion(learner_id: str):
            raise RuntimeError(f"promotion failed for {learner_id}")

        self.repository.promote = fail_promotion  # type: ignore[method-assign]
        with self.assertRaisesRegex(RuntimeError, "promotion failed"):
            self.service.drop("occupant")
        self.repository.promote = original_promote  # type: ignore[method-assign]

        self.assertEqual(self.repository.enrolled_count, 1)
        self.assertEqual(self.repository.waitlist_count, 1)
        self.assertEqual(
            self.repository.find_by_learner_id("occupant").state,
            RegistrationState.ENROLLED,
        )
