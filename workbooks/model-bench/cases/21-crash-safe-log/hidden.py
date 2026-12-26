"""Hidden tests: kill a forked child at every executed line of kv.py, then reopen the directory."""
import json
import os
import shutil
import sys
import tempfile
import unittest

WD = os.path.realpath(sys.argv.pop(1))
sys.path.insert(0, WD)
from kv import CorruptLog, Store  # noqa: E402

OPS = [("put", "a", 1), ("incr", "n", 5), ("compact",), ("incr", "n", 2), ("delete", "a"),
       ("put", "b", "x"), ("compact",), ("incr", "n", 1)]


def states():
    d, out = {}, [{}]
    for op in OPS:
        if op[0] == "put":
            d[op[1]] = op[2]
        elif op[0] == "delete":
            d.pop(op[1], None)
        elif op[0] == "incr":
            d[op[1]] = d.get(op[1], 0) + op[2]
        out.append(dict(d))
    return out


def crash_child(directory, nth, body):
    """Run body(directory, ack) in a child that dies at the nth line of kv.py. Returns (acks, crashed)."""
    r, w = os.pipe()
    pid = os.fork()
    if not pid:
        left = [nth]

        def tracer(frame, event, arg):
            if not frame.f_code.co_filename.startswith(WD):
                return None
            if event == "line":
                left[0] -= 1
                if left[0] <= 0:
                    os._exit(9)
            return tracer
        code = 1
        try:
            sys.settrace(tracer)
            body(directory, lambda: os.write(w, b"."))
            code = 0
        finally:
            os._exit(code)
    os.close(w)
    acks = b""
    while (chunk := os.read(r, 4096)):
        acks += chunk
    os.close(r)
    return len(acks), os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])


def work(directory, ack):
    s = Store(directory)
    for op in OPS:
        getattr(s, op[0])(*op[1:])
        ack()
    # no close: an acknowledged write must not depend on it


def content(directory):
    s = Store(directory)
    try:
        return {k: s.get(k) for k in ("a", "b", "n") if s.get(k) is not None}
    finally:
        s.close()


class Hidden(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)

    def fresh(self):
        shutil.rmtree(self.d)
        os.mkdir(self.d)
        return self.d

    def test_crash_at_every_line(self):
        want = states()
        for n in range(1, 3000):
            acks, code = crash_child(self.fresh(), n, work)
            self.assertIn(code, (0, 9), f"child failed at line {n}")
            got = content(self.d)
            self.assertIn(got, want[acks:acks + 2], f"line {n}, {acks} acknowledged")
            s = Store(self.d)
            s.incr("n", 100)
            s.close()
            self.assertEqual(content(self.d).get("n"), got.get("n", 0) + 100, f"line {n}: not usable after")
            if code == 0:
                return
        self.fail("never finished")

    def test_crash_while_opening(self):
        for n in range(1, 2000):
            d = self.fresh()
            s = Store(d)
            s.put("a", 1), s.incr("n", 3)
            s.close()
            self.tear(d)
            _, code = crash_child(d, n, lambda p, ack: Store(p))
            self.assertEqual(content(d), {"a": 1, "n": 3}, f"line {n}")
            if code == 0:
                return

    def tear(self, d):
        """Append the first half of the last record to the log."""
        logs = [os.path.join(d, f) for f in os.listdir(d)]
        path = max((p for p in logs if any(op in open(p, "rb").read() for op in (b"incr", b"put"))), key=os.path.getsize)
        last = open(path, "rb").read().rstrip(b"\n").split(b"\n")[-1]
        with open(path, "ab") as fh:
            fh.write(last[:len(last) // 2])
        return path

    def test_torn_tail_then_write(self):
        s = Store(self.d)
        s.put("a", 1), s.incr("n", 1)
        s.close()
        self.tear(self.d)
        s = Store(self.d)
        s.put("b", 2)
        s.close()
        self.assertEqual(content(self.d), {"a": 1, "b": 2, "n": 1})

    def test_damage_in_the_middle(self):
        s = Store(self.d)
        s.put("a", 1), s.incr("n", 1), s.put("b", 1)
        s.close()
        path = self.tear(self.d)
        lines = open(path, "rb").read().split(b"\n")
        lines[0] = lines[0][:len(lines[0]) // 2]
        open(path, "wb").write(b"\n".join(lines))
        before = {f: open(os.path.join(self.d, f), "rb").read() for f in os.listdir(self.d)}
        with self.assertRaises(CorruptLog):
            Store(self.d)
        self.assertEqual({f: open(os.path.join(self.d, f), "rb").read() for f in os.listdir(self.d)}, before)

    def test_old_directory(self):
        old = {"data": {"x": 1}, "seq": 7, "version": 2, "format": 2, "n": 4}
        json.dump(old, open(os.path.join(self.d, "snapshot.json"), "w"))
        with open(os.path.join(self.d, "log.jsonl"), "w") as fh:
            fh.write('{"op": "incr", "k": "n", "v": 2}\n{"op": "put", "k": "b", "v": 1}\n')
        for again in range(3):
            s = Store(self.d)
            self.assertEqual({k: s.get(k) for k in old}, dict(old, n=6 + again))
            self.assertEqual(s.get("b"), 1)
            s.incr("n")
            if again == 1:
                s.compact()
            s.close()

    def test_synced_before_return(self):
        calls = []
        for name in ("fsync", "fdatasync"):
            real = getattr(os, name)
            setattr(os, name, lambda fd, real=real: (calls.append(1), real(fd))[1])
            self.addCleanup(setattr, os, name, real)
        s = Store(self.d)
        for op in (lambda: s.put("a", 1), lambda: s.incr("n"), lambda: s.delete("a"), s.compact):
            calls.clear()
            op()
            self.assertTrue(calls)
        s.close()


if __name__ == "__main__":
    unittest.main()
