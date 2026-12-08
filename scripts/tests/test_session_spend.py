"""session_spend.py N, X and verdicts on synthetic transcripts (token counts chosen by hand)."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/study"))
import session_spend

MIN = 60


def turn(mid, minute, read, w5=0, w1=0, out=0):
    h, m = divmod(minute, 60)
    usage = {"input_tokens": 0, "output_tokens": out, "cache_read_input_tokens": read,
             "cache_creation_input_tokens": w5 + w1,
             "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}}
    return {"type": "assistant", "timestamp": "2026-12-01T%02d:%02d:00.000Z" % (10 + h, m),
            "message": {"id": mid, "content": [], "usage": usage}}


def write(path, rows, kind=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    if kind:
        path.with_suffix(".meta.json").write_text(json.dumps({"agentType": kind}), encoding="utf-8")


def run(root):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        session_spend.main(["--claude", str(root), "--since", "2026-12-01", "--json"])
    return json.loads(out.getvalue())


class Spend(unittest.TestCase):
    def test_gaps_and_verdicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = Path(tmp) / "proj" / "s1" / "subagents"
            # 5m card: write 100, resume after 10 min: context 100 read + 50 write is X, no N.
            write(sub / "agent-a.jsonl", [turn("m1", 0, 0, w5=100), turn("m2", 10, 100, w5=50)], "five")
            # 1h card, same shape: X is the same number.
            write(sub / "agent-b.jsonl", [turn("m1", 0, 0, w1=100), turn("m2", 10, 100, w1=50)], "one")
            # gap over an hour: a full write on either card, counts in N.
            write(sub / "agent-c.jsonl", [turn("m1", 0, 0, w5=100), turn("m2", 90, 0, w5=150)], "long")
            # duplicate message id (streamed lines): usage counted once, last line wins.
            write(sub / "agent-d.jsonl", [turn("m1", 0, 0, w5=10), turn("m1", 0, 0, w5=100), turn("m2", 1, 100, w5=5)], "dup")
            # mixed writes: 1h set but most writes are 5m.
            write(sub / "agent-e.jsonl", [turn("m1", 0, 0, w5=90, w1=10)], "mixed")
            rows = run(tmp)
        five, one, long_, dup = rows["five"], rows["one"], rows["long"], rows["dup"]
        self.assertEqual((five["N"], five["X"], one["N"], one["X"]), (100, 150, 100, 150))
        self.assertEqual(five["X/N"], 1.5)
        self.assertEqual((long_["N"], long_["X"]), (250, 0))
        self.assertEqual((dup["N"], dup["X"], dup["writes_5m"]), (105, 0, 105))
        self.assertEqual(five["verdict"], "keep 5m")  # ratio qualifies, but 1 run is under the 20 run floor
        self.assertEqual(one["verdict"], "keep 1h")
        self.assertEqual(rows["mixed"]["verdict"], "1h set but writes are 5m")

    def test_move_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = Path(tmp) / "proj" / "s1" / "subagents"
            for i in range(20):
                write(sub / ("agent-up%d.jsonl" % i), [turn("m1", 0, 0, w5=100), turn("m2", 10, 100, w5=50)], "up")
                write(sub / ("agent-rv%d.jsonl" % i), [turn("m1", 0, 0, w5=100), turn("m2", 10, 100, w5=50)], "reviewer")
                write(sub / ("agent-dn%d.jsonl" % i), [turn("m1", 0, 0, w1=100), turn("m2", 90, 0, w1=100)], "down")
            rows = run(tmp)
        self.assertEqual(rows["up"]["verdict"], "move to 1h")
        self.assertEqual(rows["reviewer"]["verdict"], "keep 5m")
        self.assertEqual(rows["down"]["verdict"], "move to 5m")

    def test_main_thread(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(Path(tmp) / "proj" / "s1.jsonl", [turn("m1", 0, 10, w5=10), turn("m2", 1, 30, w5=10)])
            main = run(tmp)["(main thread)"]
        self.assertEqual((main["sessions"], main["context_median"]), (1, 30))


if __name__ == "__main__":
    unittest.main()
