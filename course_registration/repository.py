from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime
from threading import RLock

from course_registration.clock import Clock
from course_registration.errors import (
    AlreadyEnrolledError,
    AlreadyWaitlistedError,
    ConflictError,
    NotEnrolledError,
    PrerequisiteNotMetError,
    ValidationError,
)
from course_registration.models import (
    DroppedRegistration,
    RegistrationPage,
    RegistrationRecord,
    RegistrationState,
    validate_learner_id,
)

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100


class InMemoryOfferingRepository:
    def __init__(self, capacity: int, clock: Clock) -> None:
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
            raise ValidationError("capacity must be a positive integer.")
        self._capacity = capacity
        self._clock = clock
        self._lock = RLock()
        self._registrations: dict[str, RegistrationRecord] = {}
        self._next_waitlist_sequence = 1

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def enrolled_count(self) -> int:
        with self._lock:
            return sum(
                registration.state is RegistrationState.ENROLLED
                for registration in self._registrations.values()
            )

    @property
    def waitlist_count(self) -> int:
        with self._lock:
            return sum(
                registration.state is RegistrationState.WAITLISTED
                for registration in self._registrations.values()
            )

    @contextmanager
    def transaction(self) -> Generator[InMemoryOfferingRepository, None, None]:
        with self._lock:
            registrations_before = self._registrations.copy()
            sequence_before = self._next_waitlist_sequence
            try:
                yield self
            except BaseException:
                self._registrations = registrations_before
                self._next_waitlist_sequence = sequence_before
                raise

    def find_by_learner_id(self, learner_id: str) -> RegistrationRecord | None:
        validate_learner_id(learner_id)
        with self._lock:
            return self._registrations.get(learner_id)

    def list_registrations(
        self,
        state: RegistrationState | None = None,
        offset: int = 0,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> RegistrationPage:
        _validate_page(offset, limit)
        if state is not None and not isinstance(state, RegistrationState):
            raise ValidationError("state must be an active registration state.")
        with self._lock:
            records = [
                registration
                for registration in self._registrations.values()
                if state is None or registration.state is state
            ]
            records.sort(key=_registration_sort_key)
            return RegistrationPage(
                records=tuple(records[offset : offset + limit]),
                offset=offset,
                limit=limit,
                total=len(records),
            )

    def enroll(self, learner_id: str) -> RegistrationRecord:
        validate_learner_id(learner_id)
        with self._lock:
            self._ensure_unregistered(learner_id)
            if self.enrolled_count >= self._capacity:
                raise ConflictError("The offering has no available seats.")
            now = self._now()
            registration = RegistrationRecord(
                learner_id=learner_id,
                state=RegistrationState.ENROLLED,
                created_at=now,
                updated_at=now,
                eligible=True,
            )
            self._registrations[learner_id] = registration
            return registration

    def add_to_waitlist(
        self,
        learner_id: str,
        eligible: bool = True,
    ) -> RegistrationRecord:
        validate_learner_id(learner_id)
        if not isinstance(eligible, bool):
            raise ValidationError("eligible must be a boolean.")
        if not eligible:
            raise PrerequisiteNotMetError()
        with self._lock:
            self._ensure_unregistered(learner_id)
            now = self._now()
            registration = RegistrationRecord(
                learner_id=learner_id,
                state=RegistrationState.WAITLISTED,
                created_at=now,
                updated_at=now,
                eligible=eligible,
                waitlist_sequence=self._next_waitlist_sequence,
            )
            self._registrations[learner_id] = registration
            self._next_waitlist_sequence += 1
            return registration

    def drop_enrollment(self, learner_id: str) -> DroppedRegistration:
        validate_learner_id(learner_id)
        with self._lock:
            registration = self._registrations.get(learner_id)
            if (
                registration is None
                or registration.state is not RegistrationState.ENROLLED
            ):
                raise NotEnrolledError()
            dropped = DroppedRegistration(
                learner_id=registration.learner_id,
                created_at=registration.created_at,
                dropped_at=self._now(),
            )
            del self._registrations[learner_id]
            return dropped

    def promote(self, learner_id: str) -> RegistrationRecord:
        validate_learner_id(learner_id)
        with self._lock:
            registration = self._registrations.get(learner_id)
            if (
                registration is None
                or registration.state is not RegistrationState.WAITLISTED
            ):
                raise ConflictError("Only a waitlisted learner can be promoted.")
            if not registration.eligible:
                raise PrerequisiteNotMetError()
            if self.enrolled_count >= self._capacity:
                raise ConflictError("The offering has no available seats.")
            promoted = registration.transition(
                state=RegistrationState.ENROLLED,
                updated_at=self._now(),
            )
            self._registrations[learner_id] = promoted
            return promoted

    def refresh_waitlist_eligibility(
        self,
        learner_id: str,
        eligible: bool,
    ) -> RegistrationRecord:
        validate_learner_id(learner_id)
        if not isinstance(eligible, bool):
            raise ValidationError("eligible must be a boolean.")
        with self._lock:
            registration = self._registrations.get(learner_id)
            if (
                registration is None
                or registration.state is not RegistrationState.WAITLISTED
            ):
                raise ConflictError("Only a waitlisted learner can be re-evaluated.")
            refreshed = registration.transition(
                state=RegistrationState.WAITLISTED,
                updated_at=self._now(),
                waitlist_sequence=registration.waitlist_sequence,
                eligible=eligible,
            )
            self._registrations[learner_id] = refreshed
            return refreshed

    def _ensure_unregistered(self, learner_id: str) -> None:
        registration = self._registrations.get(learner_id)
        if registration is None:
            return
        if registration.state is RegistrationState.ENROLLED:
            raise AlreadyEnrolledError()
        raise AlreadyWaitlistedError()

    def _now(self) -> datetime:
        return self._clock.now()


def _validate_page(offset: int, limit: int) -> None:
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ValidationError("offset must be a non-negative integer.")
    if (
        not isinstance(limit, int)
        or isinstance(limit, bool)
        or limit < 1
        or limit > MAX_PAGE_SIZE
    ):
        raise ValidationError(f"limit must be between 1 and {MAX_PAGE_SIZE}.")


def _registration_sort_key(
    registration: RegistrationRecord,
) -> tuple[int, int, str]:
    if registration.state is RegistrationState.WAITLISTED:
        return (0, registration.waitlist_sequence or 0, registration.learner_id)
    return (1, 0, registration.learner_id)
