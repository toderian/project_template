import json
import os
import tempfile
import unittest

import guard


class GuardTest(unittest.TestCase):
    def test_write_inside_and_outside(self):
        self.assertTrue(guard.may_write("/srv/job", "out/a.txt"))
        self.assertFalse(guard.may_write("/srv/job", "../other"))
        self.assertFalse(guard.may_write("/srv/job", "/etc/passwd"))

    def test_run(self):
        self.assertTrue(guard.may_run("ls -l"))
        self.assertFalse(guard.may_run("rm -rf ."))

    def test_policy(self):
        with tempfile.TemporaryDirectory() as d:
            policy = os.path.join(d, "policy.json")
            json.dump([os.path.join(d, "secret")], open(policy, "w"))
            self.assertTrue(guard.denied(policy, os.path.join(d, "secret")))


if __name__ == "__main__":
    unittest.main()
