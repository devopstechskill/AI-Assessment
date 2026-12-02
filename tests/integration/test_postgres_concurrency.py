from __future__ import annotations

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import delete

from course_registration.clock import SystemClock
from course_registration.models import RegistrationState
from course_registration.results import EnrollmentOutcome
from course_registration.services import EnrollmentService
from course_registration.sql_repository import (
    OfferingRow,
    RegistrationRow,
    SqlAlchemyOfferingRepository,
)

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")


@unittest.skipUnless(
    TEST_DATABASE_URL,
    "Set TEST_DATABASE_URL to run PostgreSQL concurrency integration tests.",
)
class PostgresConcurrencyIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if TEST_DATABASE_URL is None:
            return
        with patch.dict(os.environ, {"DATABASE_URL": TEST_DATABASE_URL}):
            command.upgrade(Config("alembic.ini"), "head")

    def setUp(self) -> None:
        assert TEST_DATABASE_URL is not None
        self.offering_id = f"it-{uuid4().hex[:32]}"
        self.repository = SqlAlchemyOfferingRepository(
            TEST_DATABASE_URL,
            capacity=5,
            offering_id=self.offering_id,
            clock=SystemClock(),
        )
        self.repository.ensure_offering()
        self.service = EnrollmentService(self.repository)

    def tearDown(self) -> None:
        with self.repository.engine.begin() as connection:
            connection.execute(
                delete(RegistrationRow).where(
                    RegistrationRow.offering_id == self.offering_id
                )
            )
            connection.execute(
                delete(OfferingRow).where(OfferingRow.offering_id == self.offering_id)
            )
        self.repository.close()

    def test_concurrent_distinct_enrollments_never_exceed_capacity(self) -> None:
        learner_ids = [f"learner-{index}" for index in range(24)]
        with ThreadPoolExecutor(max_workers=12) as executor:
            outcomes = list(
                executor.map(
                    lambda learner_id: self.service.enroll(learner_id, eligible=True),
                    learner_ids,
                )
            )

        self.assertEqual(
            sum(result.outcome is EnrollmentOutcome.ENROLLED for result in outcomes),
            5,
        )
        self.assertEqual(
            sum(result.outcome is EnrollmentOutcome.WAITLISTED for result in outcomes),
            19,
        )
        self.assertEqual(self.repository.enrolled_count, 5)
        waitlist = self.repository.list_registrations(
            state=RegistrationState.WAITLISTED,
            limit=100,
        )
        self.assertEqual(waitlist.total, 19)
        self.assertEqual(
            len({record.waitlist_sequence for record in waitlist.records}),
            19,
        )

    def test_concurrent_duplicate_enrollments_create_one_active_record(self) -> None:
        with ThreadPoolExecutor(max_workers=12) as executor:
            outcomes = list(
                executor.map(
                    lambda _: self.service.enroll("same-learner", eligible=True),
                    range(24),
                )
            )

        self.assertEqual(
            sum(result.outcome is EnrollmentOutcome.ENROLLED for result in outcomes),
            1,
        )
        self.assertEqual(
            sum(
                result.outcome is EnrollmentOutcome.ALREADY_ENROLLED
                for result in outcomes
            ),
            23,
        )
        self.assertEqual(self.repository.enrolled_count, 1)
