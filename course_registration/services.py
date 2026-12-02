from course_registration.errors import PrerequisiteNotMetError, ValidationError
from course_registration.models import (
    RegistrationRecord,
    RegistrationState,
    validate_learner_id,
)
from course_registration.ports import OfferingRepository
from course_registration.prerequisites import (
    PrerequisiteProvider,
    PrerequisiteProviderUnavailable,
)
from course_registration.repository import MAX_PAGE_SIZE
from course_registration.results import (
    DropResult,
    EnrollmentOutcome,
    EnrollmentResult,
    PromotionOutcome,
    RegistrationView,
)


class EnrollmentService:
    def __init__(
        self,
        repository: OfferingRepository,
        prerequisite_provider: PrerequisiteProvider | None = None,
    ) -> None:
        self._repository = repository
        self._prerequisite_provider = prerequisite_provider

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
            if self._prerequisite_provider is not None:
                _promote_eligible_waiters(
                    self._repository,
                    self._prerequisite_provider,
                )
            if self._repository.enrolled_count < self._repository.capacity:
                self._repository.enroll(learner_id)
                return EnrollmentResult(learner_id, EnrollmentOutcome.ENROLLED)
            self._repository.add_to_waitlist(learner_id)
            return EnrollmentResult(learner_id, EnrollmentOutcome.WAITLISTED)


class DropPromotionService:
    def __init__(
        self,
        repository: OfferingRepository,
        prerequisite_provider: PrerequisiteProvider | None = None,
    ) -> None:
        self._repository = repository
        self._prerequisite_provider = prerequisite_provider

    def drop(self, learner_id: str) -> DropResult:
        validate_learner_id(learner_id)
        with self._repository.transaction():
            self._repository.drop_enrollment(learner_id)
            try:
                promoted = _promote_eligible_waiters(
                    self._repository,
                    self._prerequisite_provider,
                )
            except PrerequisiteProviderUnavailable:
                return DropResult(
                    learner_id=learner_id,
                    dropped=True,
                    promotion=PromotionOutcome.ELIGIBILITY_CHECK_UNAVAILABLE,
                )
            return DropResult(
                learner_id=learner_id,
                dropped=True,
                promotion=(
                    PromotionOutcome.PROMOTED
                    if promoted
                    else PromotionOutcome.NO_ELIGIBLE_WAITER
                ),
            )

    def promote_available(self) -> tuple[str, ...]:
        with self._repository.transaction():
            return tuple(
                record.learner_id
                for record in _promote_eligible_waiters(
                    self._repository,
                    self._prerequisite_provider,
                )
            )


def _promote_eligible_waiters(
    repository: OfferingRepository,
    prerequisite_provider: PrerequisiteProvider | None,
) -> tuple[RegistrationRecord, ...]:
    promoted_records: list[RegistrationRecord] = []
    while repository.enrolled_count < repository.capacity:
        offset = 0
        promoted_one = False
        while True:
            page = repository.list_registrations(
                state=RegistrationState.WAITLISTED,
                offset=offset,
                limit=MAX_PAGE_SIZE,
            )
            for registration in page.records:
                eligible = registration.eligible
                if prerequisite_provider is not None:
                    eligible = prerequisite_provider.is_eligible(
                        registration.learner_id
                    )
                    repository.refresh_waitlist_eligibility(
                        registration.learner_id,
                        eligible,
                    )
                if eligible:
                    promoted_records.append(repository.promote(registration.learner_id))
                    promoted_one = True
                    break
            if promoted_one:
                break
            if not page.has_next:
                return tuple(promoted_records)
            offset += len(page.records)
    return tuple(promoted_records)


class RegistrationQueryService:
    def __init__(self, repository: OfferingRepository) -> None:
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
