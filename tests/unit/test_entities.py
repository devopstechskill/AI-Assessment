from datetime import datetime, timedelta, timezone

from course_registration.errors import ValidationError
from course_registration.models import RegistrationRecord, RegistrationState
from tests.support.base import BaseTestCase


class TestRegistrationEntities(BaseTestCase):
    def test_waitlisted_entity_requires_positive_queue_sequence(self) -> None:
        now = self.clock.now()

        record = RegistrationRecord(
            "learner-1",
            RegistrationState.WAITLISTED,
            now,
            now,
            waitlist_sequence=1,
        )

        self.assertEqual(record.waitlist_sequence, 1)
        with self.assertRaises(ValidationError):
            RegistrationRecord(
                "learner-2",
                RegistrationState.WAITLISTED,
                now,
                now,
            )

    def test_enrolled_entity_cannot_have_waitlist_sequence(self) -> None:
        now = self.clock.now()

        with self.assertRaises(ValidationError):
            RegistrationRecord(
                "learner-1",
                RegistrationState.ENROLLED,
                now,
                now,
                waitlist_sequence=1,
            )

    def test_entity_requires_utc_aware_and_monotonic_audit_timestamps(self) -> None:
        now = self.clock.now()

        with self.assertRaises(ValidationError):
            RegistrationRecord(
                "learner-1",
                RegistrationState.ENROLLED,
                datetime(2026, 1, 1),
                now,
            )
        with self.assertRaises(ValidationError):
            RegistrationRecord(
                "learner-1",
                RegistrationState.ENROLLED,
                now,
                now - timedelta(seconds=1),
            )
        with self.assertRaises(ValidationError):
            RegistrationRecord(
                "learner-1",
                RegistrationState.ENROLLED,
                datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=1))),
                datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=1))),
            )

    def test_transition_preserves_creation_time_and_updates_state(self) -> None:
        created_at = self.clock.now()
        record = RegistrationRecord(
            "learner-1",
            RegistrationState.WAITLISTED,
            created_at,
            created_at,
            waitlist_sequence=3,
        )
        updated_at = created_at + timedelta(minutes=5)

        promoted = record.transition(RegistrationState.ENROLLED, updated_at)

        self.assertEqual(promoted.created_at, created_at)
        self.assertEqual(promoted.updated_at, updated_at)
        self.assertEqual(promoted.state, RegistrationState.ENROLLED)
        self.assertIsNone(promoted.waitlist_sequence)
