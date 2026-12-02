from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Protocol

from course_registration.models import (
    DroppedRegistration,
    RegistrationPage,
    RegistrationRecord,
    RegistrationState,
)


class OfferingRepository(Protocol):
    @property
    def capacity(self) -> int: ...

    @property
    def enrolled_count(self) -> int: ...

    def transaction(self) -> AbstractContextManager[object]: ...

    def find_by_learner_id(self, learner_id: str) -> RegistrationRecord | None: ...

    def list_registrations(
        self,
        state: RegistrationState | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> RegistrationPage: ...

    def enroll(self, learner_id: str) -> RegistrationRecord: ...

    def add_to_waitlist(
        self,
        learner_id: str,
        eligible: bool = True,
    ) -> RegistrationRecord: ...

    def drop_enrollment(self, learner_id: str) -> DroppedRegistration: ...

    def promote(self, learner_id: str) -> RegistrationRecord: ...

    def refresh_waitlist_eligibility(
        self,
        learner_id: str,
        eligible: bool,
    ) -> RegistrationRecord: ...
