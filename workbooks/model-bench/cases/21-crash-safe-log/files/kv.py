"""A key-value store: a log of operations plus a snapshot. One process uses a directory at a time."""
import json
import os


class CorruptLog(Exception):
    """A damaged record that is not the unfinished end of the log."""


class Store:
    def __init__(self, directory):
        self.log_path = os.path.join(directory, "log.jsonl")
        self.snap_path = os.path.join(directory, "snapshot.json")
        self.data = {}
        if os.path.exists(self.snap_path):
            with open(self.snap_path) as fh:
                self.data = json.load(fh)
        if os.path.exists(self.log_path):
            with open(self.log_path) as fh:
                for line in fh:
                    self._apply(json.loads(line))
        self.fh = open(self.log_path, "a")

    def _apply(self, rec):
        if rec["op"] == "put":
            self.data[rec["k"]] = rec["v"]
        elif rec["op"] == "del":
            self.data.pop(rec["k"], None)
        elif rec["op"] == "incr":
            self.data[rec["k"]] = self.data.get(rec["k"], 0) + rec["v"]

    def _append(self, rec):
        self.fh.write(json.dumps(rec) + "\n")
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
        self.fh.close()
        with open(self.snap_path, "w") as fh:
            json.dump(self.data, fh)
        self.fh = open(self.log_path, "w")

    def close(self):
        self.fh.close()
