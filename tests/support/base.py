import unittest

from tests.support.clock import FrozenClock, default_test_time


class BaseTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = FrozenClock(default_test_time())
