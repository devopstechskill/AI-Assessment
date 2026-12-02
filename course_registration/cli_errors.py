import json
import logging
import sys
from collections.abc import Callable
from typing import TextIO

from course_registration.errors import (
    DomainError,
    cli_exit_code_for,
    error_response_for,
)

logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())


def write_cli_error(exception: Exception, stream: TextIO | None = None) -> int:
    if not isinstance(exception, DomainError):
        logger.error(
            json.dumps(
                {
                    "event": "unhandled_error",
                    "exception_type": type(exception).__name__,
                },
                separators=(",", ":"),
            )
        )
    output = stream if stream is not None else sys.stderr
    output.write(error_response_for(exception).to_json())
    output.write("\n")
    return cli_exit_code_for(exception)


def run_with_error_handling(
    action: Callable[[], int],
    stream: TextIO | None = None,
) -> int:
    try:
        return action()
    except Exception as exception:
        return write_cli_error(exception, stream)
