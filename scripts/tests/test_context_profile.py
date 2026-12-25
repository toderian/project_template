#!/usr/bin/env python3
"""`at context` on a synthetic transcript built in a temporary directory."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AT = ROOT / "plugins/agents-core/lib/at.py"
sys.path.insert(0, str(AT.parent))
import context_profile  # noqa: E402

OLD = "00000000-0000-0000-0000-000000000001"  # a made-up session id
CUT = "... [truncated for compaction; use Read on the skill path if you need the full text]"


def call(mid, context, *uses, output=100, **extra):
    content = [{"type": "tool_use", "id": i, "name": n, "input": a} for i, n, a in uses]
    return {"parentUuid": "p", "type": "assistant", **extra,
            "message": {"id": mid, "content": content,
                        "usage": {"input_tokens": 10, "cache_read_input_tokens": context - 10,
                                  "output_tokens": output}}}


def user(content, origin=None, **extra):
    record = {"parentUuid": "p", "type": "user", "message": {"content": content}, **extra}
    if origin:
        record["origin"] = {"kind": origin}
    return record


def result(use, content):
    return user([{"type": "tool_result", "tool_use_id": use, "content": content}])


def attachment(**item):
    return {"parentUuid": "p", "type": "attachment", "attachment": item}


def boundary(trigger, pre, post):
    return {"parentUuid": "p", "type": "system", "subtype": "compact_boundary",
            "compactMetadata": {"trigger": trigger, "preTokens": pre, "postTokens": post}}


RECORDS = [
    {"type": "api-request-blob", "isSidechain": False},
    user("owner asks something", "human"),
    call("m1", 50_000, ("b", "Bash", {"command": "cd /x && TOKEN='hush word' git log --author=secretname"}),
         ("r", "Read", {"file_path": "/x/shot.PNG"}), ("a", "Agent", {"subagent_type": "scout"}),
         ("s", "mcp__tracker__get", {})),
    call("m1", 50_000),  # second content block of the same message
    result("b", "x" * 3000),
    result("r", [{"type": "image", "source": {"data": "AAAA"}}]),
    result("a", "y" * 2000),
    result("s", "z" * 1000),
    call("side", 900_000, isSidechain=True),
    call("m2", 65_100),  # 15,000 added over 3,000 + 9,000 + 2,000 + 1,000 characters
    user("<task-notification><tool-use-id>a</tool-use-id>" + "n" * 500 + "</task-notification>", "task-notification"),
    call("m3", 66_200),
    boundary("manual", 70_000, 8_000),
    attachment(type="invoked_skills", skills=[{"name": "old", "content": "q"}]),
    call("m4", 30_000),
    boundary("auto", 160_000, 12_000),
    user("This session is being continued", isCompactSummary=True),
    attachment(type="invoked_skills", skills=[{"name": "big", "content": "w" * (20_000 - len(CUT)) + CUT},
                                              {"name": "small", "content": "w" * 40}]),
    call("m5", 40_000),
    attachment(type="queued_command", commandMode="prompt", origin={"kind": "human"}, prompt="p" * 100),
    user("and another", "human"),
    call("m6", 42_100),
]


class ContextProfile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.path = self.write(self.dir / "t.jsonl", RECORDS)

    def write(self, path, records):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in records))
        return path

    def at(self, *args):
        return subprocess.run([sys.executable, str(AT), "context", *args], capture_output=True, text=True,
                              cwd=self.dir, env={**os.environ, "CLAUDE_CONFIG_DIR": str(self.dir / "config")})

    def test_segments_and_compactions(self):
        segs = context_profile.analyze(self.path)["segments"]
        self.assertEqual([(s["trigger"], s["pre"], s["post"]) for s in segs],
                         [(None, None, None), ("manual", 70_000, 8_000), ("auto", 160_000, 12_000)])
        self.assertEqual([(s["first"], s["max"], s["prompts"], s["notifications"], s["calls"]) for s in segs],
                         [(50_000, 66_200, 1, 1, 3), (30_000, 30_000, 0, 0, 1), (40_000, 42_100, 2, 0, 2)])

    def test_growth_by_source(self):
        first = context_profile.analyze(self.path)["segments"][0]["sources"]
        self.assertAlmostEqual(first["Bash"], 3000)
        self.assertAlmostEqual(first["Read"], 9000)
        self.assertAlmostEqual(first["mcp:tracker"], 1000)
        self.assertAlmostEqual(first["Agent:scout"], 2000 + 1000)  # its result, then its background notification
        last = context_profile.analyze(self.path)["segments"][2]["sources"]
        self.assertAlmostEqual(last["prompts"], 2000)
        extra = self.write(self.dir / "a.jsonl", [call("1", 1000), attachment(type="date", date="d"), call("2", 1600)])
        self.assertAlmostEqual(context_profile.analyze(extra)["sources"]["attachments"], 500)

    def test_commands_extensions_images(self):
        profile = context_profile.analyze(self.path)
        self.assertEqual(dict(profile["command_chars"]), {"git log": 3000})
        self.assertEqual(dict(profile["read_chars"]), {"png": 9000})
        self.assertEqual(profile["segments"][0]["images"], 1)
        for command, word in (("# note\nFOO=\"a b\" timeout 5 /usr/bin/pytest -q", "pytest"),
                              ("python3 -m unittest x", "python3 -m"), ("K=$(cat key) ./run.sh", "(other)"),
                              ("'od d' x", "(other)")):
            self.assertEqual(context_profile.command_word(command), word, command)

    def test_no_value_is_printed_as_the_command_word(self):
        unsafe = ("KEY=abcd/EfGh123", 'export KEY="x\nMIIabc/def+gh\ny"', 'export P="a;hunter2 b"',
                  'export PW="a;hunter2 x" && run', 'export PW="x; hunter2 y"; ls',
                  "MSG=$(cat <<'EOF'\nfix (see a) hunter2 more\nEOF\n) git log", 'P="a\\"b hunter2 x" ls',
                  "PW=correct\\ horse cmd", "PASS=`echo hunter2 | base64` run", "P=${X:-a hunter2} ls",
                  "P=(a hunter2) ls", "P=$'a\\' hunter2' ls", 'P="hunter2 x')
        for command in unsafe:
            word = context_profile.command_word(command)
            self.assertIn(word, ("(other)", "run", "ls"), command)
        for command, word in (("cd /x && ls -l", "ls"), ("set -e\ngit status", "git status"),
                              ('export A="b c"; A=$HOME/x pytest|tail', "pytest"), ("cat <<EOF\nhi\nEOF", "cat")):
            self.assertEqual(context_profile.command_word(command), word, command)

    def test_images_in_prompts_and_files_weigh_as_images(self):
        data = {"type": "base64", "media_type": "image/png", "data": "A" * 90_000}
        queued = attachment(type="queued_command", commandMode="prompt", origin={"kind": "human"},
                            prompt=[{"type": "text", "text": "p" * 1000}, {"type": "image", "source": data}])
        shot = attachment(type="file", filename="s.png", content={"type": "image", "file": {"base64": "A" * 90_000}})
        for item, label, chars in ((queued, "prompts", 10_000), (shot, "attachments", 9000)):
            path = self.write(self.dir / "i.jsonl", [call("1", 1000, ("b", "Bash", {"command": "ls"})), item,
                                                     result("b", "x" * chars), call("2", 1000 + 100 + 2 * chars)])
            sources = context_profile.analyze(path)["sources"]
            self.assertAlmostEqual(sources[label], chars)
            self.assertAlmostEqual(sources["Bash"], chars)

    def test_empty_skill_record_keeps_the_list(self):
        full = attachment(type="invoked_skills", skills=[{"name": "big", "content": CUT}])
        empty = attachment(type="invoked_skills", skills=[], skillsToReload=[], reloadTexts=[])
        records = [boundary("auto", 2, 1), full, empty, call("1", 1000)]
        self.assertEqual(context_profile.analyze(self.write(self.dir / "s.jsonl", records))["skills"],
                         [("big", len(CUT), True)])
        records.insert(3, boundary("auto", 2, 1))
        self.assertEqual(context_profile.analyze(self.write(self.dir / "s.jsonl", records))["skills"], [])

    def test_reattached_skills(self):
        self.assertEqual(context_profile.analyze(self.path)["skills"], [("big", 20_000, True), ("small", 40, False)])
        out = self.at("--transcript", str(self.path)).stdout
        self.assertRegex(out, r"20000  big  CUT at 20,000")
        self.assertNotRegex(out, r"small  CUT")

    def test_default_fits_25_lines(self):
        many = []
        for i in range(40):
            many += [call(f"c{i}", 1000, (f"t{i}", f"Tool{i}", {})), result(f"t{i}", "x" * 100),
                     call(f"d{i}", 2000), boundary("auto", 100, 10),
                     attachment(type="invoked_skills", skills=[{"name": f"k{n}", "content": "c"} for n in range(12)])]
        done = self.at("--transcript", str(self.write(self.dir / "many.jsonl", many)))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertLessEqual(len(done.stdout.splitlines()), 25)
        self.assertIn("compactions 40 (auto 40)", done.stdout)

        plain = self.at("--transcript", str(self.path)).stdout
        for expected in ("compactions 2 (auto 1, manual 1)", "owner prompts per segment (3): 1 0 2",
                         "first context after: median 35k", "%  Read"):
            self.assertIn(expected, plain)
        self.assertNotIn("git log", plain)
        full = self.at("--transcript", str(self.path), "--segments", "--detail").stdout
        self.assertEqual(len(re.findall(r"^ +\d (start|manual|auto) ", full, re.M)), 3)
        self.assertIn("git log", full)
        self.assertIn("png", full)
        for private in ("secretname", "hush", "owner asks", "shot"):
            self.assertNotIn(private, full)

    def test_transcript_discovery(self):
        project = self.dir / "config/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.dir.resolve()))
        old = self.write(project / f"{OLD}.jsonl", [call("1", 1000)])
        os.utime(old, (1, 1))
        self.write(project / "new-2.jsonl", [call("1", 2000)])
        self.assertIn("transcript: new-2.jsonl", self.at().stdout)
        self.assertIn(f"transcript: {OLD}.jsonl", self.at("--session", OLD).stdout)

    def test_no_transcript_exits_3(self):
        for args in ((), ("--transcript", str(self.dir / "none.jsonl")), ("--session", "none"), ("--session", "*")):
            done = self.at(*args)
            self.assertEqual((done.returncode, done.stdout, len(done.stderr.splitlines())), (3, "", 1), args)

    def test_line_over_1mb(self):
        path = self.write(self.dir / "big.jsonl",
                          [call("1", 1000, ("b", "Bash", {"command": "ls"})), result("b", "x" * 1_100_000),
                           call("2", 2000)])
        with path.open("a") as fh:
            fh.write(json.dumps({"type": "api-request-blob", "body": "x" * 1_100_000}) + "\n")
        with mock.patch.object(context_profile.json, "loads", wraps=json.loads) as loads:
            self.assertEqual(context_profile.analyze(path)["command_chars"]["ls"], 1_100_000)
        self.assertEqual(loads.call_count, 3)  # the request blob is skipped unparsed


if __name__ == "__main__":
    unittest.main()
