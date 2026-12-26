import unittest

from ratelimit import Limiter


class LimiterTest(unittest.TestCase):
    def test_limit(self):
        now = [0]
        lim = Limiter(2, 10, clock=lambda: now[0])
        self.assertEqual([lim.allow("a") for _ in range(3)], [True, True, False])
        now[0] = 11
        self.assertTrue(lim.allow("a"))


if __name__ == "__main__":
    unittest.main()
