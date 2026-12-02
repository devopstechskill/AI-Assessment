import runpy
import sys
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from course_registration.bootstrap import main
from tests.support.base import BaseTestCase


class TestCliEntryPoint(BaseTestCase):
    def test_running_without_arguments_displays_help(self) -> None:
        output = StringIO()

        with redirect_stdout(output):
            result = main([])

        self.assertEqual(result, 0)
        self.assertIn("Single-offering course registration service", output.getvalue())

    def test_module_entry_point_exits_successfully(self) -> None:
        output = StringIO()

        with patch.object(sys, "argv", ["course-registration"]):
            with redirect_stdout(output), self.assertRaises(SystemExit) as raised:
                runpy.run_module("course_registration", run_name="__main__")

        self.assertEqual(raised.exception.code, 0)
        self.assertIn("Single-offering course registration service", output.getvalue())
