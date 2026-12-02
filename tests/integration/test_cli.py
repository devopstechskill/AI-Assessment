import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import patch

from course_registration.bootstrap import main


class TestCliHelpIntegration(unittest.TestCase):
    def test_module_entry_point_displays_help(self) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "course_registration", "--help"],
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Single-offering course registration service", result.stdout)
        self.assertIn("--version", result.stdout)

    def test_module_entry_point_displays_version(self) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "course_registration", "--version"],
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("course-registration 0.1.0", result.stdout)


class TestInvalidArgumentsCliIntegration(unittest.TestCase):
    def test_invalid_arguments_return_json_error_without_traceback(self) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "course_registration", "--unknown"],
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 2)
        self.assertIn('"code":"VALIDATION_FAILED"', result.stderr)
        self.assertNotIn("Traceback", result.stderr)


class TestCliCommandDispatchIntegration(unittest.TestCase):
    def test_interactive_enroll_read_drop_and_promotion_journey(self) -> None:
        commands = iter(
            [
                "enroll learner-1 eligible",
                "enroll learner-2 eligible",
                "list waitlisted",
                "drop learner-1",
                "list enrolled",
                "quit",
            ]
        )
        output = StringIO()
        errors = StringIO()

        with (
            patch("builtins.input", side_effect=lambda _: next(commands)),
            redirect_stdout(output),
            redirect_stderr(errors),
        ):
            result = main(["--capacity", "1"])

        self.assertEqual(result, 0)
        self.assertIn('"outcome":"ENROLLED"', output.getvalue())
        self.assertIn('"outcome":"WAITLISTED"', output.getvalue())
        self.assertIn('"promotion":"PROMOTED"', output.getvalue())
        self.assertIn('"state":"ENROLLED"', output.getvalue())
        self.assertEqual(errors.getvalue(), "")

    def test_interactive_commands_report_rejections_and_continue(self) -> None:
        commands = iter(
            [
                "help",
                "   ",
                "enroll learner-1 ineligible",
                "enroll learner-1 eligible",
                "enroll learner-2 eligible",
                "list",
                "list unknown-state",
                "unknown",
                'enroll "unterminated eligible',
                f"enroll {'x' * 2048} eligible",
                "drop learner-1",
                "exit",
            ]
        )
        output = StringIO()
        errors = StringIO()

        with (
            patch("builtins.input", side_effect=lambda _: next(commands)),
            redirect_stdout(output),
            redirect_stderr(errors),
        ):
            result = main(["--capacity", "1"])

        self.assertEqual(result, 0)
        self.assertIn("Commands: enroll", output.getvalue())
        self.assertIn('"outcome":"WAITLISTED"', output.getvalue())
        self.assertIn('"promotion":"PROMOTED"', output.getvalue())
        self.assertIn("PREREQUISITE_NOT_MET", errors.getvalue())
        self.assertGreaterEqual(errors.getvalue().count("VALIDATION_FAILED"), 4)

    def test_invalid_cli_capacity_returns_json_validation_error(self) -> None:
        errors = StringIO()

        with redirect_stderr(errors):
            result = main(["--capacity", "0"])

        self.assertEqual(result, 2)
        self.assertIn('"code":"VALIDATION_FAILED"', errors.getvalue())

    def test_cli_session_exits_cleanly_on_end_of_input(self) -> None:
        output = StringIO()

        with patch("builtins.input", side_effect=EOFError), redirect_stdout(output):
            result = main(["--capacity", "1"])

        self.assertEqual(result, 0)

    def test_cli_session_exits_cleanly_on_keyboard_interrupt(self) -> None:
        output = StringIO()
        errors = StringIO()

        with (
            patch("builtins.input", side_effect=KeyboardInterrupt),
            redirect_stdout(output),
            redirect_stderr(errors),
        ):
            result = main(["--capacity", "1"])

        self.assertEqual(result, 130)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(errors.getvalue(), "")
