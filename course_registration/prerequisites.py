from __future__ import annotations

from collections.abc import Callable
from importlib.metadata import entry_points
from typing import Protocol, cast


class PrerequisiteProviderUnavailable(Exception):
    """Raised when an authoritative prerequisite decision cannot be obtained."""


class PrerequisiteProvider(Protocol):
    def is_eligible(self, learner_id: str) -> bool: ...

    def check_ready(self) -> bool: ...


class UnconfiguredPrerequisiteProvider:
    def is_eligible(self, learner_id: str) -> bool:
        del learner_id
        raise PrerequisiteProviderUnavailable(
            "The prerequisite provider is not configured."
        )

    def check_ready(self) -> bool:
        return False


def load_production_prerequisite_provider() -> PrerequisiteProvider:
    candidates = entry_points(group="course_registration.prerequisite_providers")
    production_providers = [entry for entry in candidates if entry.name == "production"]
    if not production_providers:
        return UnconfiguredPrerequisiteProvider()
    if len(production_providers) != 1:
        raise RuntimeError(
            "Exactly one production prerequisite provider entry point is allowed."
        )
    factory = cast(Callable[[], PrerequisiteProvider], production_providers[0].load())
    provider = factory()
    if not callable(getattr(provider, "is_eligible", None)) or not callable(
        getattr(provider, "check_ready", None)
    ):
        raise TypeError("The production prerequisite provider is invalid.")
    return provider
