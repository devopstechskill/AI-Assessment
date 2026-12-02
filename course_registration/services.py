from course_registration.errors import PrerequisiteNotMetError, ValidationError
from course_registration.models import (
    RegistrationRecord,
    RegistrationState,
    validate_learner_id,
)
from course_registration.repository import (
    MAX_PAGE_SIZE,
    InMemoryOfferingRepository,
)
from course_registration.results import (
    DropResult,
    EnrollmentOutcome,
    EnrollmentResult,
    PromotionOutcome,
    RegistrationView,
)


class EnrollmentService:
    def __init__(self, repository: InMemoryOfferingRepository) -> None:
        self._repository = repository

    def enroll(self, learner_id: str, eligible: bool) -> EnrollmentResult:
        validate_learner_id(learner_id)
        if not isinstance(eligible, bool):
            raise ValidationError("eligible must be a boolean.")
        with self._repository.transaction():
            existing = self._repository.find_by_learner_id(learner_id)
            if existing is not None:
                outcome = (
                    EnrollmentOutcome.ALREADY_ENROLLED
                    if existing.state is RegistrationState.ENROLLED
                    else EnrollmentOutcome.ALREADY_WAITLISTED
                )
                return EnrollmentResult(learner_id, outcome)
            if not eligible:
                raise PrerequisiteNotMetError()
            if self._repository.enrolled_count < self._repository.capacity:
                self._repository.enroll(learner_id)
                return EnrollmentResult(learner_id, EnrollmentOutcome.ENROLLED)
            self._repository.add_to_waitlist(learner_id)
            return EnrollmentResult(learner_id, EnrollmentOutcome.WAITLISTED)


class DropPromotionService:
    def __init__(self, repository: InMemoryOfferingRepository) -> None:
        self._repository = repository

    def drop(self, learner_id: str) -> DropResult:
        validate_learner_id(learner_id)
        with self._repository.transaction():
            self._repository.drop_enrollment(learner_id)
            promoted = self._promote_first_eligible_waiter()
            return DropResult(
                learner_id=learner_id,
                dropped=True,
                promotion=(
                    PromotionOutcome.PROMOTED
                    if promoted is not None
                    else PromotionOutcome.NO_ELIGIBLE_WAITER
                ),
            )

    def _promote_first_eligible_waiter(self) -> RegistrationRecord | None:
        offset = 0
        while True:
            page = self._repository.list_registrations(
                state=RegistrationState.WAITLISTED,
                offset=offset,
                limit=MAX_PAGE_SIZE,
            )
            for registration in page.records:
                if registration.eligible:
                    return self._repository.promote(registration.learner_id)
            if not page.has_next:
                return None
            offset += len(page.records)


class RegistrationQueryService:
    def __init__(self, repository: InMemoryOfferingRepository) -> None:
        self._repository = repository

    def list_registrations(
        self,
        state: str | None = None,
    ) -> tuple[RegistrationView, ...]:
        registration_state = None
        if state is not None:
            try:
                registration_state = RegistrationState(state.upper())
            except ValueError as error:
                raise ValidationError() from error
        page = self._repository.list_registrations(state=registration_state)
        return tuple(
            RegistrationView(
                learner_id=registration.learner_id,
                state=registration.state.value,
                eligible=registration.eligible,
                created_at=registration.created_at,
                updated_at=registration.updated_at,
                waitlist_sequence=registration.waitlist_sequence,
            )
            for registration in page.records
        )
