"""token_patterns.py counts, checked against hand counts on synthetic transcripts."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/study"))
import token_patterns

DAY = "2026-12-01T10:00:00.000Z"


def use(i, name, **inp):
    return {"type": "assistant", "timestamp": DAY, "message": {"content": [
        {"type": "tool_use", "id": "t%d" % i, "name": name, "input": inp}]}}


def result(i, text, **tur):
    row = {"type": "user", "timestamp": DAY, "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t%d" % i, "content": text}]}}
    if tur:
        row["toolUseResult"] = tur
    return row


def user(content):
    return {"type": "user", "timestamp": DAY, "message": {"content": content}}


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def run_json(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        token_patterns.main([*args, "--json"])
    return json.loads(out.getvalue())["periods"]["all"]


class ClaudeCounts(unittest.TestCase):
    def test_hand_counts(self):
        report = "## Status: DONE\n## Verdict: PASS\nbody"
        handback = 'Another Claude session sent a message:\n<agent-message from="aaa">\nVerdict: FAIL\n'
        main = [
            use(1, "Bash", command="cat > docs/_runs/T-1/phase-1/review-spec.md <<'EOF'\n## Status: DONE\nEOF"),
            use(2, "Bash", command="sleep 30; tail log"),
            use(3, "Bash", command="sleep 30"),
            use(4, "Bash", command="ls"),
            use(5, "Bash", command="until [ -s f ]; do sleep 5; done"),
            use(6, "Bash", command="sed -i s/pending/done/ docs/_runs/T-1/state.md"),
            use(7, "Bash", command="cat docs/_runs/T-1/state.md"),
            use(8, "Agent", prompt="x"),
            result(8, "launched", agentId="aaa", status="async_launched"),
            user("<task-notification>\n<result>%s</result>\n</task-notification>" % report),
            user("<task-notification>\n<result>This agent's report %s as a message</result></task-notification>"
                 % token_patterns.STUB),
            user(handback),
            user([{"type": "text", "text": "Base directory for this skill: /p/execute-plan\n\n# Run"}]),
            use(9, "Read", file_path="/p/execute-plan/references/a.md"),
            result(9, "abcde"),
        ]
        sub = [
            use(1, "Bash", command="pytest -q"),
            use(2, "Bash", command="sleep 10"),
            use(3, "Bash", command="sleep 10"),
        ]
        other = [use(1, "Bash", command="ls")]
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            write_jsonl(proj / "s1.jsonl", main)
            write_jsonl(proj / "s1/subagents/agent-aaa.jsonl", sub)
            write_jsonl(proj / "s1/subagents/agent-bbb.jsonl", other)
            s = run_json("--claude", str(proj.parent), "--codex", str(Path(tmp) / "none"))
        self.assertEqual(s["task_runs"], 1)
        self.assertEqual((s["wait_calls_main"], s["wait_episodes_main"]), (3, 2))
        self.assertEqual((s["check_subagents"], s["wait_calls_per_check_subagent"]), (1, 2.0))
        self.assertEqual(s["saved_replies"], 1)
        self.assertEqual((s["state_edit_strict"], s["state_edit_loose"]), (1, 2))
        self.assertEqual(s["replies"], 2)
        self.assertEqual(s["reply_chars_by_verdict"]["PASS"]["mean"], len(report))
        self.assertEqual(s["reply_chars_by_verdict"]["FAIL"]["n"], 1)
        self.assertEqual(s["doc_bytes"]["execute-plan/references/a.md"], 5)
        self.assertEqual(s["doc_loads"], 2)

    def test_date_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_jsonl(Path(tmp) / "p/s.jsonl", [use(1, "Bash", command="sleep 5")])
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                token_patterns.main(["--claude", tmp, "--codex", tmp + "/none", "--since", "2026-12-02", "--json"])
            self.assertEqual(json.loads(out.getvalue())["periods"], {})


class CodexCounts(unittest.TestCase):
    def test_subagent_waits_and_reply(self):
        rows = [
            {"type": "session_meta", "timestamp": DAY, "payload": {"source": {"subagent": {"thread_spawn": {}}}}},
            {"type": "response_item", "timestamp": DAY, "payload": {
                "type": "custom_tool_call", "name": "exec", "call_id": "c1",
                "input": 'await tools.exec_command({cmd:"pytest -q && sleep 5"})'}},
            {"type": "response_item", "timestamp": DAY, "payload": {
                "type": "function_call", "name": "wait", "arguments": "{}"}},
            {"type": "event_msg", "timestamp": DAY, "payload": {
                "type": "task_complete", "last_agent_message": "## Verdict: FAIL\nx"}},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            write_jsonl(Path(tmp) / "2026/12/01/rollout-a.jsonl", rows)
            s = run_json("--claude", tmp + "/none", "--codex", tmp)
        self.assertEqual((s["wait_calls_sub"], s["check_subagents"]), (2, 1))
        self.assertEqual(s["reply_chars_by_verdict"]["FAIL"]["n"], 1)


if __name__ == "__main__":
    unittest.main()
