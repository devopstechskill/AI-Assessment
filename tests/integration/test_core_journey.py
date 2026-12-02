from course_registration.models import (
    RegistrationState,
)
from course_registration.repository import InMemoryOfferingRepository
from course_registration.results import EnrollmentOutcome, PromotionOutcome
from course_registration.services import DropPromotionService, EnrollmentService
from tests.support.base import BaseTestCase


class TestCoreJourneyIntegration(BaseTestCase):
    def test_enroll_read_waitlist_drop_and_promotion_journey(self) -> None:
        repository = InMemoryOfferingRepository(capacity=1, clock=self.clock)
        enrollment = EnrollmentService(repository)
        drop = DropPromotionService(repository)

        first = enrollment.enroll("learner-1", eligible=True)
        second = enrollment.enroll("learner-2", eligible=True)
        before_drop = repository.list_registrations()
        result = drop.drop("learner-1")
        after_drop = repository.find_by_learner_id("learner-2")

        self.assertEqual(first.outcome, EnrollmentOutcome.ENROLLED)
        self.assertEqual(second.outcome, EnrollmentOutcome.WAITLISTED)
        self.assertEqual(before_drop.total, 2)
        self.assertEqual(result.promotion, PromotionOutcome.PROMOTED)
        self.assertEqual(after_drop.state, RegistrationState.ENROLLED)
