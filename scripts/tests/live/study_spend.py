"""Local USD reservations for a study run. Only trusted adapter code supplies prices."""
import contextlib
import os
from pathlib import Path
import re
import stat

from task_objective import locked, read_json, write_json


class SpendRefused(ValueError):
    pass


SCALE = 1_000_000_000
MAX_JOBS = 256


def nanodollars(text):
    """Parse exact nonnegative USD. Reject fractions smaller than the ledger unit."""
    if not isinstance(text, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,6})(?:\.[0-9]{1,9})?", text):
        raise SpendRefused("expected USD with at most seven whole and nine fractional digits")
    whole, _, fraction = text.partition(".")
    return int(whole) * SCALE + int(fraction.ljust(9, "0"))


class StudySpend:
    """One owner-controlled directory per study. A reservation never invokes its consumer."""
    def __init__(self, directory, ceiling_usd):
        self.directory = Path(directory)
        self.path = self.directory / "spend.json"
        self.ceiling = nanodollars(ceiling_usd)

    @contextlib.contextmanager
    def _ledger(self, *, create=False):
        if create:
            # A second first-time borrower must see the initialized file or the failed initialization.
            with locked(self.directory.parent):
                try:
                    self.directory.mkdir(mode=0o700)
                except FileExistsError:
                    pass
                else:
                    self._save({"ceiling": self.ceiling, "jobs": {}})
                    self._sync(self.directory.parent)
        info = self.directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise SpendRefused("study spend ledger needs a private directory owned by this user")
        with locked(self.directory):
            info = self.path.lstat()
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_size > 64 * 1024):
                raise SpendRefused("invalid study spend ledger file")
            state = read_json(self.path)
            if not isinstance(state, dict) or type(state.get("ceiling")) is not int or state["ceiling"] != self.ceiling:
                raise SpendRefused("study spend ceiling differs from its stored value")
            jobs = state.get("jobs")
            if not isinstance(jobs, dict) or len(jobs) > MAX_JOBS:
                raise SpendRefused("invalid study reservations")
            for key, row in jobs.items():
                if (not re.fullmatch(r"[a-zA-Z0-9._-]{1,64}", key) or not isinstance(row, list) or len(row) != 2
                        or type(row[0]) is not int or not 0 <= row[0] <= self.ceiling
                        or row[1] is not None and (type(row[1]) is not int or row[1] < 0)):
                    raise SpendRefused("invalid study reservation")
            yield state

    @staticmethod
    def _sync(directory):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _save(self, state):
        write_json(self.path, state)
        self._sync(self.directory)

    @staticmethod
    def _balance(jobs):
        held = sum(bound for bound, actual in jobs.values() if actual is None)
        spent = sum(actual for _, actual in jobs.values() if actual is not None)
        return held, spent

    def balance(self):
        """Return outstanding reservations and settled charges in integer nanodollars."""
        with self._ledger() as state:
            return self._balance(state["jobs"])

    def reserve(self, invocation, upper_bound_usd):
        """Call before a paid operation. A missing verified bound is always refused."""
        if self.ceiling == 0:
            raise SpendRefused("study spend ceiling is zero")
        if upper_bound_usd is None:
            raise SpendRefused("study has no verified upper bound for this paid operation")
        bound = nanodollars(upper_bound_usd)
        if not isinstance(invocation, str) or not re.fullmatch(r"[a-zA-Z0-9._-]{1,64}", invocation):
            raise SpendRefused("invalid study invocation identifier")
        with self._ledger(create=True) as state:
            jobs = state["jobs"]
            if invocation in jobs:
                raise SpendRefused("study invocation already reserved or settled")
            if len(jobs) == MAX_JOBS:
                raise SpendRefused("study invocation limit reached")
            held, spent = self._balance(jobs)
            if any(actual is not None and actual > maximum for maximum, actual in jobs.values()):
                raise SpendRefused("study adapter exceeded a verified upper bound")
            if held + spent + bound > self.ceiling:
                raise SpendRefused("insufficient remaining study spend ceiling")
            jobs[invocation] = [bound, None]
            self._save(state)

    def settle(self, invocation, actual_usd):
        """Record a terminal charge verified by the adapter. Missing evidence leaves the hold."""
        actual = nanodollars(actual_usd)
        with self._ledger() as state:
            jobs = state["jobs"]
            if invocation not in jobs:
                raise SpendRefused("unknown study invocation")
            _, previous = jobs[invocation]
            if previous is not None:
                if actual != previous:
                    raise SpendRefused("conflicting terminal charge")
                return
            jobs[invocation][1] = actual
            self._save(state)
