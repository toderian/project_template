"""A small job queue that several worker processes share through one JSON file."""
import fcntl
import time
from contextlib import contextmanager

from . import store


class NotOwner(Exception):
    """The caller does not hold the job."""


class Queue:
    def __init__(self, path):
        self.path = str(path)

    @contextmanager
    def _locked(self):
        with open(self.path, "a+") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            yield

    def enqueue(self, payload):
        with self._locked():
            state = store.load(self.path)
            job_id = state["next_id"]
            state["next_id"] += 1
            state["jobs"].append({"id": job_id, "payload": payload, "status": "ready", "worker": None, "since": None})
            store.save(self.path, state)
        return job_id

    def claim(self, worker, now=None):
        """Give the oldest ready job to `worker`; None when there is none."""
        with self._locked():
            state = store.load(self.path)
            for job in state["jobs"]:
                if job["status"] == "ready":
                    job.update(status="running", worker=worker, since=time.time() if now is None else now)
                    store.save(self.path, state)
                    return job
        return None

    def complete(self, job_id, worker):
        """Mark a job done."""
        with self._locked():
            state = store.load(self.path)
            for job in state["jobs"]:
                if job["id"] == job_id:
                    job.update(status="done", worker=worker)
            store.save(self.path, state)

    def requeue_stale(self, max_age, now=None):
        """Make running jobs older than max_age seconds ready again; returns their ids."""
        now = time.time() if now is None else now
        state = store.load(self.path)
        stale = [j for j in state["jobs"] if j["status"] == "running" and now - j["since"] > max_age]
        if stale:
            with self._locked():
                for job in stale:
                    job.update(status="ready", worker=None, since=None)
                store.save(self.path, state)
        return [j["id"] for j in stale]

    def jobs(self):
        return store.load(self.path)["jobs"]
