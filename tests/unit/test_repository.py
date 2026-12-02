from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from course_registration.errors import (
    AlreadyEnrolledError,
    ConflictError,
    NotEnrolledError,
    ValidationError,
)
from course_registration.models import RegistrationState
from course_registration.repository import InMemoryOfferingRepository
from tests.support.base import BaseTestCase


class TestInMemoryOfferingRepository(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.repository = InMemoryOfferingRepository(capacity=2, clock=self.clock)

    def test_capacity_must_be_a_positive_integer(self) -> None:
        for capacity in (0, -1, True, 1.5):
            with self.subTest(capacity=capacity):
                with self.assertRaises(ValidationError):
                    InMemoryOfferingRepository(capacity, self.clock)  # type: ignore[arg-type]

    def test_enrollment_has_audit_timestamps_and_rejects_duplicate(self) -> None:
        registration = self.repository.enroll("learner-1")

        self.assertEqual(registration.state, RegistrationState.ENROLLED)
        self.assertEqual(registration.created_at, self.clock.now())
        self.assertEqual(registration.updated_at, self.clock.now())
        self.assertEqual(self.repository.find_by_learner_id("learner-1"), registration)
        with self.assertRaises(AlreadyEnrolledError):
            self.repository.enroll("learner-1")

    def test_enrollment_cannot_exceed_capacity(self) -> None:
        self.repository.enroll("learner-1")
        self.repository.enroll("learner-2")

        with self.assertRaises(ConflictError):
            self.repository.enroll("learner-3")

        self.assertEqual(self.repository.enrolled_count, 2)

    def test_waitlist_is_fifo_and_pagination_is_bounded(self) -> None:
        self.repository.enroll("occupant-1")
        self.repository.enroll("occupant-2")
        self.repository.add_to_waitlist("learner-1")
        self.repository.add_to_waitlist("learner-2")
        self.repository.add_to_waitlist("learner-3")

        first_page = self.repository.list_registrations(
            state=RegistrationState.WAITLISTED,
            offset=0,
            limit=2,
        )
        second_page = self.repository.list_registrations(
            state=RegistrationState.WAITLISTED,
            offset=2,
            limit=2,
        )

        self.assertEqual(
            [record.learner_id for record in first_page.records],
            ["learner-1", "learner-2"],
        )
        self.assertTrue(first_page.has_next)
        self.assertEqual(
            [record.learner_id for record in second_page.records],
            ["learner-3"],
        )
        self.assertFalse(second_page.has_next)
        self.assertEqual(
            [record.waitlist_sequence for record in first_page.records],
            [1, 2],
        )

    def test_invalid_page_bounds_are_rejected(self) -> None:
        for offset, limit in ((-1, 10), (0, 0), (0, 101), (True, 1), (0, True)):
            with self.subTest(offset=offset, limit=limit):
                with self.assertRaises(ValidationError):
                    self.repository.list_registrations(offset=offset, limit=limit)

    def test_drop_and_promotion_update_audit_timestamp(self) -> None:
        self.repository.enroll("occupant")
        self.repository.add_to_waitlist("waiter")
        created_at = self.repository.find_by_learner_id("waiter").created_at
        self.clock.advance(timedelta(minutes=1))

        dropped = self.repository.drop_enrollment("occupant")
        promoted = self.repository.promote("waiter")

        self.assertEqual(dropped.dropped_at, self.clock.now())
        self.assertEqual(promoted.state, RegistrationState.ENROLLED)
        self.assertEqual(promoted.created_at, created_at)
        self.assertEqual(promoted.updated_at, self.clock.now())
        self.assertIsNone(promoted.waitlist_sequence)
        self.assertEqual(self.repository.enrolled_count, 1)

    def test_failed_drop_does_not_change_state(self) -> None:
        self.repository.enroll("learner-1")

        with self.assertRaises(NotEnrolledError):
            self.repository.drop_enrollment("learner-2")

        self.assertEqual(self.repository.enrolled_count, 1)
        self.assertIsNotNone(self.repository.find_by_learner_id("learner-1"))

    def test_transaction_rolls_back_state_and_queue_sequence(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "abort"):
            with self.repository.transaction():
                self.repository.add_to_waitlist("learner-1")
                raise RuntimeError("abort")

        self.assertEqual(self.repository.waitlist_count, 0)
        registration = self.repository.add_to_waitlist("learner-2")
        self.assertEqual(registration.waitlist_sequence, 1)

    def test_invalid_identifiers_are_rejected_at_repository_boundary(self) -> None:
        with self.assertRaises(ValidationError):
            self.repository.find_by_learner_id("")
        with self.assertRaises(ValidationError):
            self.repository.enroll("invalid/id")

    def test_clock_must_supply_utc_aware_timestamps(self) -> None:
        class NaiveClock:
            def now(self) -> datetime:
                return datetime(2026, 1, 1)

        repository = InMemoryOfferingRepository(capacity=1, clock=NaiveClock())

        with self.assertRaises(ValidationError):
            repository.enroll("learner-1")

        self.assertEqual(repository.enrolled_count, 0)

    def test_concurrent_enrollments_do_not_exceed_capacity(self) -> None:
        repository = InMemoryOfferingRepository(capacity=1, clock=self.clock)

        def enroll_or_report_conflict(index: int) -> bool:
            try:
                repository.enroll(f"learner-{index}")
            except ConflictError:
                return False
            return True

        with ThreadPoolExecutor(max_workers=12) as executor:
            outcomes = list(executor.map(enroll_or_report_conflict, range(24)))

        self.assertEqual(sum(outcomes), 1)
        self.assertEqual(repository.enrolled_count, 1)
