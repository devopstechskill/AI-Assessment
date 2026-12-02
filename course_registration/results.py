from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class EnrollmentOutcome(StrEnum):
    ENROLLED = "ENROLLED"
    WAITLISTED = "WAITLISTED"
    ALREADY_ENROLLED = "ALREADY_ENROLLED"
    ALREADY_WAITLISTED = "ALREADY_WAITLISTED"


class PromotionOutcome(StrEnum):
    PROMOTED = "PROMOTED"
    NO_ELIGIBLE_WAITER = "NO_ELIGIBLE_WAITER"
    ELIGIBILITY_CHECK_UNAVAILABLE = "ELIGIBILITY_CHECK_UNAVAILABLE"


@dataclass(frozen=True)
class EnrollmentResult:
    learner_id: str
    outcome: EnrollmentOutcome


@dataclass(frozen=True)
class DropResult:
    learner_id: str
    dropped: bool
    promotion: PromotionOutcome


@dataclass(frozen=True)
class RegistrationView:
    learner_id: str
    state: str
    eligible: bool
    created_at: datetime
    updated_at: datetime
    waitlist_sequence: int | None
