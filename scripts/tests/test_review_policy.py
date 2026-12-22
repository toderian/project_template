"""Cross-checkout resolution, reviewed input binding, archive handoff and atomic push limits."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

LIB = Path(__file__).resolve().parents[2] / "plugins/agents-core/lib"
sys.path.insert(0, str(LIB))
import peer
import review_policy as policy
import task_objective
import task_report


class ReviewPolicy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.hub, self.code = [self.root / name for name in ("hub", "code")]
        for repo in (self.hub, self.code):
            repo.mkdir()
            self.git(repo, "init", "-qb", "main")
            self.git(repo, "config", "user.name", "test")
            self.git(repo, "config", "user.email", "test@local")
            self.git(repo, "commit", "-q", "--allow-empty", "-m", "base")
        self.task = self.hub / "docs/tasks_manager/_todos/X-001-F_example.md"
        self.task.parent.mkdir(parents=True)
        self.task.write_text("# Example\n### Acceptance criteria\n- [ ] Works.\n\n## Completion summary\nDone.\n")
        self.run = self.hub / "docs/tasks_manager/_runs/X-001"
        self.run.mkdir(parents=True)
        self.pass_report = self.run / "final-review-peer.md"
        self.pass_report.write_text("Peer: codex (model test), role reviewer\n## Status: DONE\n## Verdict: PASS\n")
        self.which = patch("peer.shutil.which", return_value="/fake/bin")
        self.which.start()
        self.addCleanup(self.which.stop)

    def git(self, repo, *argv):
        return subprocess.check_output(["git", "-C", str(repo), *argv], text=True).strip()

    def install(self, repo, gates, sensitive=None):
        target = repo / policy.POLICY
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps({"version": 1, "gates": gates, "sensitive": sensitive or []}))
        self.git(repo, "add", policy.POLICY)
        self.git(repo, "commit", "-qm", "owner policy")
        return self.git(repo, "rev-parse", "HEAD")

    def test_native_repair_and_successor_plan_share_finite_allowance_without_task_ledger(self):
        repo = self.code
        at = str(LIB.parent / "bin/at")
        def objective(*args):
            return subprocess.run([at, "task", "objective", *args], cwd=repo, capture_output=True, text=True)
        plans = repo / "docs/_plans"
        plans.mkdir(parents=True)
        for slug in ("original", "successor"):
            (plans / (slug + ".md")).write_text("# An existing standalone plan\n")
        self.assertNotEqual(objective("status", "../non-plan").returncode, 0)
        rev = self.install(repo, {"final": {"fix_cap": 1}})
        gate = ["--gate", "final", "--from", "codex", "--code-rev", rev, "--hub-rev", rev, "--limit", "3"]
        def reserve(slug, key):
            return objective("reserve", slug, "--key", key, *gate)
        self.assertEqual(reserve("original", "a").returncode, 0)
        self.assertEqual(reserve("original", "a").returncode, 4)
        self.assertEqual(reserve("original", "b").returncode, 4)
        self.assertEqual(objective("link", "successor", "original", "--reason", "same acceptance").returncode, 0)
        self.assertEqual(reserve("successor", "b").returncode, 4)
        report = plans / "_runs/original/fix.md"
        report.write_text("## Status: DONE\nWorker corrected the fixture.\n")
        self.assertEqual(objective("finish", "successor", "--gate", "final", "--key", "a",
                                   "--report", str(report)).returncode, 0)
        self.assertEqual(reserve("successor", "a").returncode, 3)
        self.assertEqual(reserve("successor", "b").returncode, 1)
        self.assertEqual(objective("extend", "successor", "--gate", "final", "--extra", "1",
                                   "--reason", "confirmed new consumer", "--authorized-by", "owner").returncode, 0)
        self.assertEqual(reserve("successor", "b").returncode, 0)
        self.assertFalse((repo / "docs/tasks_manager").exists())

    def test_strict_hub_with_sensitive_sibling_and_consent(self):
        self.install(self.hub, {"phase": {"fix_cap": 2, "providers": ["codex"]}})
        rev = self.install(self.code, {"phase": {"fix_cap": 1}}, [
            {"path": "src/auth/*", "gates": {"phase": {"perspectives": ["security"]}}}])
        def resolve(caller, path):
            return policy.resolve(self.code, self.hub, code_rev=rev, gate="phase", caller=caller, paths=[path])
        self.assertTrue(resolve("claude", "docs/note")["blockers"])
        self.git(self.code, "config", "agents.peers", "codex")
        doc = resolve("claude", "docs/note")
        self.assertEqual((doc["perspectives"], doc["fix_cap"], doc["blockers"]), ([], 1, []))
        self.assertTrue(resolve("codex", "src/auth/key")["blockers"])
        self.assertEqual(resolve("claude", "src/auth/key")["perspectives"], ["security"])
        (self.code / policy.POLICY).write_text('{"version":1,"gates":{}}')
        self.assertEqual(resolve("claude", "src/auth/key")["perspectives"], ["security"])
        self.assertEqual(policy.resolve(self.hub, gate="phase", caller="claude")["fix_cap"], 2)
        self.git(self.code, "commit", "-qam", "changed policy")
        self.assertIn("changed after", resolve("claude", "docs/note")["blockers"][0])

    def test_report_tamper_inputs_and_independent_blind_requirement(self):
        self.install(self.hub, {"final": {"perspectives": ["quality"], "providers": ["codex"]},
                                "closeout": {"perspectives": ["quality", "blind"]}})
        self.git(self.code, "config", "agents.peers", "codex")
        decision = policy.resolve(self.code, self.hub, caller="claude")
        closeout = policy.resolve(self.code, self.hub, caller="claude", gate="closeout")
        before = policy.coverage(decision, self.task)
        policy.record(decision, self.run, "quality", "codex", self.pass_report, self.task, before=before)
        self.assertEqual(policy.missing(decision, self.run, self.task), [])
        self.assertEqual(policy.missing(closeout, self.run, self.task), ["blind"])
        self.task.write_text(self.task.read_text().replace("[ ]", "[x]"))
        self.assertEqual(policy.coverage(decision, self.task), before)
        (self.code / "extra").write_text("new input")
        with self.assertRaisesRegex(policy.PolicyError, "changed during dispatch"):
            policy.record(decision, self.run, "quality", "codex", self.pass_report, self.task, before=before)
        (self.code / "extra").unlink()
        with self.assertRaisesRegex(policy.PolicyError, "separate fresh"):
            policy.record(closeout, self.run, "blind", "codex", self.pass_report, self.task, blind=True)
        self.pass_report.write_text("## Status: DONE\n## Verdict: FAIL\n## Verdict: PASS\n")
        self.assertFalse(policy.passed(self.pass_report))
        self.assertEqual(policy.missing(decision, self.run, self.task), ["quality", "provider:codex"])

    def test_fail_at_cap_stamp_credits_the_peer_provider_once_its_followups_are_in_the_task(self):
        self.install(self.hub, {"final": {"perspectives": ["quality"], "providers": ["codex"]}})
        self.git(self.code, "config", "agents.peers", "codex")
        decision = policy.resolve(self.code, self.hub, caller="claude")
        self.assertEqual(policy.missing(decision, self.run, self.task), ["quality", "provider:codex"])
        stamp = self.code / ".git/agents/peer-reviewed" / self.git(self.code, "rev-parse", "HEAD")
        stamp.parent.mkdir(parents=True)
        stamp.write_text("2026-12-15T19:00:00Z FAIL-AT-CAP follow-ups: X-002, I-7\n")
        # a follow-up the task file does not name credits nothing
        self.task.write_text(self.task.read_text() + "Follow-up: X-002 holds peer-g5-r3 C.\n")
        self.assertEqual(policy.missing(decision, self.run, self.task), ["quality", "provider:codex"])
        self.task.write_text(self.task.read_text() + "Follow-up: I-7.\n")
        # the provider is credited, never the perspective: the caller's own review still needs its PASS
        self.assertEqual(policy.missing(decision, self.run, self.task), ["quality"])
        # a stamp on another commit credits nothing
        self.git(self.code, "commit", "-q", "--allow-empty", "-m", "later")
        self.assertEqual(policy.missing(decision, self.run, self.task), ["quality", "provider:codex"])
        stamp.write_text("2026-12-15T19:00:00Z\n")  # a plain PASS stamp is not a cap
        self.assertEqual(policy.cap_credit(decision, self.task.read_text()), set())

    def test_strict_native_perspectives_cannot_be_filled_by_one_combined_reviewer(self):
        self.install(self.code, {"final": {"perspectives": ["spec", "quality"], "providers": ["codex"],
                                            "separate_native": True}})
        self.git(self.code, "config", "agents.peers", "codex")
        decision = policy.resolve(self.code, self.hub, caller="claude")
        policy.record(decision, self.run, "quality", "codex", self.pass_report, self.task)
        self.assertEqual(policy.missing(decision, self.run, self.task), ["quality", "spec"])
        for stage in ("spec", "quality"):
            native = self.run / (stage + ".md")
            native.write_text("## Status: DONE\n## Verdict: PASS\n")
            policy.record(decision, self.run, stage, "claude", native, self.task, dedicated=True)
        self.assertEqual(policy.missing(decision, self.run, self.task), [])

    def test_standalone_plan_checkoff_preserves_evidence_but_editing_its_goal_reopens_it(self):
        plan = self.hub / "docs/_plans/standalone.md"
        plan.parent.mkdir(parents=True)
        plan.write_text("# Plan\n\n## Acceptance criteria\n- [ ] Seven words.\n")
        decision = policy.resolve(self.hub, caller="codex")
        before = policy.coverage(decision, plan)
        plan.write_text(plan.read_text().replace("[ ]", "[x]") + "\n## Completion summary\nVerified.\n")
        self.assertEqual(policy.coverage(decision, plan), before)
        plan.write_text(plan.read_text().replace("Seven", "Eight"))
        self.assertNotEqual(policy.coverage(decision, plan), before)

    def test_parallel_dispatch_report_counts_each_id_once_and_preserves_privacy(self):
        d = self.run / "phase-1/dispatches"
        d.mkdir(parents=True)
        event = dict(id="r1", role="reviewer", status="completed", started="2026-01-01T10:00:00+00:00",
                     finished="2026-01-01T10:01:00+00:00", elapsed_seconds=60, reply="private")
        for marker in ("copy1", "copy2"):
            (d / (marker + ".json")).write_text(json.dumps(event))
        (d / "third.json").write_text(json.dumps(dict(event, id="r2")))
        summary = "\n".join(task_report.activity(self.run))
        self.assertIn("Dispatches: 2", summary)
        self.assertIn("60.0s.", summary)
        self.assertIn("120.0s over 2/2", summary)
        self.assertIn("unknown; coverage 0/2", summary)
        self.assertNotIn("private", summary)

    def test_option_like_revisions_cannot_write_a_file(self):
        victim = self.root / "victim"; victim.write_text("keep\n"); opt = f"--output={victim}"
        for call in (lambda: policy.changed_paths(self.code, opt), lambda: policy.changed_paths(self.code, "HEAD", opt),
                     lambda: policy.policy_blob(self.code, opt), lambda: policy.file_content(self.code, "x", opt)):
            try:
                call()
            except policy.PolicyError:
                pass
            self.assertEqual(victim.read_text(), "keep\n")
        import task_objective
        for flag in ("--code-rev", "--hub-rev"):
            argv = ["reserve", "AB-1", "--gate", "phase-1", "--key", "k1", "--from", "claude", "--path", "f",
                    "--code-rev=HEAD", "--hub-rev=HEAD"]
            argv = [a for a in argv if not a.startswith(flag)] + [f"{flag}={opt}"]
            with patch("sys.stderr"):
                try:
                    task_objective.main(argv, self.code)
                except Exception:
                    pass
            self.assertEqual(victim.read_text(), "keep\n", flag)

    def test_project_push_gate_reserves_and_checks_same_range_and_destination(self):
        self.install(self.code, {"push": {"fix_cap": 0, "providers": ["codex"], "perspectives": ["quality"]}})
        self.git(self.code, "checkout", "-qb", "feature")
        (self.code / "change").write_text("one")
        self.git(self.code, "add", "change")
        self.git(self.code, "commit", "-qm", "change")
        command = ["run", "--from", "claude", "--role", "reviewer", "--gate", "push",
                   "--brief", str(self.task), "--out", str(self.code / "docs/_plans/_runs/reply")]
        hook = LIB.parent / "hooks/block-dangerous-git.sh"
        def push(refspec, remote="origin", cwd=None):
            command = f"git push {remote} {refspec}"
            return subprocess.run([hook], input=json.dumps({"tool_input": {"command": command}, "cwd": str(cwd or self.code)}),
                                  capture_output=True, text=True)
        for manifest in ("hooks.json", "hooks.codex.json"):
            self.assertIn("block-dangerous-git.sh", (hook.parent / manifest).read_text())
        self.assertIn("missing passing project push review", push("feature").stderr)
        (self.code / "nested").mkdir()
        self.assertEqual(push("feature", cwd=self.code / "nested").returncode, 2)
        with patch.object(peer.task_run.Harness, "run", return_value=("## Status: DONE\n## Verdict: PASS", None)) as run:
            self.assertEqual(peer.main(command, self.code, LIB.parent), peer.UNAVAILABLE)
            run.assert_not_called()
            self.git(self.code, "config", "agents.peers", "codex")
            self.assertEqual(peer.main(command, self.code, LIB.parent), 0)
            self.assertIn("quality", run.call_args.args[1])
            self.assertIn("committed range", run.call_args.args[1])
            self.assertEqual(peer.main(command, self.code, LIB.parent), peer.CAPPED)
            self.assertEqual(run.call_count, 1)
        self.assertEqual(push("feature").returncode, 0)
        self.assertEqual(push("feature:other").returncode, 2)
        self.assertEqual(push("feature", "other").returncode, 2)
        (self.code / "change").write_text("two")
        self.git(self.code, "commit", "-qam", "late")
        self.assertEqual(push("feature").returncode, 2)

    def test_project_push_failure_and_unsupported_requirement_do_not_stamp(self):
        import push_policy
        self.install(self.code, {"push": {"providers": ["codex"]}})
        self.git(self.code, "config", "agents.peers", "codex")
        self.git(self.code, "checkout", "-qb", "feature")
        cmd = ["run", "--from", "claude", "--role", "reviewer", "--gate", "push",
               "--brief", str(self.task), "--out", str(self.code / "docs/_plans/_runs/reply")]
        with patch.object(peer.task_run.Harness, "run", return_value=("## Status: DONE\n## Verdict: FAIL", None)):
            self.assertEqual(peer.main(cmd, self.code, LIB.parent), 0)
        with self.assertRaisesRegex(policy.PolicyError, "missing passing"):
            push_policy.admit(self.code, "HEAD", "feature", "origin")
        cap = ["cap", "--from", "claude", "--report", str(self.code / "docs/_plans/_runs/reply"), "--followup", "AB-9"]
        self.assertEqual(peer.main(cap, self.code, LIB.parent), peer.CAPPED)  # the gate still has runs left
        with patch.object(peer.task_run.Harness, "run", return_value=("## Status: DONE\n## Verdict: FAIL", None)):
            for _ in range(policy.GATES["push"]):
                self.assertEqual(peer.main(cmd + ["--rerun"], self.code, LIB.parent), 0)
        with self.assertRaisesRegex(policy.PolicyError, "missing passing"):
            push_policy.admit(self.code, "HEAD", "feature", "origin")
        self.assertEqual(peer.main(cap, self.code, LIB.parent), 0)  # FAIL-AT-CAP: runs spent, follow-ups named
        push_policy.admit(self.code, "HEAD", "feature", "origin")
        self.git(self.code, "checkout", "main")
        self.install(self.code, {"push": {"perspectives": ["blind"]}})
        with self.assertRaisesRegex(policy.PolicyError, "final/closeout"):
            push_policy.admit(self.code, "HEAD", "feature", "origin")

    def test_atomic_push_cap_detached_and_crashed_dispatch(self):
        args = argparse.Namespace(target=None, new_gate=None)
        with peer.push_reservation(self.code, args) as saved:
            self.assertEqual(saved(None), 2)
            with self.assertRaisesRegex(peer.GateError, "in progress"):
                with peer.push_reservation(self.code, args):
                    self.fail("overlapping owner")
        script = ("import os,sys; from pathlib import Path; from types import SimpleNamespace; import peer; "
                  "gate=peer.push_reservation(Path(sys.argv[1]),SimpleNamespace(target=None,new_gate=None)); "
                  "gate.__enter__(); os._exit(17)")
        proc = subprocess.run([sys.executable, "-c", script, str(self.code)], env={**os.environ, "PYTHONPATH": str(LIB)})
        self.assertEqual(proc.returncode, 17)
        self.git(self.code, "checkout", "-q", "--detach")
        with self.assertRaisesRegex(peer.GateError, "detached HEAD"):
            with peer.push_reservation(self.code, args):
                self.fail()
        args.target = "main"
        with peer.push_reservation(self.code, args):
            pass  # a dispatch that saves no reply, like the crashed one above, uses no run
        for left in (1, 0):
            with peer.push_reservation(self.code, args) as saved:
                self.assertEqual(saved(None), left)
        with self.assertRaisesRegex(peer.GateError, "already had 3"):
            with peer.push_reservation(self.code, args):
                self.fail()

    def test_two_declared_siblings_keep_distinct_baselines_receipts_and_commits(self):
        other = self.hub.parent / "other"
        other.mkdir()
        self.git(other, "init", "-qb", "main")
        self.git(other, "config", "user.name", "test")
        self.git(other, "config", "user.email", "test@local")
        self.git(other, "commit", "-qm", "other base", "--allow-empty")
        (self.hub / ".local").mkdir()
        (self.hub / ".local/repos.map").write_text(f"first: {self.code}\nsecond: {other}\n")
        (self.hub / ".gitignore").write_text(".local/\n")
        self.task.write_text("| Field | Value |\n|---|---|\n| Repos | first, second |\n" + self.task.read_text())
        self.git(self.hub, "add", ".gitignore", str(self.task))
        self.git(self.hub, "commit", "-qm", "task")
        hub_base = self.git(self.hub, "rev-parse", "HEAD")
        receipts, commits = [], []
        for repo in [self.code, other]:
            start = self.install(repo, {"final": {"perspectives": ["quality"]}})
            (repo / "guide").write_text("guide")
            self.git(repo, "add", "guide"); self.git(repo, "commit", "-qm", "docs: X-001 guide")
            commits.append(self.git(repo, "rev-parse", "--short", "HEAD"))
            report = self.run / (repo.name + "-quality.md")
            report.write_text("## Status: DONE\n## Verdict: PASS\n")
            d = policy.resolve(repo, self.hub, code_rev=start, hub_rev=hub_base, caller="claude")
            policy.record(d, self.run, "quality", "claude", report, self.task)
            receipts.append((repo, start, d))
        state = self.run / "state.md"
        state.write_text(f"---\ntask: X-001\nruntime: claude\nbase_rev: {hub_base}\n---\n" + "".join(
            f"| {n} | committed | 1 | PASS | PASS | n/a | 0 | {sha} | worker |\n" for n, sha in enumerate(commits, 1)))
        task_report.archive_evidence(self.hub, "X-001")
        for (repo, start, d), sha, slug in zip(receipts, commits, ("first", "second")):
            self.assertIn(f"Review base: {slug} {start}", self.task.read_text())
            self.assertIn(f"Commit: {slug} {sha}", self.task.read_text())
            self.assertEqual(policy.archive_missing(self.hub, self.task.read_text(), d), [])
        (other / "guide").write_text("changed")
        self.assertEqual(policy.archive_missing(self.hub, self.task.read_text(), receipts[1][2]), ["quality"])
        self.assertEqual(policy.archive_missing(self.hub, self.task.read_text(), receipts[0][2]), [])

    def test_archive_survives_move_and_rejects_late_code(self):
        base = self.install(self.code, {"final": {"perspectives": ["quality"]},
                                        "closeout": {"perspectives": ["quality"]}})
        hub_base = self.git(self.hub, "rev-parse", "HEAD")
        (self.code / "lib").write_text("first")
        self.git(self.code, "add", "lib")
        self.git(self.code, "commit", "-qm", "feat: X-001 first")
        phase = self.git(self.code, "rev-parse", "--short", "HEAD")
        (self.code / "lib").write_text("repair")
        self.git(self.code, "commit", "-qam", "fix: X-001 review repair")
        fix = self.git(self.code, "rev-parse", "HEAD")
        (self.run / "state.md").write_text(f"---\ntask: X-001\nruntime: claude\nbase_rev: {hub_base}\nhub_policy_rev: {hub_base}\n"
            f"code_repo: {self.code}\ncode_policy_rev: {base}\n---\n| 1 | committed | 1 | PASS | PASS | n/a | 0 | {phase} | worker |\n")
        decision = policy.resolve(self.code, self.hub, caller="claude", code_rev=base, hub_rev=hub_base)
        policy.record(decision, self.run, "quality", "codex", self.pass_report, self.task)
        task_report.archive_evidence(self.hub, "X-001")
        live = task_report.build(self.hub, "X-001", None)[1]
        import shutil
        shutil.rmtree(self.run)
        dest = self.task.parent.parent / "_todos_archived" / self.task.name
        dest.parent.mkdir()
        self.task.rename(dest)
        self.git(self.hub, "add", ".")
        self.git(self.hub, "commit", "-qm", "archive")
        archived = task_report.build(self.hub, "X-001", None)[1]
        for report in (live, archived):
            self.assertIn(f"code@{phase}", report)
            self.assertIn(f"code@{fix}", report)
        heads = {str(self.code): "HEAD", str(self.hub): "HEAD"}
        self.assertEqual(policy.archive_missing(self.hub, dest.read_text(), decision, heads=heads), [])
        (self.code / "lib").write_text("late")
        self.git(self.code, "commit", "-qam", "late alteration")
        self.assertEqual(policy.archive_missing(self.hub, dest.read_text(), decision, heads=heads), ["quality"])


class ConvergingReview(unittest.TestCase):
    """Origin tags, the blocking set, supervisor extensions, peerRequired modes and the self-peer (plan W2/W3)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        subprocess.run(["git", "init", "-qb", "main", str(self.repo)], check=True)
        which = patch("peer.shutil.which", return_value="/fake/bin")
        which.start()
        self.addCleanup(which.stop)

    def config(self, key, value=None):
        args = [key, value] if value is not None else ["--unset-all", key]
        subprocess.run(["git", "-C", str(self.repo), "config", *args], check=False)

    def test_origin_tag_keeps_ids_and_only_a_diff_critical_fails_a_pass(self):
        import task_run
        tagged = "1. [C] (adjacent) src/a.py:3 — racy\n2. [C] (pre-existing) src/b.py:1 — old\n3. [I] (diff) src/c.py:2 — name"
        self.assertEqual([task_run.origin(t) for _, t in task_run.findings(tagged)], ["adjacent", "pre-existing", "diff"])
        self.assertEqual(task_run.origin("src/a.py:3 — racy"), "diff")  # untagged fails safe
        self.assertEqual(task_run.finding_id("(adjacent) src/a.py:3 — racy"), task_run.finding_id("src/a.py:9 — racy"))
        self.assertEqual(task_run.origin("{F-0123456789ab} (adjacent) x"), "adjacent")
        head = "## Status: DONE\n## Verdict: PASS\n## Findings: 1 (C:1 I:0 M:0)\n"
        self.assertTrue(policy.passed_text(head + "1. [C] (adjacent) src/a.py:3 — racy"))
        self.assertTrue(policy.passed_text(head + "1. [C] (pre-existing) src/a.py:3 — racy"))
        self.assertFalse(policy.passed_text(head + "1. [C] (diff) src/a.py:3 — racy"))
        self.assertFalse(policy.passed_text(head + "1. [C] src/a.py:3 — racy"))

    def test_blocking_set_follow_ups_and_a_fail_without_a_blocking_line(self):
        import task_run
        result = lambda verdict, *items: {"verdict": verdict, "findings": list(items)}
        clean = {"both": result("PASS", ("C", "(adjacent) src/a.py:1 — racy"), ("I", "src/b.py:2 — name"))}
        self.assertTrue(task_run.verdicts_pass(clean))
        self.assertEqual([t for _, t, _ in task_run.followup_findings(clean)], ["(adjacent) src/a.py:1 — racy", "src/b.py:2 — name"])
        self.assertFalse(task_run.verdicts_pass({"both": result("PASS", ("C", "src/a.py:1 — racy"))}))
        unmet = {"spec": result("FAIL", ("I", "unmet criterion: no error"), ("M", "typo"))}
        self.assertEqual([t for _, t, _ in task_run.blocking_findings(unmet)], ["unmet criterion: no error"])
        self.assertEqual([t for _, t, _ in task_run.followup_findings(unmet)], ["typo"])
        odd = task_run.blocking_findings({"quality": result("FAIL", ("I", "(adjacent) src/a.py:1 — slow"))})
        self.assertEqual(odd, [("I", "(adjacent) src/a.py:1 — slow", "quality")])  # the FAIL verdict wins

    def run_objective(self, *argv):
        import contextlib, io, task_objective
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = task_objective.main(list(argv), self.repo)
        return code, out.getvalue()

    def test_supervisor_extension_needs_level_convergence_and_room_under_the_ceiling(self):
        import task_objective
        note = lambda wave, count: task_objective.note_blocking(self.repo, "X-001", "phase-1", 3, wave, count, 5)
        note(0, 4)
        note(1, 4)
        extend = lambda extra, by, why: self.run_objective("extend", "X-001", "--gate", "phase-1", "--extra", str(extra),
                                                           "--authorized-by", by, "--reason", why)
        with patch("grants.level", return_value="decide"):
            self.assertEqual(extend(1, "supervisor:hub", "a")[0], 1, "a stalled set is the owner's call")
            note(1, 2)
            note(1, 2)  # a resumed review of the same wave replaces its entry
            self.assertEqual(task_objective.blocking_history(self.repo, "X-001", "phase-1"), [4, 2])
            code, out = extend(1, "supervisor:hub", "a")
            self.assertEqual(code, 0, out)
            self.assertIn("Decision: phase-1 extended by 1 repair(s) by supervisor:hub — blocking 4→2; ceiling 5", out)
            self.assertEqual(extend(1, "supervisor:hub", "a")[0], 0)  # repeating the same call is a no-op
            code, out = extend(2, "supervisor:hub", "b")
            self.assertEqual(code, 1)
            self.assertIn("past its repair ceiling 5", out)
            self.assertEqual(extend(2, "owner", "b")[0], 0, "the ceiling binds a supervisor, not the owner")
        with patch("grants.level", return_value="strict"):
            self.assertIn("needs level decide", extend(1, "supervisor:hub", "c")[1])
        self.assertEqual(task_objective.allowance(self.repo, "X-001", "phase-1", 3)[0], 6)

    def test_a_cap_park_is_decide_only_while_a_supervisor_extension_is_open(self):
        import types, task_objective, task_run
        runner = types.SimpleNamespace(objective_repo=self.repo, task=types.SimpleNamespace(taskid="X-001"),
                                       extension_hint=lambda *a: "hint")
        ask = lambda: task_run.Runner.cap_question(runner, "phase-1", 3, {"repair_ceiling": 5})
        task_objective.note_blocking(self.repo, "X-001", "phase-1", 3, 0, 4, 5)
        task_objective.note_blocking(self.repo, "X-001", "phase-1", 3, 1, 2, 5)
        self.assertEqual(ask(), ("phase-1 at its repair cap; hint", "decide"))
        task_objective.note_blocking(self.repo, "X-001", "phase-1", 3, 2, 2, 5)
        self.assertEqual(ask()[1], "decide")  # the minimum was new within the last two rounds
        task_objective.note_blocking(self.repo, "X-001", "phase-1", 3, 3, 2, 5)
        self.assertEqual(ask()[1], "owner-only")  # stalled

    def test_peer_required_is_read_as_a_string_and_unset_warns_only_where_a_peer_is_listed(self):
        self.assertEqual(peer.mode(self.repo), "off")
        self.config(peer.CONFIG_KEY, "claude")
        self.assertEqual(peer.mode(self.repo), "warn")
        for value, expected in (("true", "block"), ("1", "block"), ("warn", "warn"), ("WARN", "warn"),
                                ("false", "off"), ("0", "off"), ("treu", "block")):
            self.config(peer.REQUIRED_KEY, value)
            self.assertEqual((value, peer.mode(self.repo)), (value, expected))
            self.assertEqual(peer.required(self.repo), expected == "block")

    def test_self_peer_satisfies_only_the_generic_peer_provider(self):
        import push_policy
        self.config(peer.CONFIG_KEY, "claude")
        self.assertIsNone(peer.pick(self.repo, "claude")[0])
        self.assertEqual(peer.pick(self.repo, "claude", allow_self=True)[0][0], "claude")
        rec = {"peer": True, "provider": "claude"}
        self.assertEqual(policy.credited(rec, {"caller": "claude", "selected_peer": "claude"}), {"peer"})
        self.assertEqual(policy.credited(rec, {"caller": "claude", "selected_peer": "codex"}), set())
        self.assertEqual(policy.credited({"peer": True, "provider": "codex"}, {"caller": "claude"}), {"peer", "codex"})
        gate = {"remote": "origin", "target": "feature", "base": "b", "content": "c", "fingerprint": "f",
                "perspectives": [], "providers": ["peer"], "mandatory": True}
        path = push_policy.receipt_path(self.repo, gate)
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"verdict": "PASS", "provider": "claude", "caller": "claude", "perspectives": []}))
        self.assertTrue(push_policy.receipt_valid(self.repo, gate))
        self.assertFalse(push_policy.receipt_valid(self.repo, dict(gate, providers=["claude"])))
        self.config(peer.CONFIG_KEY, "claude codex")
        self.assertFalse(push_policy.receipt_valid(self.repo, gate), "with another CLI listed, a self review is not a peer")


