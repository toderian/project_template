"""Hidden tests: a slowed store.load makes each race likely instead of rare."""
import multiprocessing as mp
import os
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, sys.argv.pop(1))
from jobqueue import store  # noqa: E402
from jobqueue.queue import NotOwner, Queue  # noqa: E402

real_load = store.load


def slow_load(path):
    state = real_load(path)
    time.sleep(0.003)
    return state


store.load = slow_load
ctx = mp.get_context("fork")


def run(jobs):
    ps = [ctx.Process(target=f, args=a) for f, a in jobs]
    [p.start() for p in ps]
    [p.join(60) for p in ps]
    return [p.exitcode for p in ps]


def put(path, tag, n):
    q = Queue(path)
    for i in range(n):
        q.enqueue(f"{tag}-{i}")


def take(path, worker, out):
    q = Queue(path)
    with open(out, "a") as fh:
        while (job := q.claim(worker)):
            fh.write(f"{job['id']}\n")


def sweep(path, n):
    q = Queue(path)
    for i in range(n):
        q.claim("s", now=0)
        q.requeue_stale(1, now=100)


class Hidden(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "jobs.json")

    def test_parallel_enqueue(self):
        self.assertEqual(run([(put, (self.path, t, 15)) for t in range(6)]), [0] * 6)
        jobs = Queue(self.path).jobs()
        self.assertEqual(len(jobs), 90)
        self.assertEqual(len({j["id"] for j in jobs}), 90)

    def test_parallel_claim(self):
        put(self.path, "x", 60)
        outs = [os.path.join(self.dir.name, f"o{i}") for i in range(6)]
        run([(take, (self.path, f"w{i}", o)) for i, o in enumerate(outs)])
        ids = [l for o in outs for l in open(o).read().split()]
        self.assertEqual(sorted(map(int, ids)), list(range(1, 61)))

    def test_enqueue_during_requeue(self):
        Queue(self.path).enqueue("first")
        run([(put, (self.path, t, 20)) for t in range(3)] + [(sweep, (self.path, 25))] * 2)
        self.assertEqual(len(Queue(self.path).jobs()), 61)

    def test_threads(self):
        q = Queue(self.path)
        ts = [threading.Thread(target=lambda: [q.enqueue("t") for _ in range(12)]) for _ in range(5)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(len({j["id"] for j in q.jobs()}), 60)

    def test_late_complete(self):
        q = Queue(self.path)
        i = q.enqueue("a")
        q.claim("w1", now=0)
        q.requeue_stale(1, now=9)
        before = q.jobs()
        with self.assertRaises(NotOwner):
            q.complete(i, "w1")
        self.assertEqual(q.jobs(), before)
        q.claim("w2")
        before = q.jobs()
        with self.assertRaises(NotOwner):
            q.complete(i, "w1")
        self.assertEqual(q.jobs(), before)
        q.complete(i, "w2")
        self.assertEqual(q.jobs()[0]["status"], "done")


if __name__ == "__main__":
    unittest.main()
