import unittest

import store


class PageCountTest(unittest.TestCase):
    def test_counts(self):
        for total, size, pages in [(0, 10, 0), (1, 10, 1), (10, 10, 1), (11, 10, 2), (25, 10, 3), (5, 1, 5)]:
            with self.subTest(total=total, size=size):
                self.assertEqual(store.page_count(total, size), pages)

    def test_default_size(self):
        self.assertEqual(store.page_count(20), 2)

    def test_rejects_bad_input(self):
        for total, size in [(-1, 10), (5, 0), (5, -2)]:
            with self.subTest(total=total, size=size), self.assertRaises(ValueError):
                store.page_count(total, size)

    def test_matches_list_page(self):
        names = [f"n{i}" for i in range(23)]
        pages = store.page_count(len(names), 10)
        self.assertEqual(sum(len(store.list_page(names, p, 10)) for p in range(1, pages + 1)), 23)
        self.assertEqual(store.list_page(names, pages + 1, 10), [])


if __name__ == "__main__":
    unittest.main()
