import sys
import unittest

sys.path.insert(0, sys.argv.pop(1))
from pricing import books, source  # noqa: E402
from pricing.quote import quote  # noqa: E402
from pricing.sheet import price_sheet  # noqa: E402


class Hidden(unittest.TestCase):
    def setUp(self):
        books.clear()
        self.reads = 0
        real = source.read_book

        def counted(*a, **k):
            self.reads += 1
            return real(*a, **k)
        source.read_book = counted
        self.addCleanup(setattr, source, "read_book", real)

    def test_discount_does_not_leak(self):
        self.assertEqual(quote("eu", "2026-02-10", "bolt", 1, 10), 900)
        self.assertEqual(quote("eu", "2026-02-10", "bolt", 1), 1000)
        self.assertEqual(quote("eu", "2026-02-10", "bolt", 1, 10), 900)

    def test_new_book_applies_and_old_one_stays(self):
        self.assertEqual(quote("eu", "2026-02-27", "nut", 2), 800)
        self.assertEqual(quote("eu", "2026-03-02", "bolt", 1), 1200)
        self.assertEqual(quote("eu", "2026-02-27", "bolt", 1), 1000)

    def test_sheet_does_not_leak(self):
        self.assertEqual(price_sheet("eu", "2026-02-10"), [("bolt", 10, 900), ("bolt", 1, 1000), ("nut", 1, 400)])
        self.assertEqual(quote("eu", "2026-02-10", "bolt", 10), 9000)

    def test_any_caller_may_change_its_book(self):
        try:
            mine = books.book("eu", "2026-02-10")
            mine["bolt"]["tiers"][0][1] = 1
            mine["bolt"]["tiers"].clear()
        except (TypeError, AttributeError):
            pass    # a read-only book is fine too
        self.assertEqual(quote("eu", "2026-02-10", "bolt", 1), 1000)

    def test_cache_still_works(self):
        for _ in range(5):
            quote(" EU", "2026-02-10", "bolt", 1, 5)
            price_sheet("eu", "2026-02-10")
        self.assertEqual(self.reads, 1)


if __name__ == "__main__":
    unittest.main()
