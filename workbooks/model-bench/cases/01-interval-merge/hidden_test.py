"""Hidden acceptance tests for case 01. Run with the candidate dir on sys.path."""
import sys, unittest
sys.path.insert(0, sys.argv.pop(1) if len(sys.argv) > 1 else ".")
from intervals import merge, total_length


class Hidden(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(merge([(5, 7), (1, 3), (2, 4)]), [(1, 4), (5, 7)])

    def test_touching(self):
        self.assertEqual(merge([(1, 3), (3, 5)]), [(1, 5)])

    def test_gap(self):
        self.assertEqual(merge([(1, 2), (3, 4)]), [(1, 2), (3, 4)])

    def test_empty(self):
        self.assertEqual(merge([]), [])
        self.assertEqual(total_length([]), 0)

    def test_bad_order(self):
        with self.assertRaises(ValueError) as cm:
            merge([(1, 2), (5, 3)])
        self.assertIn("5", str(cm.exception))

    def test_zero_length_and_contained(self):
        self.assertEqual(merge([(2, 2)]), [(2, 2)])
        self.assertEqual(merge([(1, 10), (2, 3), (4, 4)]), [(1, 10)])

    def test_no_mutation_and_generator(self):
        data = [(3, 4), (1, 2)]
        merge(data)
        self.assertEqual(data, [(3, 4), (1, 2)])
        self.assertEqual(merge(p for p in [(1, 2), (2, 3)]), [(1, 3)])

    def test_types(self):
        for bad in [[(True, 2)], [(1, False)], [("1", 2)], [(None, 1)]]:
            with self.assertRaises(TypeError):
                merge(bad)

    def test_float_and_total(self):
        self.assertEqual(merge([(0.5, 1.5), (1.5, 2.0)]), [(0.5, 2.0)])
        self.assertEqual(total_length([(1, 3), (2, 5), (10, 10), (7, 8)]), 5)

    def test_returns_tuples(self):
        self.assertTrue(all(isinstance(p, tuple) for p in merge([[1, 2], [2, 3]])))


if __name__ == "__main__":
    unittest.main(verbosity=1)