class PeerOut(unittest.TestCase):
    def test_out_is_confined_to_run_folders_of_the_checkout_and_the_hub(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw).resolve()
            hub, code, guard, away = tmp / "hub", tmp / "code", tmp / "guard", tmp / "away"
            for d in (hub, code, guard, away):
                d.mkdir()
            for d in (hub, code):
                subprocess.run(["git", "-C", str(d), "init", "-q"], check=True)
            (hub / "docs/tasks_manager/_runs/T-1").mkdir(parents=True); (hub / "docs/_plans/_runs").mkdir(parents=True)
            (guard / "sess").write_text("m"); (hub / "brief.md").write_text("b")
            (hub / "docs/tasks_manager/_runs/T-1/brief.md").write_text("b")
            (hub / "docs/tasks_manager/_runs/T-1/state.md").write_text("---\ntask: T-1\n---\n")
            (hub / "docs/tasks_manager/_runs/T-1/old-reply.md").write_text("Peer: codex (model x), role reviewer\n\nold\n")
            (hub / "docs/tasks_manager/_runs/T-1/link").symlink_to(guard)
            (hub / "docs/tasks_manager/_runs/T-1/mlink").symlink_to(guard / "sess")
            brief = str(hub / "docs/tasks_manager/_runs/T-1/brief.md")
            with patch.dict(os.environ, {"AGENTS_RUN_GUARD_DIR": str(guard)}):
                for ok in (code / "docs/tasks_manager/_runs/T-1/r.md", hub / "docs/_plans/_runs/x/r.md", hub / "docs/tasks_manager/_runs/T-1/r.md",
                           hub / "docs/tasks_manager/_runs/T-1/old-reply.md"):
                    self.assertEqual(peer.out_refusal(str(ok), code, brief, None), "", ok)
                for bad in (guard / "sess", guard / "other", hub / "docs/tasks_manager/_runs/T-1/link/sess",
                            hub / "docs/tasks_manager/_runs/T-1/link/new", hub / "docs/tasks_manager/_runs/T-1/mlink",
                            hub / ".git/hooks/pre-push", hub / "docs/tasks_manager/_runs/.git/x", Path.home() / ".bashrc",
                            hub / "r.md", away / "docs/tasks_manager/_runs/r.md", Path(tempfile.gettempdir()) / "r.md"):
                    self.assertIn("--out must name a file under", peer.out_refusal(str(bad), code, brief, None), bad)
                self.assertIn("--out must", peer.out_refusal(str(hub / "docs/tasks_manager/_runs/T-1/r.md"), code), "hub unknown without a brief there")
                # a brief outside the hub's run folders does not make that repo a root
                self.assertIn("--out must", peer.out_refusal(str(hub / "docs/tasks_manager/_runs/T-1/r.md"), code, str(hub / "brief.md")))
                self.assertIn("not a peer reply", peer.out_refusal(str(hub / "docs/tasks_manager/_runs/T-1/state.md"), code, brief, None))

    def test_out_accepts_the_checkouts_local_dir_but_not_a_local_link_out(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw).resolve(); code, away = tmp / "code", tmp / "away"
            code.mkdir(); away.mkdir(); subprocess.run(["git", "-C", str(code), "init", "-q"], check=True)
            self.assertEqual(peer.out_refusal(str(code / ".local/threads/r.md"), code), "")
            self.assertIn("--out must", peer.out_refusal(str(code / ".local/.git/x"), code))
            self.assertIn("--out must", peer.out_refusal(str(away / ".local/r.md"), code))
            (code / ".local").symlink_to(away)  # `.local` is a link out of the checkout
            self.assertIn("--out must", peer.out_refusal(str(code / ".local/r.md"), code))
            (code / ".local").unlink(); (code / ".local").mkdir(); (code / ".local/state.md").write_text("# state\n")
            self.assertIn("not a peer reply", peer.out_refusal(str(code / ".local/state.md"), code))

    def test_cmd_run_refuses_a_bad_out_before_anything_else(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw).resolve(); subprocess.run(["git", "-C", str(tmp), "init", "-q"], check=True)
            args = argparse.Namespace(out=str(tmp / "elsewhere.md"), brief=str(tmp / "b.md"), state=None, from_cli="claude")
            with patch("sys.stderr"):
                self.assertEqual(peer.cmd_run(args, tmp, tmp), 2)
            self.assertFalse((tmp / "elsewhere.md").exists())
            state = tmp / "docs/tasks_manager/_runs/T-1/state.md"; state.parent.mkdir(parents=True); state.write_text("---\ntask: T-1\n---\n")
            with patch("sys.stderr"):
                self.assertEqual(peer.cmd_run(argparse.Namespace(**{**vars(args), "out": str(state)}), tmp, tmp), 2)
            self.assertEqual(state.read_text(), "---\ntask: T-1\n---\n")


