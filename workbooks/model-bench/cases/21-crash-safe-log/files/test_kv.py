import tempfile
import unittest

from kv import Store


class KvTest(unittest.TestCase):
    def test_reopen_and_compact(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(d)
            s.put("a", 1)
            s.incr("n", 2)
            s.compact()
            s.incr("n")
            s.delete("a")
            s.close()
            s = Store(d)
            self.assertEqual((s.get("a"), s.get("n")), (None, 3))
            s.close()


if __name__ == "__main__":
    unittest.main()
