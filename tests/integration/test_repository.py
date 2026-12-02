from datetime import timedelta

from course_registration.models import RegistrationState
from course_registration.repository import InMemoryOfferingRepository
from tests.support.base import BaseTestCase


class TestRepositoryServiceIntegration(BaseTestCase):
    def test_repository_reads_and_atomic_updates_share_state(self) -> None:
        repository = InMemoryOfferingRepository(capacity=1, clock=self.clock)

        with repository.transaction():
            repository.enroll("learner-1")
            repository.add_to_waitlist("learner-2")

        enrolled = repository.list_registrations(RegistrationState.ENROLLED)
        waitlisted = repository.list_registrations(RegistrationState.WAITLISTED)
        self.clock.advance(timedelta(minutes=1))
        repository.drop_enrollment("learner-1")
        promoted = repository.promote("learner-2")

        self.assertEqual(enrolled.total, 1)
        self.assertEqual(waitlisted.total, 1)
        self.assertEqual(promoted.state, RegistrationState.ENROLLED)
        self.assertEqual(repository.enrolled_count, 1)