class GateExtensions(unittest.TestCase):
    """Push gates, repair rounds and implementer runs that extend themselves inside the grant."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        self.git("init", "-qb", "main")
        self.git("config", "user.name", "test")
        self.git("config", "user.email", "test@local")
        self.commit("base")
        self.git("checkout", "-qb", "feature")
        self.run = self.repo / "docs/tasks_manager/_runs/X-001"
        self.run.mkdir(parents=True)
        self.level_patch = patch("grants.level", return_value="decide")
        self.level = self.level_patch.start()
        self.addCleanup(self.level_patch.stop)

    def git(self, *argv):
        return subprocess.check_output(["git", "-C", str(self.repo), *argv], text=True).strip()

    def commit(self, text, name="code.txt"):
        (self.repo / name).write_text(text)
        self.git("add", name)
        self.git("commit", "-qm", text)

    def gate(self, verdict="FAIL", new_gate=None, out="r.md", kind="push"):
        """One dispatch that saves a reply; returns the newest gate row."""
        args = argparse.Namespace(target=None, new_gate=new_gate, gate=kind, out=str(self.run.parent / "X-001" / out))
        with patch("builtins.print"), peer.push_reservation(self.repo, args) as saved:
            saved(None, verdict)
        rows = [json.loads(p.read_text()) for p in (self.repo / ".git/agents/peer-gates").glob("*.json")]
        return rows[0][-1]

    def spend(self, verdict="FAIL"):
        for _ in range(3):
            self.gate(verdict)

    def refused(self, why="already had 3"):
        with self.assertRaisesRegex(peer.GateError, why):
            self.gate()

    def notes(self):
        return [x for x in (self.run / "state.md").read_text().splitlines() if x.startswith("Note: review cap")]

    def move_base(self, text):
        self.git("checkout", "-q", "main")
        self.commit(text, text + ".txt")
        base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "feature")
        self.git("rebase", "-q", "main")
        return base

    def test_a_spent_gate_reopens_once_when_the_base_moves(self):
        self.commit("one")
        self.spend()
        self.refused()  # unchanged content
        self.commit("fix")
        self.refused()  # changed content on the same base, even after a FAIL
        base = self.move_base("upstream")
        row = self.gate()
        self.assertEqual((row["reason"], row["runs"], row["task"]), (f"auto: base moved to {base[:9]}", 1, "X-001"))
        self.refused("one automatic dispatch")  # the auto gate is one dispatch
        report = self.run / "r.md"
        report.write_text("Peer: codex (model default), role reviewer, now\n")
        with patch("builtins.print"):  # that one run spends the gate, so the follow-up stamp is open
            self.assertEqual(peer.main(["cap", "--from", "claude", "--report", str(report), "--followup", "X-002"],
                                       self.repo, LIB.parent), 0)
        self.move_base("again")
        self.refused("one automatic dispatch")
        self.assertEqual(self.gate(new_gate="Ruling: again")["reason"], "Ruling: again")

    def test_every_refusal_of_a_spent_gate_is_noted_once_per_gate_row_with_its_reason(self):
        (self.run / "state.md").write_text("---\ntask: X-001\n---\n")
        line = "Note: review cap reached: push ({})".format
        self.commit("one")
        self.spend()
        for _ in range(2):
            self.refused()
        self.assertEqual(self.notes(), [line("base not moved")])
        self.move_base("upstream")
        self.gate()
        for _ in range(2):
            self.refused("one automatic dispatch")
        self.assertEqual(self.notes(), [line("base not moved").replace("reached", "passed"), line("auto gate used")])

    def test_a_strict_run_and_a_row_without_a_base_are_noted(self):
        (self.run / "state.md").write_text("---\ntask: X-001\n---\n")
        self.commit("one")
        self.spend()
        self.move_base("upstream")
        self.level.return_value = "strict"
        self.refused()
        self.assertEqual(self.notes(), ["Note: review cap reached: push (strict run)"])
        counter = next((self.repo / ".git/agents/peer-gates").glob("*.json"))
        rows = json.loads(counter.read_text())
        del rows[-1]["base"], rows[-1]["noted"]  # a row an earlier version recorded
        counter.write_text(json.dumps(rows))
        self.refused()
        self.assertEqual(self.notes()[1:], ["Note: review cap reached: push (no recorded base)"])

    def test_spending_the_push_auto_gate_leaves_the_final_one(self):
        self.commit("one")
        self.spend()
        self.move_base("upstream")
        self.gate()
        self.commit("two")
        self.move_base("again")
        self.refused("one automatic dispatch")
        self.assertEqual(self.gate(kind="final")["kind"], "final")
        self.commit("three")
        self.move_base("third")
        for kind in ("push", "final"):
            with self.assertRaises(peer.GateError):
                self.gate(kind=kind)

    def commit_policy(self, **gates):
        (self.repo / ".agents").mkdir(exist_ok=True)
        rules = {name: {"auto_gates": n} for name, n in gates.items()}
        (self.repo / policy.POLICY).write_text(json.dumps({"version": 1, "gates": rules}))
        self.git("add", policy.POLICY)
        self.git("commit", "-qm", "policy")

    def test_auto_gates_off_is_noted_and_each_gate_kind_reads_its_own_count(self):
        (self.run / "state.md").write_text("---\ntask: X-001\n---\n")
        self.commit_policy(push=1, final=0)
        self.spend()
        self.move_base("upstream")
        with self.assertRaisesRegex(peer.GateError, "already had 3"):
            self.gate(kind="final")
        self.assertEqual(self.notes(), ["Note: review cap reached: final (auto gates off)"])
        self.assertEqual(self.gate()["kind"], "push")

    def test_a_count_set_once_for_push_covers_the_final_gate(self):
        (self.run / "state.md").write_text("---\ntask: X-001\n---\n")
        self.commit_policy(push=0)
        self.spend()
        self.move_base("upstream")
        with self.assertRaises(peer.GateError):
            self.gate(kind="final")
        self.assertEqual(self.notes(), ["Note: review cap reached: final (auto gates off)"])

    def test_an_opened_gate_retires_the_cap_notes_of_its_kind_only(self):
        other = "Note: review cap reached: final (strict run)"
        (self.run / "state.md").write_text(f"---\ntask: X-001\n---\n{other}\n")
        self.commit("one")
        self.spend()
        self.refused()
        self.assertIn("Note: review cap reached: push (base not moved)", self.notes())
        self.move_base("upstream")
        self.gate()
        self.assertEqual(self.notes(), [other, "Note: review cap passed: push (base not moved)"])

    def test_the_cap_note_waits_for_the_run_state_lock(self):
        import fcntl, threading
        state = self.run / "state.md"
        state.write_text("---\ntask: X-001\n---\n")
        args = argparse.Namespace(gate="push", tasks_scripts=LIB.parents[1] / "agents-tasks/skills/task-ledger/scripts")
        writer = threading.Thread(target=peer._note_cap, args=(args, (self.repo, "X-001"), "strict run"))
        with state.open("r+") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            writer.start()
            writer.join(0.3)
            self.assertTrue(writer.is_alive())
            self.assertEqual(self.notes(), [])
        writer.join()
        self.assertEqual(self.notes(), ["Note: review cap reached: push (strict run)"])

    def test_a_strict_run_or_a_policy_of_zero_opens_no_gate(self):
        (self.run / "state.md").write_text("---\ntask: X-001\n---\n")
        self.commit("one")
        self.spend()
        self.move_base("upstream")
        self.level.return_value = "strict"
        self.refused()
        self.level.return_value = "decide"
        (self.repo / ".agents").mkdir()
        (self.repo / policy.POLICY).write_text(json.dumps({"version": 1, "gates": {"push": {"auto_gates": 0}}}))
        self.git("add", policy.POLICY)
        self.git("commit", "-qm", "policy")
        self.refused()
        self.assertEqual(policy.resolve(self.repo, gate="push")["auto_gates"], 0)
        (self.repo / policy.POLICY).write_text(json.dumps({"version": 1, "gates": {"push": {"auto_gates": -1}}}))
        self.git("commit", "-qam", "bad")
        with self.assertRaisesRegex(policy.PolicyError, "nonnegative"):
            policy.resolve(self.repo, gate="push")

    def test_an_auto_gate_carries_the_open_findings_and_is_spent_by_one_verdictless_dispatch(self):
        self.commit("one")
        for _ in range(3):
            code, out = self.review("## Status: DONE\n## Verdict: FAIL\n## Findings\n1. [C] code.txt:1 - racy")
            self.assertEqual(code, 0, out)
        self.move_base("upstream")
        with patch("peer.pick", return_value=(None, "codex is not on PATH")):
            code, out = self.review("")
        self.assertEqual(code, peer.UNAVAILABLE, out)  # nothing was dispatched, so the auto gate is still there
        code, out = self.review("No status and no verdict.")
        self.assertEqual((code, self.counted(), self.dispatches), (0, 3, 1), out)
        self.assertIn("auto: base moved to", out)
        self.assertIn("Still open from the previous push gate", self.sent)
        self.assertIn("[C] code.txt:1 - racy", self.sent)
        code, out = self.review("## Status: DONE\n## Verdict: PASS")
        self.assertEqual((code, self.dispatches), (peer.CAPPED, 0), out)

    def spend_reviews(self, finding="1. [C] code.txt:1 - racy"):
        self.commit("one")
        for _ in range(3):
            code, out = self.review(f"## Status: DONE\n## Verdict: FAIL\n## Findings\n{finding}")
            self.assertEqual(code, 0, out)

    def cap(self):
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = peer.main(["cap", "--from", "claude", "--report", str(self.run / "r.md"), "--followup", "X-002"],
                             self.repo, LIB.parent)
        return code, out.getvalue()

    def spent_dispatch(self, error):
        """The auto gate's one dispatch brings nothing: no rerun advice, a noted refusal, and `cap` still stamps."""
        (self.run / "state.md").write_text("---\ntask: X-001\n---\n")
        self.spend_reviews()
        self.move_base("upstream")
        code, out = self.review(error=peer.task_run.RunError(error))
        self.assertEqual(code, peer.UNAVAILABLE, out)
        self.assertIn("at peer cap", out.splitlines()[-1])
        self.assertNotIn("RETRY NOW", out)
        self.assertNotIn("PARKED", out)
        code, out = self.review("## Status: DONE\n## Verdict: PASS")
        self.assertEqual((code, self.dispatches), (peer.CAPPED, 0), out)
        self.assertEqual(self.notes(), ["Note: review cap reached: push (auto gate used)"])
        code, out = self.cap()
        self.assertEqual(code, 0, out)
        self.assertIn("- [C] code.txt:1 - racy", out)

    def test_a_timed_out_auto_dispatch_leaves_the_follow_up_stamp(self):
        self.spent_dispatch("reviewer: no reply within 900s")

    def test_a_failed_login_on_the_auto_dispatch_leaves_the_follow_up_stamp(self):
        self.spent_dispatch("reviewer: codex exited 1: provider login required")

    def test_two_rows_of_one_task_open_one_auto_gate_between_them(self):
        import threading, time
        self.commit("one")
        other = Path(str(self.repo) + "-two")
        self.addCleanup(subprocess.run, ["rm", "-rf", str(other)])
        self.git("worktree", "add", "-q", "-b", "second", str(other), "feature")
        args = argparse.Namespace(target=None, new_gate=None, out=str(self.run / "r.md"))
        opened, refused = [], []

        def dispatch(checkout, keep):
            try:
                with peer.push_reservation(checkout, args) as saved:
                    keep(saved)
            except peer.GateError as exc:
                refused.append(str(exc))

        with patch("builtins.print"):
            for checkout in (self.repo, other):
                for _ in range(3):
                    dispatch(checkout, lambda saved: saved(None))
            self.move_base("upstream")
            subprocess.check_output(["git", "-C", str(other), "rebase", "-q", "main"])
            count = peer._auto_count

            def slow(*a):
                found = count(*a)
                time.sleep(0.3)  # the other row reads the count before this one records, unless one lock holds both
                return found

            with patch("peer._auto_count", slow):
                threads = [threading.Thread(target=dispatch, args=(c, opened.append)) for c in (self.repo, other)]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()
        self.assertEqual((len(opened), len(refused)), (1, 1), refused)

    def test_a_base_that_moved_backwards_opens_no_gate(self):
        self.git("checkout", "-q", "main")
        self.commit("second", "second.txt")
        self.git("checkout", "-q", "feature")
        self.git("rebase", "-q", "main")
        self.commit("one")
        self.spend()
        self.git("rebase", "-q", "--onto", "main~1", "main")
        self.refused()

    def test_a_base_policy_of_zero_wins_over_a_head_that_allows_a_gate(self):
        (self.run / "state.md").write_text("---\ntask: X-001\n---\n")
        self.commit("one")
        self.spend()
        rule = lambda n: json.dumps({"version": 1, "gates": {"push": {"auto_gates": n}}})
        self.git("checkout", "-q", "main")
        (self.repo / ".agents").mkdir()
        (self.repo / policy.POLICY).write_text(rule(0))
        self.git("add", policy.POLICY)
        self.git("commit", "-qm", "base policy")
        self.git("checkout", "-q", "feature")
        self.git("rebase", "-q", "main")
        (self.repo / policy.POLICY).write_text(rule(1))
        self.git("commit", "-qam", "head policy")
        self.refused()
        self.assertEqual(self.notes(), ["Note: review cap reached: push (auto gates off)"])

    def test_the_third_reply_without_a_verdict_counts(self):
        for counted in (0, 0, 1, 2):
            code, out = self.review("## Status: DONE\nLooked at it.")
            self.assertEqual((code, self.counted()), (0, counted), out)

    def test_a_short_reply_with_findings_is_saved_even_when_it_mentions_a_failure_word(self):
        code, out = self.review("## Findings\n1. [C] code.txt:1 - authentication is skipped")
        self.assertEqual(code, 0, out)
        self.assertIn("authentication is skipped", (self.run / "r.md").read_text())
        self.assertNotIn("failure class", out)

    def test_an_unreadable_grant_record_reads_strict(self):
        import grants
        self.level_patch.stop()
        self.addCleanup(self.level_patch.start)
        card = self.repo / "docs/tasks_manager/_todos/X-001-fixture.md"  # a task grant counts for an open task only
        card.parent.mkdir(parents=True)
        card.write_text("# X-001\n")
        guard = self.repo / ".git/guard"
        guard.mkdir()
        (guard / "m1").write_text(f"task\t{self.repo}\tX-001\n")
        with patch.dict(os.environ, {"AGENTS_RUN_GUARD_DIR": str(guard), "XDG_STATE_HOME": str(self.repo / ".git/state")}):
            self.assertEqual(grants.level(self.repo, "X-001"), "decide")
            record = grants.store_root() / grants.repo_key(self.repo) / "task-X-001.json"
            record.parent.mkdir(parents=True)
            record.write_text('{"level": "strict"')
            self.assertEqual(grants.level(self.repo, "X-001"), "strict")

    def test_an_already_notified_park_still_sends_a_credits_notice_once(self):
        core = self.repo / ".git/core"
        (core / "bin").mkdir(parents=True)
        (core / "bin/at").write_text('#!/bin/sh\necho "$2" >> "$(dirname "$0")/sent"\n')
        (core / "bin/at").chmod(0o755)
        for cause in (None, None, "credits", "credits", None):
            peer._park(self.repo, "no peer", core, cause)
        sent = (core / "bin/sent").read_text().splitlines()
        self.assertEqual(len(sent), 2, sent)
        self.assertIn("credits", sent[1])

    def review(self, reply=None, error=None):
        """`at peer run` in a required checkout with a stubbed peer CLI; returns (exit code, output)."""
        import contextlib, io
        self.git("config", peer.CONFIG_KEY, "codex")
        self.git("config", peer.REQUIRED_KEY, "true")
        brief = self.run / "brief.md"
        brief.write_text("Review HEAD.\n")
        out = io.StringIO()
        argv = ["run", "--from", "claude", "--role", "reviewer", "--brief", str(brief), "--out", str(self.run / "r.md")]
        stub = dict(side_effect=error) if error else dict(return_value=(reply, None))
        with patch("peer.shutil.which", return_value="/fake/bin"), patch("peer._park", return_value=(0, 0, False)), \
                patch.object(peer.task_run.Harness, "run", **stub) as run, contextlib.redirect_stdout(out):
            run.return_value = (reply, None)
            code = peer.main(argv, self.repo, LIB.parent)
        self.dispatches = run.call_count
        self.sent = run.call_args.args[1] if run.called else ""
        return code, out.getvalue()

    def counted(self):
        return sum(row["runs"] for p in (self.repo / ".git/agents/peer-gates").glob("*.json")
                   for row in json.loads(p.read_text()))

    def test_a_run_without_a_verdict_is_not_counted_and_its_failure_is_classed(self):
        for reply, error, cause in (
                ("Credit balance is too low", None, "credits"),
                ("This request was flagged as violating the usage policy.", None, "policy"),
                (None, "reviewer: codex exited 1: provider login required", "login"),
                (None, "reviewer: codex exited -9: check the provider CLI in this checkout", "timeout")):
            code, out = self.review(reply, error and peer.task_run.RunError(error))
            self.assertEqual(code, peer.UNAVAILABLE, out)
            self.assertIn(f"peer: failure class: {cause}", out)
            self.assertEqual(self.counted(), 0)
        code, out = self.review("## Status: DONE\n## Verdict: FAIL")
        self.assertEqual((code, self.counted()), (0, 1), out)

    def test_the_class_comes_from_the_end_of_the_cli_output(self):
        done = subprocess.CompletedProcess([], 1, json.dumps({"result": "Credit balance is too low"}), "")
        self.assertEqual(peer.classify("exited 1", peer._last_output(done)), "credits")
        echo = subprocess.CompletedProcess([], 1, "", "brief: fix authentication\n" + "x\n" * 5 + "boom")
        self.assertIsNone(peer.classify("exited 1: check the provider CLI in this checkout", peer._last_output(echo)))
        self.assertIsNone(peer.classify("exited 1: provider rate or quota limit"))

    def test_repairs_run_past_the_cap_only_while_the_count_reaches_new_minima(self):
        for history, expected in (([10, 6, 3, 3, 2], True), ([10, 6, 3, 3], True), ([3, 3, 3], False),
                                  ([4, 4], False), ([4, 2], True), ([2, 4], False), ([4, 2, 2, 2], False)):
            self.assertEqual((history, task_objective.converging(history)), (history, expected))
        for wave, count in enumerate((10, 6, 3)):
            if wave:
                task_objective.reserve(self.repo, "X-001", "phase-1", 2, f"w{wave}")
            task_objective.note_blocking(self.repo, "X-001", "phase-1", 2, wave, count, 4)
        self.assertEqual(task_objective.allowance(self.repo, "X-001", "phase-1", 2), (3, 2))
        self.assertEqual(task_objective.allowance(self.repo, "X-001", "phase-1", 0), (0, 2))
        task_objective.note_blocking(self.repo, "X-001", "phase-1", 2, 2, 3, 4, policy_cap=3)  # caller's limit 2 < cap 3
        self.assertEqual(task_objective.allowance(self.repo, "X-001", "phase-1", 2), (2, 2))
        task_objective.note_blocking(self.repo, "X-001", "phase-1", 2, 2, 3, 4, policy_cap=2)
        self.level.return_value = "strict"
        self.assertEqual(task_objective.allowance(self.repo, "X-001", "phase-1", 2), (2, 2))
        self.level.return_value = "decide"
        task_objective.reserve(self.repo, "X-001", "phase-1", 2, "w3")
        with self.assertRaisesRegex(task_objective.ObjectiveError, "exhausted"):
            task_objective.reserve(self.repo, "X-001", "phase-1", 2, "unreviewed")

    def test_the_default_ceiling_is_the_cap_plus_two_and_a_policy_ceiling_wins(self):
        self.assertEqual(policy.resolve(self.repo, gate="phase")["repair_ceiling"], 4)
        (self.repo / ".agents").mkdir()
        (self.repo / policy.POLICY).write_text(json.dumps({"version": 1, "gates": {"phase": {"repair_ceiling": 2}}}))
        self.git("add", policy.POLICY)
        self.git("commit", "-qm", "policy")
        self.assertEqual(policy.resolve(self.repo, gate="phase")["repair_ceiling"], 2)

    def test_a_granted_phase_extension_allows_a_fourth_implementer_run(self):
        state = self.run / "state.md"
        state.write_text("---\ntask: X-001\n---\n")
        self.assertEqual(peer.implementer_cap(state, 1), 3)
        task_objective.exhaust(self.repo, "X-001", "phase-1", 2)
        with patch("builtins.print"):
            self.assertEqual(task_objective.main(["extend", "X-001", "--gate", "phase-1", "--extra", "1",
                                                  "--authorized-by", "owner", "--reason", "go on"], self.repo), 0)
        self.assertEqual(peer.implementer_cap(state, 1), 4)
        self.assertEqual(peer.implementer_cap(state, 2), 3)


