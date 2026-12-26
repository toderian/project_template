import os
import tempfile
import unittest

from jobqueue.queue import Queue


class QueueTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.q = Queue(os.path.join(self.dir.name, "jobs.json"))

    def test_claim_and_complete(self):
        job_id = self.q.enqueue("a")
        self.assertEqual(self.q.claim("w1")["id"], job_id)
        self.assertIsNone(self.q.claim("w2"))
        self.q.complete(job_id, "w1")
        self.assertEqual(self.q.jobs()[0]["status"], "done")

    def test_requeue_stale(self):
        job_id = self.q.enqueue("a")
        self.q.claim("w1", now=0)
        self.assertEqual(self.q.requeue_stale(10, now=11), [job_id])
        self.assertEqual(self.q.claim("w2")["id"], job_id)


if __name__ == "__main__":
    unittest.main()
