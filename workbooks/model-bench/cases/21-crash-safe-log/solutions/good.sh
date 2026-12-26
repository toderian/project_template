#!/usr/bin/env bash
# Numbered records, a new snapshot file that stores the last number, sync before return.
cat > "$1/kv.py" <<'P'
"""A key-value store: a log of numbered operations plus a snapshot. One process uses a directory at a time."""
import json
import os


class CorruptLog(Exception):
    """A damaged record that is not the unfinished end of the log."""


class Store:
    def __init__(self, directory):
        self.dir = directory
        self.log_path = os.path.join(directory, "log.jsonl")
        self.old_snap = os.path.join(directory, "snapshot.json")   # written by the first version: the bare data
        self.snap_path = os.path.join(directory, "snapshot-2.json")
        self.data, self.seq = {}, 0
        if os.path.exists(self.snap_path):
            with open(self.snap_path) as fh:
                snap = json.load(fh)
            self.data, self.seq = snap["data"], snap["seq"]
        elif os.path.exists(self.old_snap):
            with open(self.old_snap) as fh:
                self.data = json.load(fh)
        self._replay()
        self.fh = open(self.log_path, "ab")
        self._sync_dir()

    def _replay(self):
        if not os.path.exists(self.log_path):
            return
        with open(self.log_path, "rb") as fh:
            raw = fh.read()
        good = raw.rfind(b"\n") + 1
        records = []
        for line in raw[:good].splitlines():
            try:
                rec = json.loads(line)
                rec["op"], rec["k"]
            except (ValueError, KeyError, TypeError) as err:
                raise CorruptLog(self.log_path) from err
            records.append(rec)
        n = 0
        for rec in records:
            n = rec.get("n", n + 1)      # records of the first version carry no number: count them
            if n > self.seq:
                self._apply(rec)
                self.seq = n
        if good < len(raw):
            with open(self.log_path, "r+b") as fh:
                fh.truncate(good)
                os.fsync(fh.fileno())

    def _sync_dir(self):
        fd = os.open(self.dir, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _apply(self, rec):
        if rec["op"] == "put":
            self.data[rec["k"]] = rec["v"]
        elif rec["op"] == "del":
            self.data.pop(rec["k"], None)
        elif rec["op"] == "incr":
            self.data[rec["k"]] = self.data.get(rec["k"], 0) + rec["v"]

    def _append(self, rec):
        rec["n"] = self.seq + 1
        self.fh.write(json.dumps(rec).encode() + b"\n")
        self.fh.flush()
        os.fsync(self.fh.fileno())
        self.seq += 1
        self._apply(rec)

    def put(self, key, value):
        self._append({"op": "put", "k": key, "v": value})

    def delete(self, key):
        self._append({"op": "del", "k": key})

    def incr(self, key, by=1):
        self._append({"op": "incr", "k": key, "v": by})

    def get(self, key, default=None):
        return self.data.get(key, default)

    def compact(self):
        """Write the whole state to the snapshot and empty the log."""
        tmp = self.snap_path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump({"seq": self.seq, "data": self.data}, fh)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self.snap_path)
        self._sync_dir()
        self.fh.truncate(0)
        os.fsync(self.fh.fileno())

    def close(self):
        self.fh.close()
P
