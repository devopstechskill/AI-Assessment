from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


@dataclass
class FrozenClock:
    current_time: datetime

    def now(self) -> datetime:
        return self.current_time

    def advance(self, amount: timedelta) -> None:
        self.current_time += amount


def default_test_time() -> datetime:
    return datetime(2026, 1, 1, tzinfo=UTC)
