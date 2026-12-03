"""Public usage reports for a synthetic translation, reviewed before and after repair."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path

from test_task_report import AT, ROOT, TM, row, state, task

sys.path.insert(0, str(ROOT / "plugins/agents-core/lib"))
import task_run_evidence as evidence


def json_lines(path, *records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(record) + "\n" for record in records))


class TranslationUsage(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name)
        self.repo = home / "translation"
        self.repo.mkdir()
        self.env = dict(os.environ, HOME=str(home), CODEX_HOME=str(home / "codex"),
                        CLAUDE_CONFIG_DIR=str(home / "claude"), GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_NOSYSTEM="1")
        self.run_dir = self.repo / TM / "_runs/LOC-001"
        self.run_dir.mkdir(parents=True)
        todos = self.repo / TM / "_todos"
        todos.mkdir()
        (todos / "LOC-001-F_greeting.md").write_text(task("LOC-001", "in_progress"))
        self.translation = self.repo / "fr.txt"
        self.translation.write_text("")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("commit", "-qm", "base translation")
        base = self.git("rev-parse", "HEAD").strip()
        (self.run_dir / "state.md").write_text(state("LOC-001", base, row(1, "reviewing"), ""))

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Tester", "-c",
                                        "user.email=t@example.invalid", *args],
                                       cwd=self.repo, env=self.env, text=True)

    def cli(self, *args):
        return subprocess.run([str(AT), *args], cwd=self.repo, env=self.env,
                              text=True, capture_output=True, timeout=15)

    def dispatch(self, key, provider, role, stage, phase, translation=None, checkout=None, session=None):
        # The provider originates the session/response IDs; the real receipt writer assigns the dispatch ID.
        checkout = checkout or self.repo
        session = session or str(uuid.uuid4())
        response = uuid.uuid4().hex
        model = "opus" if provider == "claude" else "gpt-test"
        metadata = {"dispatch_cwd": str(checkout), "effective_model": model,
                    "effective_effort": "medium"}
        directory = self.run_dir / (f"phase-{phase}" if phase else "final") / "dispatches"

        def fake_provider():
            now = datetime.now(timezone.utc)
            if translation is not None:
                self.translation.write_text(translation)
            verdict = "PASS" if "{name}" in self.translation.read_text() else "FAIL"
            if provider == "claude":
                metadata.update(claude_session_id=session, cost_usd=0.25)
                project = re.sub(r"[^a-zA-Z0-9]", "-", str(checkout))
                path = Path(self.env["CLAUDE_CONFIG_DIR"]) / "projects" / project / f"{session}.jsonl"
                record = {"type": "assistant", "timestamp": now.isoformat(), "cwd": str(checkout),
                          "sessionId": session, "requestId": "req_" + response, "isSidechain": False,
                          "message": {"id": "msg_" + response, "role": "assistant", "model": model,
                                      "usage": {"input_tokens": 10, "cache_read_input_tokens": 2,
                                                "cache_creation_input_tokens": 3, "output_tokens": 4}}}
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("a") as stream:
                    stream.write((json.dumps(record) + "\n") * 2)
                return verdict, session
            metadata["codex_thread_id"] = session
            day = Path(self.env["CODEX_HOME"]) / "sessions" / now.strftime("%Y/%m/%d")
            json_lines(day / f"rollout-synthetic-{session}.jsonl",
                       {"type": "session_meta", "payload": {"id": session, "cwd": str(checkout),
                                                           "source": "exec", "thread_source": "user"}},
                       {"type": "token_usage_record", "timestamp": now.isoformat(),
                        "payload": {"response_id": response, "thread_id": session,
                                    "usage": {"input_tokens": 70, "cached_input_tokens": 65,
                                              "cache_write_input_tokens": 3, "output_tokens": 4}}})
            return verdict, None

        return evidence.dispatch(directory, key, fake_provider, role=role, provider=provider, stage=stage,
                                 phase=phase, model=model, effort="medium", metadata=lambda: metadata)[0]

    def test_matched_translation_repair_and_required_final_review(self):
        self.dispatch("translate", "codex", "implementer", "implementation", 1, "Salut !")
        self.assertEqual(self.dispatch("check", "codex", "reviewer", "spec", 1), "FAIL")
        self.dispatch("repair", "codex", "implementer", "implementation", 1, "Salut {name} !")
        self.assertEqual(self.dispatch("recheck", "codex", "reviewer", "spec", 1), "PASS")

        def interrupted():
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            evidence.dispatch(self.run_dir / "final/dispatches", "interrupted", interrupted,
                              role="reviewer", provider="claude", stage="final-1", phase=0)
        self.assertEqual(self.dispatch("final", "claude", "reviewer", "final-1", 0), "PASS")

        diagnostic = self.cli("doctor", "--usage", "LOC-001")
        self.assertEqual(diagnostic.returncode, 0, diagnostic.stderr)
        reports = self.repo / TM / "_reports"
        self.assertFalse(reports.exists())
        result = self.cli("task", "report", "--usage", "LOC-001")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = next(reports.glob("*-LOC-001.md")).read_text()
        for output in (report, diagnostic.stdout):
            self.assertIn("Codex phase review dispatches compared with recorded Codex implementer sessions: "
                          "0 shared, 2 distinct, 0 unknown.", output)
            self.assertIn("Claude final review dispatches compared with recorded Claude implementer sessions: "
                          "0 shared, 0 distinct, 2 unknown.", output)
            self.assertIn("6 (completed=5, reserved=1)", output)
            self.assertIn("Routing: implementer requested provider codex, observed provider codex", output)
            self.assertIn("Routing: reviewer requested provider claude, observed provider claude", output)
            self.assertIn("Routing: reviewer requested provider claude, observed provider unknown", output)
            self.assertIn("Observed Codex usage (implementer): responses 2, input 140 (cached subset 130)", output)
            self.assertIn("Observed Codex usage (reviewer): responses 2, input 140 (cached subset 130)", output)
            self.assertIn("Observed Claude usage (reviewer): responses 1, uncached input 10, "
                          "cache reads 2, cache writes 3, output 4", output)
            self.assertIn("1/2 recorded dispatches with identified responses", output)
            self.assertIn("coverage 1/6 dispatches", output)

    def metrics(self):
        diagnostic = self.cli("doctor", "--usage", "LOC-001")
        self.assertEqual(diagnostic.returncode, 0, diagnostic.stderr)
        report = self.cli("task", "report", "--usage", "LOC-001")
        self.assertEqual(report.returncode, 0, report.stderr)
        text = (self.repo / report.stdout.strip()).read_text()
        for line in diagnostic.stdout.splitlines():
            self.assertIn(line, text)
        return diagnostic.stdout

    def test_review_session_comparison_needs_linked_responses(self):
        session = str(uuid.uuid4())
        self.dispatch("write", "claude", "implementer", "implementation", 1, session=session)
        self.dispatch("edit", "claude", "implementer", "implementation", 1)
        self.dispatch("same", "claude", "reviewer", "spec", 1, session=session)
        self.dispatch("other", "claude", "reviewer", "quality", 1)
        self.assertIn("1 shared, 1 distinct, 0 unknown.", self.metrics())

        # Missing implementation evidence leaves any different session inconclusive.
        receipt = self.run_dir / "phase-1/dispatches" / (evidence.digest("edit") + ".json")
        event = json.loads(receipt.read_text())
        del event["claude_session_id"]
        receipt.write_text(json.dumps(event))
        self.assertIn("1 shared, 0 distinct, 1 unknown.", self.metrics())

    def test_only_exact_recorded_lane_can_read_removed_checkout(self):
        stage = self.run_dir / "phase-1/dispatches"
        lane = self.repo.with_name("translation-lane-LOC-001-p1")
        branch = "at-lane/LOC-001-p1"
        self.git("worktree", "add", "-qb", branch, str(lane))
        path = self.run_dir / "state.md"
        original = path.read_text()
        note = f"Note: lane phase 1: worktree {lane}, branch {branch}"
        path.write_text(f"{original}\n{note}\n")
        for provider in ("codex", "claude"):
            self.dispatch(provider, provider, "reviewer", "spec", 1, checkout=lane)
        self.assertEqual(self.metrics().count("1/1 recorded dispatches with identified responses"), 2)
        self.git("worktree", "remove", str(lane))
        self.git("branch", "-D", branch)
        for ledger, expected in (("", 0), (note + "-wrong", 0), (note, 2)):
            with self.subTest(ledger=ledger):
                path.write_text(f"{original}\n{ledger}\n")
                self.assertEqual(self.metrics().count("1/1 recorded dispatches with identified responses"), expected)
        for provider, variable in (("codex", "CODEX_HOME"), ("claude", "CLAUDE_CONFIG_DIR")):
            transcript = next(Path(self.env[variable]).rglob("*.jsonl"))
            original_log = transcript.read_text()
            rows = [json.loads(line) for line in original_log.splitlines()]
            if provider == "codex":
                rows[0]["payload"]["git"] = {"branch": "unrelated"}
            else:
                for record in rows:
                    record["gitBranch"] = "unrelated"
            json_lines(transcript, *rows)
            self.assertEqual(self.metrics().count("1/1 recorded dispatches with identified responses"), 1)
            transcript.write_text(original_log)
        for receipt in stage.glob("*.json"):
            event = json.loads(receipt.read_text())
            receipt.write_text(json.dumps({**event, "phase": 2}))
        self.assertEqual(self.metrics().count("0/1 recorded dispatches with identified responses"), 2)

    def test_final_coverage_missing_dispatch_id(self):
        self.dispatch("done", "claude", "reviewer", "final", 0)
        final = self.run_dir / "final/dispatches"
        receipt = json.loads(next(final.glob("*.json")).read_text())
        del receipt["id"]
        (final / "missing.json").write_text(json.dumps(receipt))
        text = self.metrics()
        line = next(line for line in text.splitlines() if line.startswith("Claude final review"))
        self.assertIn("total coverage unknown", line)
        self.assertNotIn("1/1", line)

    def test_usage_inputs_reject_links_and_mismatched_state(self):
        self.dispatch("done", "claude", "reviewer", "spec", 1)
        stage = self.run_dir / "phase-1"
        disposition = stage / "disposition-1.json"
        disposition.write_text('[{"status":"accepted"}]')
        outside = self.repo.parent / "moved"
        state_path = self.run_dir / "state.md"
        paths = (state_path, next((stage / "dispatches").iterdir()), disposition, stage / "dispatches",
                 stage, self.run_dir, self.run_dir.parent, self.run_dir.parent.parent, self.repo / "docs")
        for path in paths:
            with self.subTest(path=path):
                path.rename(outside)
                path.symlink_to(outside)
                try:
                    for command in (("doctor", "--usage"), ("task", "report", "--usage")):
                        self.assertEqual(self.cli(*command, "LOC-001").returncode, 2, command)
                finally:
                    path.unlink()
                    outside.rename(path)
        for path in (state_path, next((stage / "dispatches").iterdir()), disposition):
            with self.subTest(fifo=path):
                path.rename(outside)
                os.mkfifo(path)
                try:
                    for command in (("doctor", "--usage"), ("task", "report", "--usage")):
                        self.assertEqual(self.cli(*command, "LOC-001").returncode, 2)
                finally:
                    path.unlink()
                    outside.rename(path)
        state_path.write_text(state_path.read_text().replace("task: LOC-001", "task: LOC-002"))
        for command in (("doctor", "--usage"), ("task", "report", "--usage")):
            self.assertEqual(self.cli(*command, "LOC-001").returncode, 2)

    def test_doctor_only_reads_the_requested_task(self):
        (self.run_dir / "phase-1/dispatches").mkdir(parents=True)
        (self.run_dir / "phase-1/dispatches/broken.json").write_text("{")
        self.assertEqual(self.cli("doctor", "--usage", "LOC-001").returncode, 2)
        self.assertEqual(self.cli("doctor", "--usage", "../LOC-001").returncode, 2)
        self.assertEqual(self.cli("doctor", "--usage", "LOC-002").returncode, 2)
        self.assertEqual(self.cli("doctor", "--drift", "--usage", "LOC-001").returncode, 2)
        self.assertEqual(self.cli("doctor", "--drift").returncode, 0)
        plain = self.cli("doctor")
        self.assertIn("at doctor:", plain.stdout)
        self.assertNotIn("Traceback", plain.stderr)
        self.assertFalse((self.repo / TM / "_reports").exists())


if __name__ == "__main__":
    unittest.main()
