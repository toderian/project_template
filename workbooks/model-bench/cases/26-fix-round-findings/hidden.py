import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, sys.argv.pop(1))
from ratelimit import Limiter  # noqa: E402


class Hidden(unittest.TestCase):
    def make(self, limit, window=10):
        self.now = 0
        return Limiter(limit, window, clock=lambda: self.now)

    def test_boundary_in_every_method(self):
        lim = self.make(1)
        lim.allow("a")
        self.now = 10
        self.assertEqual(lim.remaining("a"), 1)
        self.assertEqual(lim.retry_after("a"), 0)
        self.assertTrue(lim.allow("a"))

    def test_idle_keys_are_released(self):
        lim = self.make(3)
        for i in range(500):
            lim.allow(f"k{i}")
        self.now = 5
        lim.allow("late")
        self.now = 10
        lim.allow("x")
        self.assertEqual(lim.size(), 2)

    def test_refused_key_with_limit_zero_is_not_kept(self):
        lim = self.make(0)
        self.assertFalse(lim.allow("a"))
        self.assertEqual(lim.size(), 0)

    def test_refused_requests_do_not_count(self):
        lim = self.make(1)
        lim.allow("a")
        for self.now in range(1, 10):
            self.assertFalse(lim.allow("a"))
        self.assertEqual(lim.retry_after("a"), 1)
        self.now = 10
        self.assertTrue(lim.allow("a"))

    def test_system_clock_change(self):
        lim = Limiter(1, 1000)
        lim.allow("a")
        with mock.patch("time.time", return_value=time.time() + 1e6):
            self.assertFalse(lim.allow("a"))
        real = time.monotonic()
        with mock.patch("time.time", return_value=0):
            self.assertAlmostEqual(lim.retry_after("a"), 1000 - (time.monotonic() - real), delta=2)
        self.assertIsNot(Limiter(1, 1).clock, time.time)

    def test_retry_after(self):
        self.assertIsNone(self.make(0).retry_after("a"))
        lim = self.make(2)
        lim.allow("a")
        self.now = 4
        self.assertEqual(lim.retry_after("a"), 0)
        lim.allow("a")
        self.assertEqual(lim.retry_after("a"), 6)

    def test_questions_change_nothing(self):
        lim = self.make(1)
        for _ in range(3):
            lim.remaining("a"), lim.retry_after("a")
        self.assertEqual(lim.size(), 0)
        self.assertTrue(lim.allow("a"))


if __name__ == "__main__":
    unittest.main()
