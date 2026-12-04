import json, os, pathlib, re, shutil, subprocess, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_task_run import AT, FAKE, ROOT, STATE, repo

TID = "TST-003"
RUNS = pathlib.Path("docs/tasks_manager/_runs") / TID
PASS = "## Status: DONE\n## Verdict: PASS\n## Findings: 0 (C:0 I:0 M:0)\n"
FAIL = ("## Status: DONE_WITH_CONCERNS\n## Verdict: FAIL\n## Findings: 1 (C:1 I:0 M:0)\n"
        "1. [C] src/phase1.py:1 — missing newline\n")


def env(**extra):
    return dict(os.environ, AT_TASKS_ROOT=str(ROOT / "plugins/agents-tasks"), **extra)


def phase(tmp, step, n, *args, **extra):
    return subprocess.run([str(AT), "task", "phase", step, TID, str(n), *args], cwd=tmp, capture_output=True, text=True, env=env(**extra))


def ok(test, proc):
    test.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
    lines = proc.stdout.splitlines()
    test.assertLessEqual(len(lines), 8)
    test.assertRegex(lines[-1], rf"^{TID}: \d/3 committed; ")  # the task digest closes every output
    return proc.stdout


def refused(test, proc, text):
    test.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
    test.assertEqual(len(proc.stderr.strip().splitlines()), 1)
    test.assertIn(text, proc.stderr)


def implement(tmp, n):  # what the fake harness's implementer writes
    p = tmp / "src"
    p.mkdir(exist_ok=True)
    (p / f"phase{n}.py").write_text(f"work for phase {n}, round 1\n")


def review(tmp, n, text=PASS, prefix="review", stages=("spec", "quality")):  # the fixture has a Design section: two reviewers
    for stage in stages:
        (tmp / RUNS / f"phase-{n}" / f"{prefix}-{stage}.md").write_text(text)


def git(tmp, *a):
    return subprocess.run(["git", "-C", str(tmp), *a], capture_output=True, text=True).stdout


def by_cli(tmp, n, title):
    ok(unittest.TestCase(), phase(tmp, "start", n))
    implement(tmp, n)
    ok(unittest.TestCase(), phase(tmp, "package", n))
    review(tmp, n)
    ok(unittest.TestCase(), phase(tmp, "verdicts", n))
    ok(unittest.TestCase(), phase(tmp, "commit", n, "--type", "feat", "--summary", title))


def shape(text):  # what must match between the driver's and the CLI's runs: no SHAs, dates or temp paths
    text = re.sub(r"\b[0-9a-f]{7,40}\b", "SHA", text)
    return re.sub(r"\d{4}-\d\d-\d\dT[\d:]+Z?|/tmp/\S+", "T", text)


