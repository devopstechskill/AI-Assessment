import sys
import unittest
from datetime import UTC

from course_registration.clock import SystemClock


class TestEnvironmentSmokeIntegration(unittest.TestCase):
    def test_supported_python_runtime_and_utc_clock_are_available(self) -> None:
        self.assertGreaterEqual(sys.version_info, (3, 12))
        self.assertEqual(SystemClock().now().tzinfo, UTC)
