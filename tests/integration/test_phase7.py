from concurrent.futures import ThreadPoolExecutor

from course_registration.errors import ConflictError
from course_registration.models import RegistrationState
from course_registration.repository import InMemoryOfferingRepository
from course_registration.services import EnrollmentService
from tests.support.base import BaseTestCase


class ConcurrencyIT(BaseTestCase):
    def test_concurrent_duplicate_claims_have_one_success_and_conflicts(self) -> None:
        repository = InMemoryOfferingRepository(capacity=1, clock=self.clock)

        def claim(_: int) -> str:
            try:
                repository.enroll("shared-learner")
            except ConflictError:
                return "conflict"
            return "success"

        with ThreadPoolExecutor(max_workers=12) as executor:
            outcomes = list(executor.map(claim, range(24)))

        self.assertEqual(outcomes.count("success"), 1)
        self.assertEqual(outcomes.count("conflict"), 23)
        self.assertEqual(repository.enrolled_count, 1)
        self.assertEqual(repository.list_registrations().total, 1)

    def test_concurrent_enrollment_counts_have_no_lost_updates(self) -> None:
        repository = InMemoryOfferingRepository(capacity=8, clock=self.clock)
        service = EnrollmentService(repository)

        def enroll(index: int) -> None:
            service.enroll(f"learner-{index}", eligible=True)

        with ThreadPoolExecutor(max_workers=12) as executor:
            list(executor.map(enroll, range(64)))

        all_registrations = repository.list_registrations()
        enrolled = repository.list_registrations(state=RegistrationState.ENROLLED)
        waitlisted = repository.list_registrations(state=RegistrationState.WAITLISTED)
        self.assertEqual(repository.enrolled_count, 8)
        self.assertEqual(repository.waitlist_count, 56)
        self.assertEqual(all_registrations.total, 64)
        self.assertEqual(enrolled.total + waitlisted.total, all_registrations.total)


class BurstBehaviourIT(BaseTestCase):
    def test_burst_enrollments_preserve_capacity_and_all_records(self) -> None:
        capacity = 7
        request_count = 250
        repository = InMemoryOfferingRepository(capacity=capacity, clock=self.clock)
        service = EnrollmentService(repository)

        def enroll(index: int) -> None:
            service.enroll(f"learner-{index}", eligible=True)

        with ThreadPoolExecutor(max_workers=24) as executor:
            list(executor.map(enroll, range(request_count)))

        self.assertEqual(repository.enrolled_count, capacity)
        self.assertEqual(repository.waitlist_count, request_count - capacity)
        self.assertEqual(repository.list_registrations().total, request_count)
