import os
import tempfile
import unittest

import store


class StoreTest(unittest.TestCase):
    def test_read_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            store.ROOT = d
            with open(os.path.join(d, "a.bin"), "wb") as fh:
                fh.write(b"xy")
            self.assertEqual(store.read_artifact("a.bin"), b"xy")

    def test_page_count(self):
        self.assertEqual(store.page_count(25, 10), 3)

    def test_mean_size(self):
        self.assertEqual(store.mean_size([2, 4]), 3)


if __name__ == "__main__":
    unittest.main()
