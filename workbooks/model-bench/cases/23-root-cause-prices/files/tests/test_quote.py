import unittest

from pricing import books
from pricing.quote import quote


class QuoteTest(unittest.TestCase):
    def setUp(self):
        books.clear()

    def test_tier(self):
        self.assertEqual(quote("eu", "2026-01-10", "bolt", 10), 9000)

    def test_second_customer_pays_list_price(self):
        quote("eu", "2026-01-10", "bolt", 1, discount=10)
        self.assertEqual(quote("eu", "2026-01-10", "bolt", 1), 1000)


if __name__ == "__main__":
    unittest.main()
