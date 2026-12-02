import json
from dataclasses import dataclass
from enum import StrEnum


class ErrorCode(StrEnum):
    VALIDATION_FAILED = "VALIDATION_FAILED"
    PREREQUISITE_NOT_MET = "PREREQUISITE_NOT_MET"
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    CONFLICT = "CONFLICT"
    ALREADY_ENROLLED = "ALREADY_ENROLLED"
    ALREADY_WAITLISTED = "ALREADY_WAITLISTED"
    NOT_ENROLLED = "NOT_ENROLLED"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


_SAFE_MESSAGES = {
    ErrorCode.VALIDATION_FAILED: "Request validation failed.",
    ErrorCode.PREREQUISITE_NOT_MET: (
        "The learner does not meet the course prerequisite."
    ),
    ErrorCode.RESOURCE_NOT_FOUND: "The requested resource was not found.",
    ErrorCode.CONFLICT: "The operation conflicts with current state.",
    ErrorCode.ALREADY_ENROLLED: "The learner is already enrolled.",
    ErrorCode.ALREADY_WAITLISTED: "The learner is already on the waitlist.",
    ErrorCode.NOT_ENROLLED: "The learner is not currently enrolled.",
    ErrorCode.RATE_LIMITED: "Too many requests. Try again later.",
    ErrorCode.INTERNAL_ERROR: "An unexpected error occurred.",
}


class DomainError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.public_message = message


class ValidationError(DomainError):
    def __init__(self, message: str = "Request validation failed.") -> None:
        super().__init__(ErrorCode.VALIDATION_FAILED, message)


class PrerequisiteNotMetError(DomainError):
    def __init__(self) -> None:
        super().__init__(
            ErrorCode.PREREQUISITE_NOT_MET,
            "The learner does not meet the course prerequisite.",
        )


class ResourceNotFoundError(DomainError):
    def __init__(self, message: str = "The requested resource was not found.") -> None:
        super().__init__(ErrorCode.RESOURCE_NOT_FOUND, message)


class ConflictError(DomainError):
    def __init__(
        self,
        message: str = "The operation conflicts with current state.",
    ) -> None:
        super().__init__(ErrorCode.CONFLICT, message)


class AlreadyEnrolledError(ConflictError):
    def __init__(self) -> None:
        DomainError.__init__(
            self,
            ErrorCode.ALREADY_ENROLLED,
            "The learner is already enrolled.",
        )


class AlreadyWaitlistedError(ConflictError):
    def __init__(self) -> None:
        DomainError.__init__(
            self,
            ErrorCode.ALREADY_WAITLISTED,
            "The learner is already on the waitlist.",
        )


class NotEnrolledError(DomainError):
    def __init__(self) -> None:
        super().__init__(
            ErrorCode.NOT_ENROLLED,
            "The learner is not currently enrolled.",
        )


class RateLimitedError(DomainError):
    def __init__(self) -> None:
        super().__init__(
            ErrorCode.RATE_LIMITED,
            "Too many requests. Try again later.",
        )


@dataclass(frozen=True)
class ErrorResponse:
    code: ErrorCode
    message: str

    def to_json(self) -> str:
        return json.dumps(
            {"error": {"code": self.code.value, "message": self.message}},
            separators=(",", ":"),
        )


def error_response_for(exception: Exception) -> ErrorResponse:
    if isinstance(exception, DomainError):
        return ErrorResponse(exception.code, _SAFE_MESSAGES[exception.code])
    return ErrorResponse(
        ErrorCode.INTERNAL_ERROR,
        _SAFE_MESSAGES[ErrorCode.INTERNAL_ERROR],
    )


def cli_exit_code_for(exception: Exception) -> int:
    if isinstance(exception, ValidationError):
        return 2
    if isinstance(exception, DomainError):
        return 3
    return 1
