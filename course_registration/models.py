from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from course_registration.errors import ValidationError

_LEARNER_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,63}\Z")


def validate_learner_id(learner_id: str) -> None:
    if not isinstance(learner_id, str) or not _LEARNER_ID_PATTERN.fullmatch(learner_id):
        raise ValidationError(
            "learner_id must be 1-64 characters, start with a letter or digit, "
            "and contain only letters, digits, '.', '_', ':' or '-'."
        )


class RegistrationState(StrEnum):
    ENROLLED = "ENROLLED"
    WAITLISTED = "WAITLISTED"


@dataclass(frozen=True)
class RegistrationRecord:
    learner_id: str
    state: RegistrationState
    created_at: datetime
    updated_at: datetime
    eligible: bool = True
    waitlist_sequence: int | None = None

    def __post_init__(self) -> None:
        validate_learner_id(self.learner_id)
        if not isinstance(self.state, RegistrationState):
            raise ValidationError("state must be an active registration state.")
        if not isinstance(self.eligible, bool):
            raise ValidationError("eligible must be a boolean.")
        _validate_utc_timestamp(self.created_at, "created_at")
        _validate_utc_timestamp(self.updated_at, "updated_at")
        if self.updated_at < self.created_at:
            raise ValidationError("updated_at cannot be earlier than created_at.")
        if self.state is RegistrationState.WAITLISTED:
            if (
                not isinstance(self.waitlist_sequence, int)
                or isinstance(self.waitlist_sequence, bool)
                or self.waitlist_sequence < 1
            ):
                raise ValidationError(
                    "waitlisted registrations require a positive queue sequence."
                )
        elif self.waitlist_sequence is not None:
            raise ValidationError(
                "enrolled registrations cannot have a waitlist sequence."
            )

    def transition(
        self,
        state: RegistrationState,
        updated_at: datetime,
        waitlist_sequence: int | None = None,
        eligible: bool | None = None,
    ) -> RegistrationRecord:
        return RegistrationRecord(
            learner_id=self.learner_id,
            state=state,
            created_at=self.created_at,
            updated_at=updated_at,
            eligible=self.eligible if eligible is None else eligible,
            waitlist_sequence=waitlist_sequence,
        )


@dataclass(frozen=True)
class RegistrationPage:
    records: tuple[RegistrationRecord, ...]
    offset: int
    limit: int
    total: int

    @property
    def has_next(self) -> bool:
        return self.offset + len(self.records) < self.total


@dataclass(frozen=True)
class DroppedRegistration:
    learner_id: str
    created_at: datetime
    dropped_at: datetime

    def __post_init__(self) -> None:
        validate_learner_id(self.learner_id)
        _validate_utc_timestamp(self.created_at, "created_at")
        _validate_utc_timestamp(self.dropped_at, "dropped_at")
        if self.dropped_at < self.created_at:
            raise ValidationError("dropped_at cannot be earlier than created_at.")


def _validate_utc_timestamp(value: datetime, field_name: str) -> None:
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() != timedelta(0)
    ):
        raise ValidationError(f"{field_name} must be a timezone-aware UTC timestamp.")
