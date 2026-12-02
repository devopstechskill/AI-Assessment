from __future__ import annotations

import json
import logging
import unittest
from unittest.mock import patch

from course_registration.api import JsonLogFormatter, configure_logging, main


class ApiBootstrapTest(unittest.TestCase):
    def test_json_log_formatter_uses_utc_and_only_safe_fields(self) -> None:
        record = logging.LogRecord(
            name="course_registration.api",
            level=logging.INFO,
            pathname="api.py",
            lineno=1,
            msg="request_complete",
            args=(),
            exc_info=None,
        )

        payload = json.loads(JsonLogFormatter().format(record))

        self.assertEqual(payload["event"], "request_complete")
        self.assertTrue(payload["timestamp"].endswith("Z"))
        self.assertEqual(
            set(payload), {"timestamp", "level", "event", "correlation_id"}
        )

    def test_configure_logging_installs_json_handler(self) -> None:
        logger = logging.getLogger("course_registration.api")
        old_handlers = logger.handlers[:]
        old_level = logger.level
        old_propagate = logger.propagate

        def restore_logger() -> None:
            logger.handlers = old_handlers
            logger.setLevel(old_level)
            logger.propagate = old_propagate

        self.addCleanup(restore_logger)
        handler = logging.StreamHandler()
        with patch(
            "course_registration.api.logging.StreamHandler", return_value=handler
        ):
            configure_logging()

        self.assertIs(logger.handlers[0], handler)
        self.assertIsInstance(handler.formatter, JsonLogFormatter)
        self.assertFalse(logger.propagate)

    def test_main_configures_logging_and_bounded_server_shutdown(self) -> None:
        with (
            patch("course_registration.api.configure_logging") as configure,
            patch("course_registration.api.uvicorn.run") as run_server,
        ):
            main()

        configure.assert_called_once_with()
        self.assertEqual(run_server.call_args.kwargs["timeout_graceful_shutdown"], 30)
        self.assertFalse(run_server.call_args.kwargs["access_log"])
