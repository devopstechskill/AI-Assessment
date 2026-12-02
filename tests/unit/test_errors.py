import json
from io import StringIO

from course_registration.cli_errors import run_with_error_handling, write_cli_error
from course_registration.errors import (
    AlreadyEnrolledError,
    AlreadyWaitlistedError,
    ConflictError,
    DomainError,
    ErrorCode,
    ErrorResponse,
    NotEnrolledError,
    PrerequisiteNotMetError,
    RateLimitedError,
    ResourceNotFoundError,
    ValidationError,
    cli_exit_code_for,
    error_response_for,
)
from tests.support.base import BaseTestCase


class TestDomainErrorCatalogue(BaseTestCase):
    def test_domain_errors_have_stable_codes_and_safe_messages(self) -> None:
        cases: tuple[tuple[DomainError, ErrorCode], ...] = (
            (ValidationError(), ErrorCode.VALIDATION_FAILED),
            (PrerequisiteNotMetError(), ErrorCode.PREREQUISITE_NOT_MET),
            (ResourceNotFoundError(), ErrorCode.RESOURCE_NOT_FOUND),
            (ConflictError(), ErrorCode.CONFLICT),
            (AlreadyEnrolledError(), ErrorCode.ALREADY_ENROLLED),
            (AlreadyWaitlistedError(), ErrorCode.ALREADY_WAITLISTED),
            (NotEnrolledError(), ErrorCode.NOT_ENROLLED),
            (RateLimitedError(), ErrorCode.RATE_LIMITED),
        )

        for error, expected_code in cases:
            with self.subTest(error=type(error).__name__):
                response = error_response_for(error)
                self.assertEqual(response.code, expected_code)
                self.assertTrue(response.message)
                self.assertNotIn("Traceback", response.message)
                self.assertNotIn("SELECT ", response.message)

    def test_unexpected_error_is_redacted(self) -> None:
        response = error_response_for(RuntimeError("secret SQL SELECT * FROM users"))

        self.assertEqual(response.code, ErrorCode.INTERNAL_ERROR)
        self.assertNotIn("secret", response.message)
        self.assertNotIn("SELECT", response.message)

    def test_domain_exception_message_cannot_leak_arbitrary_details(self) -> None:
        response = error_response_for(
            ConflictError("database password and SQL must not leak")
        )

        self.assertEqual(response.code, ErrorCode.CONFLICT)
        self.assertNotIn("password", response.message)
        self.assertNotIn("SQL", response.message)

    def test_error_response_uses_stable_json_envelope(self) -> None:
        response = ErrorResponse(ErrorCode.VALIDATION_FAILED, "Invalid learner ID.")

        self.assertEqual(
            json.loads(response.to_json()),
            {
                "error": {
                    "code": "VALIDATION_FAILED",
                    "message": "Invalid learner ID.",
                }
            },
        )

    def test_cli_exit_codes_distinguish_validation_domain_and_internal_errors(
        self,
    ) -> None:
        self.assertEqual(cli_exit_code_for(ValidationError()), 2)
        self.assertEqual(cli_exit_code_for(NotEnrolledError()), 3)
        self.assertEqual(cli_exit_code_for(RuntimeError()), 1)


class TestCliErrorHandler(BaseTestCase):
    def test_cli_error_writer_redacts_unexpected_exception(self) -> None:
        output = StringIO()

        result = write_cli_error(
            RuntimeError("database password and SQL must not leak"),
            stream=output,
        )

        self.assertEqual(result, 1)
        self.assertEqual(
            json.loads(output.getvalue()),
            {
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred.",
                }
            },
        )

    def test_cli_error_writer_preserves_domain_error(self) -> None:
        output = StringIO()

        result = write_cli_error(ValidationError("Invalid learner ID."), output)

        self.assertEqual(result, 2)
        self.assertIn("VALIDATION_FAILED", output.getvalue())
        self.assertIn("Request validation failed.", output.getvalue())

    def test_global_handler_maps_domain_exception_to_error_json(self) -> None:
        output = StringIO()

        def fail() -> int:
            raise NotEnrolledError()

        result = run_with_error_handling(fail, stream=output)

        self.assertEqual(result, 3)
        self.assertIn('"code":"NOT_ENROLLED"', output.getvalue())

    def test_global_handler_redacts_unexpected_exception(self) -> None:
        output = StringIO()

        def fail() -> int:
            raise RuntimeError("SQL credentials")

        result = run_with_error_handling(fail, stream=output)

        self.assertEqual(result, 1)
        self.assertIn('"code":"INTERNAL_ERROR"', output.getvalue())
        self.assertNotIn("SQL", output.getvalue())
        self.assertNotIn("credentials", output.getvalue())

    def test_internal_log_records_exception_type_without_details(self) -> None:
        output = StringIO()

        with self.assertLogs(
            "course_registration.cli_errors",
            level="ERROR",
        ) as captured:
            write_cli_error(
                RuntimeError("raw learner PII and database secret"),
                stream=output,
            )

        log_entry = json.loads(captured.records[0].getMessage())
        self.assertEqual(
            log_entry,
            {
                "event": "unhandled_error",
                "exception_type": "RuntimeError",
            },
        )
