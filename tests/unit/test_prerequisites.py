from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from course_registration.prerequisites import (
    PrerequisiteProviderUnavailable,
    UnconfiguredPrerequisiteProvider,
    load_production_prerequisite_provider,
)


class FakeProvider:
    def is_eligible(self, learner_id: str) -> bool:
        return learner_id == "eligible"

    def check_ready(self) -> bool:
        return True


class PrerequisiteProviderTest(unittest.TestCase):
    def test_unconfigured_provider_fails_closed(self) -> None:
        provider = UnconfiguredPrerequisiteProvider()

        self.assertFalse(provider.check_ready())
        with self.assertRaises(PrerequisiteProviderUnavailable):
            provider.is_eligible("learner-1")

    def test_missing_entrypoint_returns_unconfigured_provider(self) -> None:
        with patch(
            "course_registration.prerequisites.entry_points",
            return_value=[],
        ):
            provider = load_production_prerequisite_provider()

        self.assertIsInstance(provider, UnconfiguredPrerequisiteProvider)

    def test_loads_exactly_one_valid_production_entrypoint(self) -> None:
        entrypoint = SimpleNamespace(
            name="production",
            load=lambda: FakeProvider,
        )
        with patch(
            "course_registration.prerequisites.entry_points",
            return_value=[entrypoint],
        ):
            provider = load_production_prerequisite_provider()

        self.assertIsInstance(provider, FakeProvider)
        self.assertTrue(provider.check_ready())

    def test_rejects_duplicate_or_invalid_entrypoints(self) -> None:
        entrypoint = SimpleNamespace(name="production", load=lambda: FakeProvider)
        with patch(
            "course_registration.prerequisites.entry_points",
            return_value=[entrypoint, entrypoint],
        ):
            with self.assertRaises(RuntimeError):
                load_production_prerequisite_provider()

        invalid_entrypoint = SimpleNamespace(
            name="production",
            load=lambda: lambda: object(),
        )
        with patch(
            "course_registration.prerequisites.entry_points",
            return_value=[invalid_entrypoint],
        ):
            with self.assertRaises(TypeError):
                load_production_prerequisite_provider()
