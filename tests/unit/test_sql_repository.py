from __future__ import annotations

import unittest
from typing import cast

from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from course_registration.errors import (
    AlreadyEnrolledError,
    AlreadyWaitlistedError,
    ConflictError,
    NotEnrolledError,
    PrerequisiteNotMetError,
    ResourceNotFoundError,
    ValidationError,
)
from course_registration.models import RegistrationState
from course_registration.services import DropPromotionService, EnrollmentService
from course_registration.sql_repository import (
    SqlAlchemyOfferingRepository,
    SqlBase,
)
from tests.support.clock import FrozenClock, default_test_time


class SqlAlchemyOfferingRepositoryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite+pysqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.repository = SqlAlchemyOfferingRepository(
            "sqlite+pysqlite://",
            capacity=1,
            offering_id="test-offering",
            clock=FrozenClock(default_test_time()),
            engine=self.engine,
        )
        SqlBase.metadata.create_all(self.engine)
        self.repository.ensure_offering()

    def tearDown(self) -> None:
        self.repository.close()

    def test_persists_waitlist_order_and_promotes_after_drop(self) -> None:
        enrollment = EnrollmentService(self.repository)
        dropping = DropPromotionService(self.repository)

        self.assertEqual(
            enrollment.enroll("learner-1", eligible=True).outcome.value,
            "ENROLLED",
        )
        self.assertEqual(
            enrollment.enroll("learner-2", eligible=True).outcome.value,
            "WAITLISTED",
        )
        self.assertEqual(
            enrollment.enroll("learner-3", eligible=True).outcome.value,
            "WAITLISTED",
        )

        result = dropping.drop("learner-1")

        self.assertEqual(result.promotion.value, "PROMOTED")
        page = self.repository.list_registrations(
            state=RegistrationState.ENROLLED,
            limit=10,
        )
        self.assertEqual([record.learner_id for record in page.records], ["learner-2"])
        waitlist = self.repository.list_registrations(
            state=RegistrationState.WAITLISTED,
            limit=10,
        )
        self.assertEqual(
            [record.learner_id for record in waitlist.records], ["learner-3"]
        )
        self.assertEqual(waitlist.records[0].waitlist_sequence, 2)

    def test_transaction_rolls_back_partial_mutations(self) -> None:
        with self.assertRaises(RuntimeError):
            with self.repository.transaction():
                self.repository.enroll("learner-1")
                raise RuntimeError("force rollback")

        self.assertIsNone(self.repository.find_by_learner_id("learner-1"))
        self.assertEqual(self.repository.enrolled_count, 0)

    def test_repeated_drop_does_not_change_persisted_state(self) -> None:
        EnrollmentService(self.repository).enroll("learner-1", eligible=True)
        self.repository.drop_enrollment("learner-1")

        with self.assertRaises(NotEnrolledError):
            self.repository.drop_enrollment("learner-1")

        self.assertEqual(self.repository.enrolled_count, 0)

    def test_capacity_duplicates_and_invalid_waitlist_entries(self) -> None:
        self.repository.enroll("learner-1")
        with self.assertRaises(AlreadyEnrolledError):
            self.repository.enroll("learner-1")
        with self.assertRaises(ConflictError):
            self.repository.enroll("learner-2")

        with self.assertRaises(PrerequisiteNotMetError):
            self.repository.add_to_waitlist("learner-2", eligible=False)
        self.repository.add_to_waitlist("learner-2")
        with self.assertRaises(AlreadyWaitlistedError):
            self.repository.add_to_waitlist("learner-2")

    def test_promotion_rechecks_eligibility_and_capacity(self) -> None:
        self.repository.enroll("learner-1")
        self.repository.add_to_waitlist("learner-2")
        self.repository.refresh_waitlist_eligibility("learner-2", eligible=False)

        with self.assertRaises(PrerequisiteNotMetError):
            self.repository.promote("learner-2")
        self.repository.refresh_waitlist_eligibility("learner-2", eligible=True)
        with self.assertRaises(ConflictError):
            self.repository.promote("learner-1")

        self.repository.drop_enrollment("learner-1")
        self.repository.promote("learner-2")
        self.assertEqual(self.repository.enrolled_count, 1)

    def test_missing_offering_and_invalid_page_arguments_fail_explicitly(self) -> None:
        with self.assertRaises(ValidationError):
            self.repository.list_registrations(offset=-1)
        with self.assertRaises(ValidationError):
            self.repository.list_registrations(limit=101)
        with self.assertRaises(ValidationError):
            self.repository.list_registrations(state=cast(RegistrationState, "invalid"))

        empty_engine = create_engine("sqlite+pysqlite://")
        SqlBase.metadata.create_all(empty_engine)
        missing_repository = SqlAlchemyOfferingRepository(
            "sqlite+pysqlite://",
            capacity=1,
            offering_id="missing",
            clock=FrozenClock(default_test_time()),
            engine=empty_engine,
        )
        try:
            with self.assertRaises(ResourceNotFoundError):
                with missing_repository.transaction():
                    pass
        finally:
            missing_repository.close()