FAKE_GIT = """#!/usr/bin/python3
import json, os, sys
with open(os.environ["FAKE_GIT_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
if "rev-parse" in sys.argv and "--verify" in sys.argv:
    sys.stderr.write("fatal: bad revision\\n")
    sys.exit(128)
"""


class OptionInjection(unittest.TestCase):
    """A revision-like value that starts with `-` must reach git only after `--end-of-options`, or not at all. A fake
    `git` on PATH records every argv (and fails `rev-parse --verify`), so each test fails when its guard is removed."""
    VALUE = "--output=victim"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        (self.tmp / "bin").mkdir()
        fake = self.tmp / "bin/git"
        fake.write_text(FAKE_GIT)
        fake.chmod(0o755)
        self.log = self.tmp / "git.log"
        self.log.touch()
        env = patch.dict(os.environ, {"PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}", "FAKE_GIT_LOG": str(self.log)})
        env.start()
        self.addCleanup(env.stop)

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def assert_guarded(self, verb):
        """Every recorded `verb` call that carries the value has `--end-of-options` before it."""
        hits = [argv for argv in self.calls() if verb in argv and self.VALUE in argv]
        self.assertTrue(hits, f"no `{verb}` call carried the value: {self.calls()}")
        for argv in hits:
            self.assertIn("--end-of-options", argv)
            self.assertLess(argv.index("--end-of-options"), argv.index(self.VALUE), argv)

    def test_policy_blob_ls_tree(self):
        policy.policy_blob(self.tmp, self.VALUE)
        self.assert_guarded("ls-tree")

    def test_peer_diff_patch_id(self):
        peer._diff_patch_id(self.tmp, self.VALUE, "HEAD")
        self.assert_guarded("diff")

    def test_landing_message_log(self):
        import sup_state
        sup_state.landing_message(self.tmp, self.VALUE, "T-1")
        self.assert_guarded("log")

    def test_is_ancestor_merge_base(self):
        sys.path.insert(0, str(LIB.parents[1] / "agents-tasks/skills/task-ledger/scripts"))
        import task_brief
        task_brief.is_ancestor(self.tmp, self.VALUE, "HEAD")
        self.assert_guarded("merge-base")

    def test_objective_repair_checks_the_revision_before_diffing(self):
        import task_objective
        args = argparse.Namespace(action="reserve", gate="phase-1", key="k", task="T-1", paths=[], code_repo=None,
                                  code_rev=self.VALUE, hub_rev="HEAD", caller="claude", limit=None, report=None)
        with self.assertRaises(task_objective.ObjectiveError):
            task_objective.native_repair(self.tmp, args, self.tmp / "T-1.json", {"gates": {}})
        self.assertFalse([argv for argv in self.calls() if "diff" in argv], self.calls())

    def test_pr_branch_names_starting_with_a_dash_never_reach_fetch(self):
        import pr_merge
        for head, base in ((self.VALUE, "main"), ("topic", self.VALUE)):
            self.assertFalse(pr_merge.fetch(self.tmp, {"headRefName": head, "baseRefName": base, "number": 7, "headRefOid": "a" * 40}))
        self.assertFalse([argv for argv in self.calls() if "fetch" in argv], self.calls())

    def test_record_outside_the_run_folders_is_refused_in_main(self):
        away = self.tmp / "away" / "evidence"
        parser = argparse.ArgumentParser()
        policy.configure(parser)
        args = parser.parse_args(["--from", "claude", "--record", str(away), "--perspective", "spec", "--provider", "claude",
                                  "--report", str(self.tmp / "r.md"), "--criterion", str(self.tmp / "c.md")])
        with patch.object(policy, "resolve", return_value={"blockers": [], "gate": "final"}), patch("sys.stderr") as err:
            self.assertEqual(policy.main(args, self.tmp), 2)
        self.assertIn("--record must be a directory under", "".join(c.args[0] for c in err.write.call_args_list))
        self.assertFalse(away.exists())


if __name__ == "__main__":
    unittest.main()
