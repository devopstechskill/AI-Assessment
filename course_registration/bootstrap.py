from collections.abc import Sequence

from course_registration.cli import build_parser, run_cli_session
from course_registration.cli_errors import run_with_error_handling
from course_registration.clock import SystemClock
from course_registration.repository import InMemoryOfferingRepository
from course_registration.services import (
    DropPromotionService,
    EnrollmentService,
    RegistrationQueryService,
)


def main(argv: Sequence[str] | None = None) -> int:
    return run_with_error_handling(lambda: _run(argv))


def _run(argv: Sequence[str] | None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    if arguments.capacity is None:
        parser.print_help()
        return 0

    repository = InMemoryOfferingRepository(arguments.capacity, SystemClock())
    return run_cli_session(
        EnrollmentService(repository),
        DropPromotionService(repository),
        RegistrationQueryService(repository),
    )
