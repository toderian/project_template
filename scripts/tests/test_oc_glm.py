"""oc-glm as an opt-in implementer backend and an advisory-only peer. A fake `oc-glm` stands in: no live calls."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
LIB = ROOT / "plugins/agents-core/lib"
AT = ROOT / "plugins/agents-core/bin/at"
FAKE_HARNESS = ROOT / "scripts/tests/fixtures/fake-harness.py"
FAKE_GLM = ROOT / "scripts/tests/fixtures/fake-oc-glm.py"
sys.path.insert(0, str(LIB))
import peer  # noqa: E402
import review_policy  # noqa: E402
import task_run  # noqa: E402

# PATH without any real oc-glm, so no test can reach the provider.
CLEAN_PATH = os.pathsep.join(d for d in os.environ.get("PATH", "").split(os.pathsep)
                             if d and not os.access(os.path.join(d, "oc-glm"), os.X_OK))


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        shutil.copy(FAKE_GLM, self.bin / "oc-glm")
        self.calls = self.tmp / "glm-calls.jsonl"
        self.env = dict(os.environ, PATH=f"{self.bin}{os.pathsep}{CLEAN_PATH}", FAKE_GLM_CALLS=str(self.calls))
        self.env.pop("CLAUDECODE", None)

    def glm_calls(self):
        return [json.loads(line) for line in self.calls.read_text().splitlines()] if self.calls.exists() else []

    def repo(self, name="repo"):
        repo = self.tmp / name
        repo.mkdir()
        git(repo, "init", "-qb", "main")
        git(repo, "config", "user.name", "test")
        git(repo, "config", "user.email", "test@example.invalid")
        git(repo, "commit", "-q", "--allow-empty", "-m", "base")
        return repo


class GlmHarness(Base):
    def harness(self, repo, scenario):
        os.environ.update(FAKE_GLM=scenario, FAKE_GLM_CALLS=str(self.calls), ZHIPU_API_KEY="must-not-leak")
        self.addCleanup(lambda: [os.environ.pop(k, None) for k in ("FAKE_GLM", "FAKE_GLM_CALLS", "ZHIPU_API_KEY")])
        return task_run.Harness("oc-glm", repo, ROOT / "plugins/agents-core", None, None, str(self.bin / "oc-glm"),
                                self.tmp / "driver.log", 30, None)

    def test_model_comes_from_the_repo_policy(self):
        repo = self.repo()
        (repo / ".agents").mkdir()
        (repo / ".agents/model-policy.json").write_text('{"tiers": {"glm": {"standard": "glm-9.9"}}}')
        h = self.harness(repo, "ok")
        h.run("implementer", "p", writable=True)
        argv = self.glm_calls()[0]["argv"]
        self.assertEqual(argv[argv.index("-m") + 1], "zai-coding-plan/glm-9.9")

    def test_success_reads_final_text_tokens_and_session_per_role(self):
        repo = self.repo()
        h = self.harness(repo, "ok")
        text, session = h.run("implementer", "Project: secret prompt", writable=True)
        self.assertEqual(text, "Done.\n\n## Status: DONE\n## Summary: wrote src/phase.py")  # last step only
        self.assertIsNone(session)
        usage = h.dispatch_metadata()
        self.assertEqual(usage["tokens"], {"input": 200, "output": 20, "reasoning": 10, "cache_read": 100, "cache_write": 0})
        self.assertEqual(usage["opencode_session_id"], "ses_fake0123456789abcdef")
        call = self.glm_calls()[0]
        argv = call["argv"]
        self.assertEqual(argv[:3], ["run", "--format", "json"])
        self.assertEqual(argv[argv.index("--dir") + 1], str(repo.resolve()))
        self.assertEqual(argv[argv.index("-m") + 1], "zai-coding-plan/glm-5.3")
        self.assertEqual(argv[argv.index("--agent") + 1], "implementer")
        self.assertEqual(call["disable_project"], "1")
        self.assertFalse(call["key"])
        perm = json.loads(call["permission"])
        self.assertEqual((perm["bash"]["git push*"], perm["webfetch"], perm["external_directory"]), ("deny",) * 3)
        self.assertNotIn("secret prompt", (self.tmp / "driver.log").read_text())

        text, _ = h.run("reviewer", "Stage: both", writable=False)
        self.assertIn("## Verdict: PASS", text)
        call = self.glm_calls()[1]
        self.assertEqual(call["argv"][call["argv"].index("--agent") + 1], "reviewer")
        self.assertEqual(json.loads(call["permission"])["bash"], "deny")

    def test_empty_text_and_denied_tool_call_fail(self):
        repo = self.repo()
        for scenario, message in (("empty", "empty reply"), ("reject", "tool call denied")):
            with self.subTest(scenario), self.assertRaisesRegex(task_run.DispatchError, message):
                self.harness(repo, scenario).run("implementer", "Project: x", writable=True)

    def test_quota_error_starts_a_cooldown_that_skips_the_next_launch(self):
        repo = self.repo()
        with self.assertRaisesRegex(task_run.DispatchError, "rate or quota limit; cooling down"):
            self.harness(repo, "quota").run("implementer", "Project: x", writable=True)
        self.assertTrue((repo / ".git/agents/oc-glm-cooldown").is_file())
        with self.assertRaisesRegex(task_run.DispatchError, "is cooling down"):
            self.harness(repo, "ok").run("implementer", "Project: x", writable=True)
        self.assertEqual(len(self.glm_calls()), 1)


class GlmTaskRun(Base):
    def task_repo(self):
        repo = self.tmp / "task"
        shutil.copytree(ROOT / "scripts/tests/fixtures/task-brief", repo)
        (repo / ".gitignore").write_text("docs/tasks_manager/_runs/**/diff.patch\n")
        git(repo, "init", "-q")
        git(repo, "config", "user.name", "Task runner test")
        git(repo, "config", "user.email", "task-runner@example.invalid")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "base")
        return repo

    def run_task(self, repo, *args, scenario="ok", path=None):
        env = dict(self.env, AT_TASKS_ROOT=str(ROOT / "plugins/agents-tasks"), FAKE_SCENARIO="pass", FAKE_GLM=scenario,
                   FAKE_CALLS=str(self.tmp / "native-calls"), PATH=path or self.env["PATH"])
        return subprocess.run([str(AT), "task", "run", "TST-003", "--harness", "oc-glm", "--driver-cmd", str(FAKE_HARNESS),
                               "--no-final-review", *args], cwd=repo, capture_output=True, text=True, env=env)

    def native_roles(self):
        return [line.split("|")[0] for line in (self.tmp / "native-calls").read_text().splitlines()]

    def receipts(self, repo):
        runs = repo / "docs/tasks_manager/_runs/TST-003"
        return [json.loads(p.read_text()) for p in runs.glob("phase-*/dispatches/*.json")]

    def test_glm_implements_and_native_reviews(self):
        repo = self.task_repo()
        proc = self.run_task(repo)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("implementer", self.native_roles())
        self.assertIn("reviewer", self.native_roles())
        providers = {(r["role"], r["provider"]) for r in self.receipts(repo)}
        self.assertIn(("implementer", "oc-glm"), providers)
        self.assertNotIn(("reviewer", "oc-glm"), providers)
        glm = [r for r in self.receipts(repo) if r["provider"] == "oc-glm"]
        self.assertTrue(all(r["opencode_session_id"] == "ses_fake0123456789abcdef" and r["tokens"]["input"] == 200 for r in glm))

    def test_failed_glm_falls_back_to_native_with_a_decision(self):
        repo = self.task_repo()
        proc = self.run_task(repo, scenario="empty")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("Decision: implementer falls back from oc-glm to claude", proc.stdout)
        self.assertIn("implementer", self.native_roles())

    def test_absent_binary_is_a_clean_skip(self):
        repo = self.task_repo()
        proc = self.run_task(repo, "--dry-run", path=CLEAN_PATH)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("oc-glm is not on PATH; implementers run on claude", proc.stdout)
        self.assertIn("implementer (claude)", proc.stdout)


class GlmPeer(Base):
    def at_peer(self, repo, *args, scenario="ok"):
        (self.tmp / "brief.md").write_text("Stage: both. Review HEAD.\n")
        return subprocess.run([str(AT), "peer", "run", "--from", "claude", "--role", "reviewer", "--gate", "push",
                               "--brief", str(self.tmp / "brief.md"), "--out", str(pathlib.Path(repo) / "docs/tasks_manager/_runs/out.md"), *args],
                              cwd=repo, capture_output=True, text=True, env=dict(self.env, FAKE_GLM=scenario))

    def test_glm_never_reviews_a_gate_and_an_advisory_run_never_stamps(self):
        repo = self.repo()
        git(repo, "config", peer.CONFIG_KEY, "oc-glm")
        git(repo, "config", peer.REQUIRED_KEY, "true")
        gate = self.at_peer(repo)
        self.assertEqual(gate.returncode, peer.UNAVAILABLE, gate.stdout + gate.stderr)
        self.assertIn("oc-glm is advisory only", gate.stdout)
        self.assertEqual(self.glm_calls(), [])

        advisory = self.at_peer(repo, "--advisory")
        self.assertEqual(advisory.returncode, 0, advisory.stdout + advisory.stderr)
        self.assertIn("no review stamp", advisory.stdout)
        self.assertIn("role reviewer, advisory", (repo / "docs/tasks_manager/_runs/out.md").read_text())
        self.assertFalse((repo / ".git/agents/peer-reviewed").exists())
        self.assertEqual(self.glm_calls()[0]["argv"][self.glm_calls()[0]["argv"].index("--agent") + 1], "reviewer")

        failed = self.at_peer(repo, "--advisory", scenario="empty")
        self.assertEqual(failed.returncode, peer.UNAVAILABLE)
        self.assertNotIn("BLOCKED", failed.stdout)  # an advisory peer is never a gate

    def test_review_policy_takes_no_gate_caller_or_provider_from_glm(self):
        repo = self.repo()
        git(repo, "config", peer.CONFIG_KEY, "oc-glm claude")
        shutil.copy(FAKE_HARNESS, self.bin / "claude")  # pick() needs it on PATH; it is never started here
        git(repo, "config", peer.REQUIRED_KEY, "true")
        os.environ["PATH"], saved = self.env["PATH"], os.environ["PATH"]
        self.addCleanup(os.environ.__setitem__, "PATH", saved)
        as_glm = review_policy.resolve(repo, gate="final", caller="oc-glm")
        self.assertIsNone(as_glm["selected_peer"])
        self.assertTrue(any("supply --from claude|codex" in b for b in as_glm["blockers"]))
        as_codex = review_policy.resolve(repo, gate="final", caller="codex")
        self.assertEqual(as_codex["selected_peer"], "claude")  # skips the listed-first oc-glm
        # the only reviewer listed beside oc-glm is the caller: it reviews as a self-peer, oc-glm does not hide it
        self.assertEqual(peer.pick(repo, "claude", allow_self=True)[0][0], "claude")
        self.assertIsNone(peer.pick(repo, "claude")[0])
        self.assertIn("lists only claude", peer.pick(repo, "claude")[1])


if __name__ == "__main__":
    unittest.main()
