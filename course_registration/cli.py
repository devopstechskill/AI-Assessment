import argparse
import json
import shlex
import sys
from collections.abc import Callable
from typing import Never, TextIO

from course_registration import __version__
from course_registration.cli_errors import run_with_error_handling
from course_registration.errors import ValidationError
from course_registration.results import (
    DropResult,
    EnrollmentResult,
    RegistrationView,
)
from course_registration.services import (
    DropPromotionService,
    EnrollmentService,
    RegistrationQueryService,
)

MAX_COMMAND_LENGTH = 1024


class CliArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> Never:
        del message
        raise ValidationError()


def build_parser() -> CliArgumentParser:
    parser = CliArgumentParser(
        prog="course-registration",
        description="Single-offering course registration service.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--capacity",
        type=_positive_capacity,
        help="start an interactive session for an offering with this capacity",
    )
    return parser


def run_cli_session(
    enrollment: EnrollmentService,
    drop: DropPromotionService,
    query: RegistrationQueryService,
    input_fn: Callable[[str], str] | None = None,
    output: TextIO | None = None,
    error_output: TextIO | None = None,
) -> int:
    read_line = input if input_fn is None else input_fn
    out = sys.stdout if output is None else output
    err = sys.stderr if error_output is None else error_output

    while True:
        try:
            line = read_line("registration> ")
        except EOFError:
            return 0
        except KeyboardInterrupt:
            return 130
        if line.strip().lower() in {"quit", "exit"}:
            return 0

        def dispatch_command(current_line: str = line) -> int:
            return _dispatch(
                current_line,
                enrollment,
                drop,
                query,
                out,
            )

        try:
            run_with_error_handling(dispatch_command, stream=err)
        except KeyboardInterrupt:
            return 130


def _dispatch(
    line: str,
    enrollment: EnrollmentService,
    drop: DropPromotionService,
    query: RegistrationQueryService,
    output: TextIO,
) -> int:
    if len(line) > MAX_COMMAND_LENGTH:
        raise ValidationError()
    try:
        arguments = shlex.split(line)
    except ValueError as error:
        raise ValidationError() from error
    if not arguments:
        return 0

    command, *values = arguments
    if command == "help" and not values:
        output.write(
            "Commands: enroll <learner-id> <eligible|ineligible>, "
            "drop <learner-id>, list [enrolled|waitlisted], quit\n"
        )
        return 0
    if command == "enroll" and len(values) == 2:
        learner_id, eligibility = values
        if eligibility not in {"eligible", "ineligible"}:
            raise ValidationError()
        enrollment_result = enrollment.enroll(
            learner_id,
            eligible=eligibility == "eligible",
        )
        output.write(
            json.dumps(
                _enrollment_result_dict(enrollment_result),
                separators=(",", ":"),
            )
            + "\n"
        )
        return 0
    if command == "drop" and len(values) == 1:
        drop_result = drop.drop(values[0])
        output.write(
            json.dumps(_drop_result_dict(drop_result), separators=(",", ":")) + "\n"
        )
        return 0
    if command == "list" and len(values) <= 1:
        state = values[0] if values else None
        page = query.list_registrations(state=state)
        output.write(
            json.dumps(
                [_registration_dict(record) for record in page],
                separators=(",", ":"),
            )
            + "\n"
        )
        return 0
    raise ValidationError()


def _enrollment_result_dict(result: EnrollmentResult) -> dict[str, str]:
    return {
        "learner_id": result.learner_id,
        "outcome": result.outcome.value,
    }


def _drop_result_dict(result: DropResult) -> dict[str, str | bool]:
    return {
        "learner_id": result.learner_id,
        "dropped": result.dropped,
        "promotion": result.promotion.value,
    }


def _registration_dict(
    registration: RegistrationView,
) -> dict[str, str | bool | int | None]:
    return {
        "learner_id": registration.learner_id,
        "state": registration.state,
        "eligible": registration.eligible,
        "created_at": registration.created_at.isoformat(),
        "updated_at": registration.updated_at.isoformat(),
        "waitlist_sequence": registration.waitlist_sequence,
    }


def _positive_capacity(value: str) -> int:
    try:
        capacity = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "capacity must be a positive integer"
        ) from error
    if capacity < 1:
        raise argparse.ArgumentTypeError("capacity must be a positive integer")
    return capacity
