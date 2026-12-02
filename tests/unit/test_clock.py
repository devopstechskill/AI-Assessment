from datetime import timedelta

from tests.support.base import BaseTestCase


class TestDeterministicClock(BaseTestCase):
    def test_clock_returns_fixed_time_until_advanced(self) -> None:
        initial_time = self.clock.now()

        self.assertEqual(self.clock.now(), initial_time)

        self.clock.advance(timedelta(seconds=5))

        self.assertEqual(self.clock.now(), initial_time + timedelta(seconds=5))