class TaskPhase(unittest.TestCase):
    def fixture(self):
        tmp = repo()
        self.addCleanup(shutil.rmtree, tmp)
        return tmp

    def test_two_phases_by_cli_match_the_driver(self):
        cli, drv = self.fixture(), self.fixture()
        started = ok(self, phase(cli, "start", 1))
        self.assertIn("implementer prompt:", started)
        self.assertIn("Report path:", (cli / RUNS / "phase-1/prompt-implementer.md").read_text())
        self.assertIn("implementing", (cli / RUNS / "state.md").read_text())
        implement(cli, 1)
        self.assertIn("reviews needed: quality, spec", ok(self, phase(cli, "package", 1)))
        self.assertIn("Stage: spec", (cli / RUNS / "phase-1/prompt-reviewer-spec.md").read_text())
        review(cli, 1)
        self.assertIn("reviews pass", ok(self, phase(cli, "verdicts", 1)))
        self.assertIn("committed", ok(self, phase(cli, "commit", 1, "--type", "feat", "--summary", "Current-state review")))
        by_cli(cli, 2, "Implementation")
        run = lambda *a: subprocess.run([str(AT), "task", "run", TID, "--harness", "claude", "--driver-cmd", str(FAKE), "--no-final-review", *a],
                                        cwd=drv, capture_output=True, text=True, env=env(FAKE_SCENARIO="pass", FAKE_CALLS=str(drv.parent / "calls")))
        for n in (1, 2):
            done = run("--phase", str(n))
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        messages = lambda t: [shape(m.strip()) for m in reversed(git(t, "log", "--format=%B%x00").split("\0")) if m.strip().startswith("feat:")]
        self.assertEqual(len(messages(cli)), 2)
        self.assertEqual(messages(cli), messages(drv))
        rows = lambda t: re.findall(r"^\| [12] \|.*$", (t / RUNS / "state.md").read_text(), re.M)
        self.assertEqual(shape("\n".join(rows(cli))), shape("\n".join(rows(drv))))
        self.assertEqual(json_keys(cli / RUNS / "phase-1/gate.json"), json_keys(drv / RUNS / "phase-1/gate.json"))
        self.assertIn("- [x] Map current widget write paths", next((cli / "docs/tasks_manager/_todos").glob("TST-003*.md")).read_text())

    def test_fix_round_then_commit(self):
        tmp = self.fixture()
        ok(self, phase(tmp, "start", 1))
        implement(tmp, 1)
        ok(self, phase(tmp, "package", 1))
        review(tmp, 1, FAIL, stages=("spec",))
        review(tmp, 1, stages=("quality",))
        out = ok(self, phase(tmp, "verdicts", 1))
        self.assertIn("fix round 1/3", out)
        self.assertIn("missing newline", (tmp / RUNS / "phase-1/findings-1.md").read_text())
        self.assertIn("fixing", (tmp / RUNS / "state.md").read_text())
        refused(self, phase(tmp, "commit", 1, "--type", "feat", "--summary", "x"), "needs it reviewing")
        refused(self, phase(tmp, "package", 1), "needs --fix 1")
        (tmp / "src/phase1.py").write_text("work for phase 1, round 2\n")
        ok(self, phase(tmp, "package", 1, "--fix", "1"))
        self.assertIn("Re-review round 1", (tmp / RUNS / "phase-1/prompt-reviewer-spec-1.md").read_text())
        review(tmp, 1, PASS, "re-review-1", ("spec",))
        ok(self, phase(tmp, "verdicts", 1))
        ok(self, phase(tmp, "commit", 1, "--type", "fix", "--summary", "Repaired", "--why", "round one finding"))
        message = git(tmp, "log", "-1", "--format=%B")
        self.assertTrue(message.startswith("fix: TST-003 phase 1 — Repaired\n"), message)
        self.assertIn("Why:\n- round one finding", message)

    def test_checks_come_from_the_flag_and_log_to_checks_log(self):
        tmp = self.fixture()
        ok(self, phase(tmp, "start", 1, "--check", "true"))
        implement(tmp, 1)
        ok(self, phase(tmp, "package", 1))
        review(tmp, 1)
        ok(self, phase(tmp, "verdicts", 1))
        ok(self, phase(tmp, "commit", 1, "--type", "feat", "--summary", "S", "--check", "echo ran-ok"))
        self.assertIn("ran-ok", (tmp / RUNS / "phase-1/checks.log").read_text())
        self.assertIn("Checks:\n- echo ran-ok: pass", git(tmp, "log", "-1", "--format=%B"))

    def test_refusals(self):
        tmp = self.fixture()
        refused(self, phase(tmp, "package", 1), "no run state")
        (tmp / "stray.txt").write_text("x\n")
        refused(self, phase(tmp, "start", 1), "working tree has changes")
        (tmp / "stray.txt").unlink()
        refused(self, phase(tmp, "start", 1, "--check", "false"), "baseline check failed")
        refused(self, phase(tmp, "start", 2), "waits on phase 1")
        refused(self, phase(tmp, "start", 1, "--fence", "../x"), "--fence")
        ok(self, phase(tmp, "start", 1))
        refused(self, phase(tmp, "verdicts", 1), "needs it reviewing")
        implement(tmp, 1)
        git(tmp, "-c", "user.name=x", "-c", "user.email=x@example.invalid", "commit", "-q", "--allow-empty", "-m", "implementer committed")
        refused(self, phase(tmp, "package", 1), "HEAD moved")
        git(tmp, "reset", "-q", "--soft", "HEAD~1")
        ok(self, phase(tmp, "package", 1))
        refused(self, phase(tmp, "verdicts", 1), "missing reviewer report")
        review(tmp, 1, "no status block here\n")
        refused(self, phase(tmp, "verdicts", 1), "incomplete")
        self.assertIn("blocked", (tmp / RUNS / "state.md").read_text())

    def test_commit_refuses_a_changed_tree_and_a_failing_check(self):
        tmp = self.fixture()
        ok(self, phase(tmp, "start", 1))
        implement(tmp, 1)
        ok(self, phase(tmp, "package", 1))
        review(tmp, 1)
        ok(self, phase(tmp, "verdicts", 1))
        (tmp / "src/phase1.py").write_text("edited after review\n")
        refused(self, phase(tmp, "commit", 1, "--type", "feat", "--summary", "S"), "tree changed after review")
        self.assertNotIn("S\n", git(tmp, "log", "--format=%s"))
        tmp = self.fixture()
        ok(self, phase(tmp, "start", 1))
        implement(tmp, 1)
        ok(self, phase(tmp, "package", 1))
        review(tmp, 1)
        ok(self, phase(tmp, "verdicts", 1))
        refused(self, phase(tmp, "commit", 1, "--type", "feat", "--summary", "S", "--check", "false"), "check failed: false")
        self.assertEqual(git(tmp, "log", "--oneline").count("\n"), 1)

    def reviewed(self, tmp):
        ok(self, phase(tmp, "start", 1))
        implement(tmp, 1)
        ok(self, phase(tmp, "package", 1))
        review(tmp, 1)

    def test_commit_retries_after_a_refused_git_commit(self):
        tmp = self.fixture()
        hook = tmp / ".git/hooks/pre-commit"
        hook.write_text("#!/bin/sh\nif [ -e .git/fail-once ]; then rm .git/fail-once; echo hook says no >&2; exit 1; fi\n")
        hook.chmod(0o755)
        self.reviewed(tmp)
        ok(self, phase(tmp, "verdicts", 1))
        (tmp / ".git/fail-once").write_text("x")
        refused(self, phase(tmp, "commit", 1, "--type", "feat", "--summary", "S"), "commit failed")
        self.assertIn("reviewing", (tmp / RUNS / "state.md").read_text())
        ok(self, phase(tmp, "commit", 1, "--type", "feat", "--summary", "S"))
        self.assertIn("feat: TST-003 phase 1 — S", git(tmp, "log", "-1", "--format=%s"))
        self.assertNotIn("blocked", (tmp / RUNS / "state.md").read_text())

    def test_verdicts_distrust_the_review_pack(self):
        tmp = self.fixture()
        self.reviewed(tmp)
        pack = tmp / RUNS / "phase-1/review-pack.json"
        good = json.loads(pack.read_text())
        for field, value, text in (("jobs", ["spec"], "differ from the expected"), ("jobs", ["../../x"], "differ from the expected"),
                                   ("round", None, "names round"), ("round", "0", "names round"), ("round", 1, "names round"),
                                   ("tree", "abc", "changed since the review pack"), ("tree", "0" * 40, "changed since the review pack"),
                                   ("tree", None, "changed since the review pack"), ("jobs", "both", "not a list of names"),
                                   ("jobs", [1], "not a list of names"), ("jobs", None, "not a list of names")):
            pack.write_text(json.dumps({**good, field: value}))
            refused(self, phase(tmp, "verdicts", 1), text)
        pack.write_text(json.dumps({k: v for k, v in good.items() if k != "round"}))
        refused(self, phase(tmp, "verdicts", 1), "names round")
        pack.write_text(json.dumps(good))
        ok(self, phase(tmp, "verdicts", 1))

    def test_other_tasks_run_directory_is_neither_dirty_nor_staged(self):
        tmp = self.fixture()
        other = tmp / "docs/tasks_manager/_runs/OTH-001"
        other.mkdir(parents=True)
        (other / "state.md").write_text("another task's run\n")
        self.reviewed(tmp)
        ok(self, phase(tmp, "verdicts", 1))
        ok(self, phase(tmp, "commit", 1, "--type", "feat", "--summary", "S"))
        self.assertNotIn("OTH-001", git(tmp, "show", "--stat", "--format=", "HEAD"))
        self.assertNotIn("OTH-001", git(tmp, "ls-tree", "-r", "--name-only", "HEAD"))

    def test_a_type_other_than_feat_is_recovered_by_the_driver(self):
        tmp = self.fixture()
        self.reviewed(tmp)
        ok(self, phase(tmp, "verdicts", 1))
        ok(self, phase(tmp, "commit", 1, "--type", "docs", "--summary", "Current-state review"))
        state = tmp / RUNS / "state.md"
        state.write_text(re.sub(r"^\| 1 \| committed \|", "| 1 | reviewing |", state.read_text(), flags=re.M))
        done = subprocess.run([str(AT), "task", "run", TID, "--harness", "claude", "--driver-cmd", str(FAKE), "--phase", "1", "--no-final-review"],
                              cwd=tmp, capture_output=True, text=True, env=env(FAKE_SCENARIO="pass", FAKE_CALLS=str(tmp.parent / "calls")))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("recovered committed review", state.read_text())

    def test_start_says_when_it_resumed(self):
        tmp = self.fixture()
        self.assertIn("1 baseline check(s) passed", ok(self, phase(tmp, "start", 1, "--check", "true")))
        self.assertIn("baseline checks not rerun", ok(self, phase(tmp, "start", 1, "--check", "true")))

    def test_needs_agents_tasks(self):
        tmp = self.fixture()
        proc = subprocess.run([str(AT), "task", "phase", "start", TID, "1"], cwd=tmp, capture_output=True, text=True,
                              env=dict(os.environ, AT_TASKS_ROOT=str(tmp / "missing")))
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(len(proc.stderr.strip().splitlines()), 1)
        self.assertIn("agents-tasks is not installed", proc.stderr)


def json_keys(path):
    import json
    return sorted(json.loads(path.read_text()))


if __name__ == "__main__":
    unittest.main()
