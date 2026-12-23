import subprocess, shutil, tempfile, unittest, pathlib, sys, os
SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py"
FIX = pathlib.Path(__file__).resolve().parent / "fixtures" / "task-brief"
def fresh(git=False):
    tmp = pathlib.Path(tempfile.mkdtemp()); shutil.copytree(FIX, tmp, dirs_exist_ok=True)
    if git:
        subprocess.run(["git", "-C", str(tmp), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(tmp), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "base"], check=True)
    return tmp
def run(tmp, *args):
    return subprocess.run(["python3", str(SCRIPT), "--root", str(tmp), *args], capture_output=True, text=True)
STATE = "docs/tasks_manager/_runs/TST-003/state.md"
class Brief(unittest.TestCase):
    def test_local_maintenance_handoff(self):
        replay = pathlib.Path(__file__).with_name("replay_maintenance_handoff.py")
        subprocess.run(["python3", str(replay)], check=True)

    def test_local_maintenance_restore(self):
        replay = pathlib.Path(__file__).with_name("replay_maintenance_restore.py")
        subprocess.run(["python3", str(replay)], check=True)


    def test_phase_2_brief_contains_only_that_phase(self):
        tmp = fresh(); p = run(tmp, "brief", "TST-003", "--phase", "2", "--out", "-")
        self.assertEqual(p.returncode, 0, p.stderr); b = p.stdout
        self.assertIn("#### Phase 2: Implementation", b); self.assertIn("Add `WidgetValidator`", b)
        self.assertNotIn("Phase 1: Current-state review", b); self.assertNotIn("Phase 3: Hardening", b)
        self.assertNotIn("SECRET-LOG-MARKER", b); self.assertNotIn("Completion", b)
        for h in ("## Acceptance criteria", "## Related tests", "## Specification", "## Design", "## Spec refs",
                  "## Orchestrator notes", "## Report contract", "`## Test plan` first", "| Repos | demo-service |", "| Spec refs |"):
            self.assertIn(h, b)
        self.assertIn("Report file: `docs/tasks_manager/_runs/TST-003/phase-2/report.md`", b)
        self.assertIn("its status block ends with\n  that `Report:` line, and the stop hook saves it", b)
        self.assertNotIn("Write the full report to the report path above", b)
        self.assertIn("- `docs/resources/demo/contracts/widget.md`", b)
    def test_brief_carries_the_phase_tests_examples_and_risk_lines(self):
        tmp = fresh(); f = tmp / "docs/tasks_manager/_todos/TST-003-F_brief-source.md"
        f.write_text(f.read_text().replace("#### Phase 2: Implementation\n", "#### Phase 2: Implementation\n\nTests: a -> b\nExamples: x -> `y`\nRisk: risky: z\n"))
        b = run(tmp, "brief", "TST-003", "--phase", "2", "--out", "-").stdout
        for line in ("Tests: a -> b", "Examples: x -> `y`", "Risk: risky: z"):
            self.assertIn(line, b)
        self.assertNotIn("Risk: risky", run(tmp, "brief", "TST-003", "--phase", "1", "--out", "-").stdout)
    def test_brief_writes_default_path_and_refuses_overwrite(self):
        tmp = fresh(); p = run(tmp, "brief", "TST-003", "--phase", "1"); self.assertEqual(p.returncode, 0, p.stderr)
        out = tmp / "docs/tasks_manager/_runs/TST-003/phase-1/brief.md"; self.assertTrue(out.exists())
        p2 = run(tmp, "brief", "TST-003", "--phase", "1"); self.assertEqual(p2.returncode, 1); self.assertIn("--force", p2.stderr)
        p3 = run(tmp, "brief", "TST-003", "--phase", "1", "--force"); self.assertEqual(p3.returncode, 0, p3.stderr)
    def test_phase_out_of_range_and_unknown_task_fail(self):
        tmp = fresh()
        self.assertEqual(run(tmp, "brief", "TST-003", "--phase", "4").returncode, 2)
        p = run(tmp, "brief", "TST-999", "--phase", "1"); self.assertEqual(p.returncode, 1); self.assertIn("no task file", p.stderr)
    def test_brief_names_the_code_checkout_only_when_the_state_sets_code_repo(self):
        tmp = fresh(); b = run(tmp, "brief", "TST-003", "--phase", "1", "--out", "-").stdout
        self.assertNotIn("## Code checkout", b)  # no state file
        run(tmp, "run-state", "init", "TST-003", "--branch", "feat/x")
        self.assertNotIn("## Code checkout", run(tmp, "brief", "TST-003", "--phase", "1", "--out", "-").stdout)
        (tmp / STATE).write_text((tmp / STATE).read_text().replace("branch: feat/x", "branch: feat/x\ncode_repo: ../code"))
        b = run(tmp, "brief", "TST-003", "--phase", "1", "--out", "-").stdout
        self.assertIn(f"## Code checkout\n\n`{(tmp / '../code').resolve()}`, branch `feat/x`. Work only there; do not commit", b)
        self.assertLess(b.index("## Code checkout"), b.index("## Orchestrator notes"))
class BriefCheck(unittest.TestCase):
    GOOD = ("Fix the widget parser.\n\nScope fence: src/widget/, tests/widget/\nOut of scope: the HTTP layer\n"
            "Delete: src/widget/legacy_parser.py and its tests\nSize: about 80 runtime lines, 60 test lines\n"
            "Check: pytest tests/widget -q (~20 s)\nReport path: docs/_plans/_runs/x/phase-1/report.md\n")

    def check(self, text):
        tmp = pathlib.Path(tempfile.mkdtemp()); f = tmp / "brief.md"; f.write_text(text)
        return run(tmp, "brief", "--check", str(f))

    def test_a_complete_hand_written_brief_passes(self):
        p = self.check(self.GOOD); self.assertEqual(p.returncode, 0, p.stdout + p.stderr); self.assertIn(": ok", p.stdout)
        p = self.check("## Scope fence\n\nsrc/a.py\n\n- **Out of scope:** tests of b\n**Delete**: none\nSize: 10 lines\nChecks: make t (~5 s)\nReport: r.md\n")
        self.assertEqual(p.returncode, 0, p.stdout)

    def test_each_missing_or_placeholder_line_is_named(self):
        p = self.check("Fix the widget parser. Keep the check fast.\nScope fence: <files>\nDelete:\n## Next\nReport: r.md\n")
        self.assertEqual(p.returncode, 1)
        for line in ("`Scope fence:` is empty or a placeholder", "no `Out of scope:` line", "`Delete:` is empty or a placeholder",
                     "no `Size:` line", "no `Check:` line", "5 gap(s)"):
            self.assertIn(line, p.stdout)
        self.assertNotIn("Report", p.stdout.rsplit("brief: ", 1)[0])
        p = self.check(self.GOOD + "filler\n" * 150); self.assertEqual(p.returncode, 1); self.assertIn("limit 150", p.stdout)

    def test_a_check_that_points_back_and_a_one_at_a_time_resource_without_a_lease_are_named(self):
        p = self.check(self.GOOD.replace("Check: pytest tests/widget -q (~20 s)", "Check: full suite, same docker image as before")
                       + "Only one full suite at a time on this host.\n")
        self.assertEqual(p.returncode, 1)
        self.assertIn("`Check:` points back instead of naming the command", p.stdout)
        self.assertIn("a one-at-a-time resource without `at lease`", p.stdout)
        p = self.check(self.GOOD + "Only one full suite at a time: `at lease run edge-suite -- make test`.\n")
        self.assertEqual(p.returncode, 0, p.stdout)

    def test_a_fix_round_brief_rejects_a_whole_suite_check_and_keeps_a_targeted_one(self):
        fix = self.GOOD + "Fix round 1: address findings-1.md.\n"
        for suite in ("bash scripts/tests/run-all.sh", "the full suite (~9 min)", "pytest -q", "make test"):
            p = self.check(fix.replace("pytest tests/widget -q (~20 s)", suite))
            self.assertEqual(p.returncode, 1, suite); self.assertIn("whole-suite command in a fix-round brief", p.stdout)
        self.assertEqual(self.check(fix).returncode, 0)
        self.assertEqual(self.check(self.GOOD.replace("pytest tests/widget -q (~20 s)", "make test")).returncode, 0)  # a first-round brief is not a fix brief

    def test_a_whole_suite_check_is_caught_through_an_estimate_a_lease_wrapper_and_a_later_line(self):
        fix = self.GOOD + "Fix round 1: address findings-1.md.\n"
        for suite in ("pytest -q (~9 min)", "at lease run suite --ttl 600 -- make test (~9 min)", "`npm test` (~3 min)", "go test ./... (~40 s)", "make check",
                      "at check", "pytest -n 4", "pytest tests", "python -m pytest ."):
            p = self.check(fix.replace("pytest tests/widget -q (~20 s)", suite))
            self.assertEqual(p.returncode, 1, suite); self.assertIn("whole-suite command", p.stdout)
        p = self.check(fix + "Check: cargo test\n"); self.assertIn("whole-suite command", p.stdout)  # a second Check line counts
        self.assertEqual(self.check(fix.replace("pytest tests/widget -q (~20 s)", "at lease run lab -- pytest tests/widget -q (~20 s)")).returncode, 0)
        tmp = fresh(); run(tmp, "brief", "TST-003", "--phase", "1", "--out", str(tmp / ".local/b.md"))
        b = (tmp / ".local/b.md").read_text()
        p = self.check(b + "Fix round 1: findings-1.md\nCheck: make test (~5 s)\n"); self.assertEqual(p.returncode, 1)
        self.assertEqual(self.check(b).returncode, 0)

    def test_a_generated_brief_passes_and_usage_errors_exit_2(self):
        tmp = fresh(); self.assertEqual(run(tmp, "brief", "TST-003", "--phase", "1").returncode, 0)
        p = run(tmp, "brief", "--check", str(tmp / "docs/tasks_manager/_runs/TST-003/phase-1/brief.md"))
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertEqual(run(tmp, "brief", "--check", str(tmp / "nope.md")).returncode, 2)
        self.assertEqual(run(tmp, "brief", "TST-003", "--check", "x.md").returncode, 2)
        self.assertEqual(run(tmp, "brief", "TST-003").returncode, 2)


class RunState(unittest.TestCase):
    def test_init_writes_one_row_per_phase_and_check_passes(self):
        tmp = fresh(git=True); p = run(tmp, "run-state", "init", "TST-003", "--runtime", "claude", "--base", "abc1234")
        self.assertEqual(p.returncode, 0, p.stderr); s = (tmp / STATE).read_text()
        self.assertEqual(s.count("| pending |"), 3); self.assertIn("current_phase: 1", s); self.assertIn("runtime: claude", s)
        self.assertIn("autonomy: L3", s)
        c = run(tmp, "run-state", "check", "TST-003"); self.assertEqual(c.returncode, 0, c.stderr); self.assertIn("OK run state valid", c.stdout)
        self.assertEqual(run(tmp, "run-state", "init", "TST-003").returncode, 1)
    def test_check_rejects_bad_status_missing_commit_and_bad_ledger_line(self):
        tmp = fresh(git=True); run(tmp, "run-state", "init", "TST-003")
        s = (tmp / STATE).read_text().replace("| 1 | pending | 0 | — | — | — | 0 | — | — |", "| 1 | flying | 1 | PASS | PASS | n/a | 0 | deadbeef | — |")
        (tmp / STATE).write_text(s + "Random: not a ledger line\n")
        c = run(tmp, "run-state", "check", "TST-003"); self.assertEqual(c.returncode, 1)
        self.assertIn("status 'flying'", c.stderr); self.assertIn("deadbeef does not exist", c.stderr); self.assertIn("ledger line must start", c.stderr)
    def test_check_accepts_real_commit_and_ruling_lines(self):
        tmp = fresh(git=True); run(tmp, "run-state", "init", "TST-003")
        sha = subprocess.run(["git", "-C", str(tmp), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        s = (tmp / STATE).read_text().replace("| 1 | pending | 0 | — | — | — | 0 | — | — |", f"| 1 | committed | 1 | PASS | PASS | n/a | 0 | {sha} | — |")
        (tmp / STATE).write_text(s + "Phase 1: complete (review clean)\nRuling: keep helper — smaller diff — cost if wrong: duplicate parsing\nDecision: restart the lab stack — chose restart over reseed — why: 4 min vs 20 — cost if wrong: one rerun\nInterface: Validator.validate(w) -> Result\n"
            "PR: https://github.com/a/b/pull/1\nMerge pending: https://github.com/a/b/pull/1 feat no merge grant\n"
            "Merged: https://github.com/a/b/pull/1 abc 2026-12-01T10:00:00+0000 grant=TST-003\n"
            "Stack: next https://github.com/a/b/pull/1 feat " + "0" * 40 + "\nVerified: PASS 2026-12-01T10:00:00+00:00\n")
        c = run(tmp, "run-state", "check", "TST-003"); self.assertEqual(c.returncode, 0, c.stderr)
    def test_check_without_git_only_warns_on_commit(self):
        tmp = fresh(); run(tmp, "run-state", "init", "TST-003")
        s = (tmp / STATE).read_text().replace("| 1 | pending | 0 | — | — | — | 0 | — | — |", "| 1 | committed | 1 | PASS | PASS | n/a | 0 | abc1234 | — |")
        (tmp / STATE).write_text(s); c = run(tmp, "run-state", "check", "TST-003")
        self.assertEqual(c.returncode, 0, c.stderr); self.assertIn("not verified", c.stderr)
    def test_check_without_state_fails(self):
        tmp = fresh(); c = run(tmp, "run-state", "check", "TST-003"); self.assertEqual(c.returncode, 1); self.assertIn("run-state init", c.stderr)
    def test_final_check_needs_peer_review_when_code_checkout_requires_it(self):
        tmp = fresh(git=True); code = fresh(git=True)
        subprocess.run(["git", "-C", str(code), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "code only"], check=True)
        run(tmp, "run-state", "init", "TST-003", "--code-repo", str(code))
        self.assertIn(f"code_repo: {code}", (tmp / STATE).read_text())
        sha = subprocess.run(["git", "-C", str(code), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        s = (tmp / STATE).read_text().replace("| 1 | pending | 0 | — | — | — | 0 | — | — |", f"| 1 | committed | 1 | PASS | PASS | n/a | 0 | {sha} | — |")
        (tmp / STATE).write_text(s)
        self.assertEqual(run(tmp, "run-state", "check", "TST-003", "--final").returncode, 0)  # peer not required there
        subprocess.run(["git", "-C", str(code), "config", "agents.peerRequired", "true"], check=True)
        self.assertEqual(run(tmp, "run-state", "check", "TST-003").returncode, 0)  # mid-run check never demands it
        c = run(tmp, "run-state", "check", "TST-003", "--final")
        self.assertEqual(c.returncode, 1); self.assertIn("provider:peer", c.stderr)
        report = tmp / "docs/tasks_manager/_runs/TST-003/final-review-peer.md"
        report.write_text("Peer: codex\n")
        self.assertEqual(run(tmp, "run-state", "check", "TST-003", "--final").returncode, 1)
        import sys
        sys.path.insert(0, str(SCRIPT.resolve().parents[4] / "agents-core/lib"))
        import review_policy
        task = next((tmp / "docs/tasks_manager/_todos").glob("TST-003*"))
        decision = review_policy.resolve(code, tmp, caller="claude")
        report.write_text("Peer: codex (model test), role reviewer\n## Status: DONE\n## Verdict: PASS\n")
        review_policy.record(decision, report.parent, "quality", "codex", report, task)
        checked = run(tmp, "run-state", "check", "TST-003", "--final")
        self.assertEqual(checked.returncode, 0, checked.stderr)
        (code / "late.txt").write_text("repair after the review")
        self.assertEqual(run(tmp, "run-state", "check", "TST-003", "--final").returncode, 1)
    def test_phase_commits_are_checked_in_the_code_checkout(self):
        tmp = fresh(git=True); code = fresh(git=True)
        subprocess.run(["git", "-C", str(code), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "code only"], check=True)
        sha = subprocess.run(["git", "-C", str(code), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.assertNotEqual(subprocess.run(["git", "-C", str(tmp), "cat-file", "-e", sha + "^{commit}"]).returncode, 0)
        run(tmp, "run-state", "init", "TST-003", "--code-repo", str(code))
        s = (tmp / STATE).read_text().replace("| 1 | pending | 0 | — | — | — | 0 | — | — |", f"| 1 | committed | 1 | PASS | PASS | n/a | 0 | {sha} | — |")
        (tmp / STATE).write_text(s)
        self.assertEqual(run(tmp, "run-state", "check", "TST-003").returncode, 0)  # exists only in the code repo
        (tmp / STATE).write_text(s.replace(f"code_repo: {code}\n", ""))
        c = run(tmp, "run-state", "check", "TST-003"); self.assertEqual(c.returncode, 1); self.assertIn("does not exist", c.stderr)
    def test_final_check_needs_every_required_sibling_repo(self):
        tmp = fresh(git=True); run(tmp, "run-state", "init", "TST-003")
        task = next((tmp / "docs/tasks_manager/_todos").glob("TST-003*"))
        area = next(x for x in task.read_text().splitlines() if x.startswith("| Area")).split("|")[2].strip()
        (tmp / ".config").mkdir(exist_ok=True); (tmp / ".local").mkdir(exist_ok=True)
        rows = "".join(f"| {r} | yes | x | main | main | ask | {area} | |\n" for r in ("hub", "demo-service", "console"))
        (tmp / ".config/repos.project.md").write_text("| Repo | Required | Role | Default branch | Integration branch | Work mode | Areas | Notes |\n|---|---|---|---|---|---|---|---|\n" + rows)
        (tmp / ".local/repos.map").write_text(f"hub: {tmp}\n")
        self.assertEqual(run(tmp, "run-state", "check", "TST-003").returncode, 0)  # mid-run: arm already said it
        c = run(tmp, "run-state", "check", "TST-003", "--final")
        self.assertEqual(c.returncode, 1); self.assertIn("says nothing about console", c.stderr)
        task.write_text(task.read_text().replace("| Area", "| Unchanged repos | console: read src/texts.json |\n| Area", 1))
        c = run(tmp, "run-state", "check", "TST-003", "--final"); self.assertEqual(c.returncode, 0, c.stderr)
    def test_final_check_fails_closed_on_a_bad_code_repo(self):
        tmp = fresh(git=True); run(tmp, "run-state", "init", "TST-003", "--code-repo", str(tmp / "no-such-dir"))
        sha = subprocess.run(["git", "-C", str(tmp), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        s = (tmp / STATE).read_text().replace("| 1 | pending | 0 | — | — | — | 0 | — | — |", f"| 1 | committed | 1 | PASS | PASS | n/a | 0 | {sha} | — |")
        (tmp / STATE).write_text(s)
        self.assertEqual(run(tmp, "run-state", "check", "TST-003").returncode, 0)  # mid-run: warning only
        c = run(tmp, "run-state", "check", "TST-003", "--final")
        self.assertEqual(c.returncode, 1); self.assertIn("not a git checkout", c.stderr)
class QualifiedRunState(unittest.TestCase):
    def setUp(self):
        self.hub = fresh(git=True)
        self.addCleanup(shutil.rmtree, self.hub)
        self.first = self.hub / "first-worktree"
        self.second = self.hub / "second-worktree"
        self.task = next((self.hub / "docs/tasks_manager/_todos").glob("TST-003*"))
        self.task.write_text(self.task.read_text().replace("demo-service", "edge, navigator, unused"))
        self.map = self.hub / ".local/repos.map"
        self.map.parent.mkdir()
        self.map.write_text(f"edge: {self.first}\nnavigator: {self.second}\n")
        (self.hub / ".gitignore").write_text(".local/\n*-worktree/\n")
        for code in (self.first, self.second):
            code.mkdir()
            self.git(code, "init", "-q")
            self.git(code, "config", "user.name", "test")
            self.git(code, "config", "user.email", "test@local")
            self.git(code, "commit", "-qm", code.name, "--allow-empty")
        (self.first / ".agents").mkdir()
        (self.first / ".agents/review-policy.json").write_text(
            '{"version":1,"sensitive":[{"path":"critical","gates":{"phase":{"perspectives":["quality"]}}},'
            '{"path":"final-critical","gates":{"final":{"perspectives":["quality"]}}}]}')
        self.git(self.first, "add", ".agents")
        self.git(self.first, "commit", "-qm", "edge policy")
        self.edge_base = self.git(self.first, "rev-parse", "HEAD")
        p = run(self.hub, "run-state", "init", "TST-003", "--code-repo", str(self.second), "--runtime", "claude")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.state = self.hub / STATE
        self.edge = self.commit(self.first, "critical")
        self.navigator = self.commit(self.second, "navigator")
        state = self.state.read_text() + f"Note: Code base edge {self.edge_base}\n"
        for n, commit in enumerate((f"edge@{self.edge}", f"navigator@{self.navigator}"), 1):
            row = f"| {n} | pending | 0 | — | — | — | 0 | — | — |"
            state = state.replace(row, f"| {n} | committed | 1 | PASS | PASS | n/a | 0 | {commit} | — |")
        self.state.write_text(state)

    @staticmethod
    def git(code, *args):
        return subprocess.run(["git", "-C", str(code), *args], check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, code, name):
        (code / name).write_text(name)
        self.git(code, "add", name)
        self.git(code, "commit", "-qm", name)
        return self.git(code, "rev-parse", "--short", "HEAD")

    def check(self, *args):
        return run(self.hub, "run-state", "check", "TST-003", *args)

    def test_wrong_repository_and_missing_checkouts(self):
        self.assertEqual(self.check().returncode, 0)
        valid = self.state.read_text()
        self.state.write_text(valid.replace("edge@" + self.edge, "edge@" + self.navigator))
        for args in ((), ("--final",)):
            result = self.check(*args)
            self.assertEqual(result.returncode, 1)
            self.assertIn(f"phase 1 commit edge@{self.navigator} does not exist", result.stderr)
        self.state.write_text(valid)
        self.map.write_text(f"navigator: {self.second}\n")
        for args in ((), ("--final",)):
            result = self.check(*args)
            self.assertEqual(result.returncode, 1)
            self.assertIn(f"phase 1 commit edge@{self.edge} not verified", result.stderr)
            self.assertIn(".local/repos.map", result.stderr)
        self.map.write_text(f"edge: {self.first}-missing\nnavigator: {self.second}\n")
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"{self.first}-missing is not a git repository", result.stderr)

    def test_stale_diverged_and_misordered_phase_history_blocks_final(self):
        self.git(self.first, "checkout", "-q", "--detach", self.edge_base)
        tip = self.commit(self.first, "final-critical")
        original = self.state.read_text().replace("edge@" + self.edge, "edge@" + tip)
        self.state.write_text(original)
        self.assertIn("edge final lacks current passing evidence for quality", self.check("--final").stderr)
        for ref in (self.edge_base, self.edge):
            self.git(self.first, "checkout", "-q", "--detach", ref)
            result = self.check("--final")
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertIn(f"edge HEAD does not contain phase 1 commit {tip}", result.stderr)
        self.git(self.first, "checkout", "-q", "--detach", tip)
        later = self.commit(self.first, "later")
        self.state.write_text(original.replace("edge@" + tip, "edge@" + later).replace(
            "| 3 | pending | 0 | — | — | — | 0 | — | — |",
            f"| 3 | committed | 1 | PASS | PASS | n/a | 0 | edge@{tip} | — |"))
        result = self.check("--final")
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"edge phase 3 commit {tip} does not descend from {later}", result.stderr)

    def test_linked_code_checkout_supplies_final_inputs_for_its_mapped_repository(self):
        # The map identifies the Git repository; the run explicitly identifies its active worktree.
        linked = self.hub / "linked-worktree"
        self.git(self.second, "worktree", "add", "-q", "--detach", str(linked), self.navigator)
        self.git(self.second, "checkout", "-q", "--detach", self.navigator + "^")
        state = self.state.read_text().replace(f"code_repo: {self.second}", f"code_repo: {linked}")
        state = state.replace(f"1 | committed | 1 | PASS | PASS | n/a | 0 | edge@{self.edge}",
                              "1 | pending | 0 | — | — | — | 0 | —")
        self.state.write_text(state)
        result = self.check("--final")
        self.assertEqual(result.returncode, 0, result.stderr)

        # A clone of the same history has its own Git directory and cannot stand in for the mapped checkout.
        clone = self.hub / "clone-worktree"
        self.git(self.hub, "clone", "-q", str(self.second), str(clone))
        self.git(clone, "checkout", "-q", "--detach", self.navigator)
        self.state.write_text(state.replace(f"code_repo: {linked}", f"code_repo: {clone}")
                              + f"Note: Code base navigator {self.git(self.second, 'rev-parse', 'HEAD')}\n")
        result = self.check("--final")
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"navigator HEAD does not contain phase 2 commit {self.navigator}", result.stderr)

    def test_phase_and_final_reviews_follow_each_checkout(self):
        import sys
        sys.path.insert(0, str(SCRIPT.resolve().parents[4] / "agents-core/lib"))
        import review_policy

        self.git(self.first, "config", "agents.peerRequired", "true")
        result = self.check("--final")
        self.assertEqual(result.returncode, 1)
        self.assertIn("phase 1 lacks current evidence for quality", result.stderr)
        self.assertIn("edge final lacks current passing evidence for provider:peer", result.stderr)
        self.assertIn("edge closeout lacks current passing evidence for provider:peer", result.stderr)

        phase_dir = self.state.parent / "phase-1"
        phase_dir.mkdir()
        phase = review_policy.resolve(self.first, self.hub, code_rev=self.edge_base, caller="claude", gate="phase")
        report = phase_dir / "quality.md"
        report.write_text("## Status: DONE\n## Verdict: PASS\n")
        review_policy.record(phase, phase_dir, "quality", "claude", report, self.task)

        # A second edge phase follows a navigator commit. Only the first edge phase touched "critical".
        tip = self.commit(self.first, "readme")
        self.state.write_text(self.state.read_text().replace(
            "| 3 | pending | 0 | — | — | — | 0 | — | — |",
            f"| 3 | committed | 1 | PASS | PASS | n/a | 0 | edge@{tip} | — |"))
        report = self.state.parent / "peer.md"
        report.write_text("Peer: codex (model test), role reviewer\n## Status: DONE\n## Verdict: PASS\n")
        final = review_policy.resolve(self.first, self.hub, code_rev=self.edge_base, caller="claude",
                                      paths=review_policy.changed_paths(self.first, self.edge_base))
        review_policy.record(final, self.state.parent, "quality", "codex", report, self.task)
        result = self.check("--final")
        self.assertEqual(result.returncode, 0, result.stderr)
        (self.first / "readme").write_text("late edit")
        self.assertIn("edge final lacks current passing evidence for provider:peer", self.check("--final").stderr)

class CodeCheckout(unittest.TestCase):
    def test_code_repo_relative_absolute_and_unset(self):
        import sys; sys.path.insert(0, str(SCRIPT.parent)); import task_brief
        hub = pathlib.Path("/hub")
        self.assertEqual(task_brief.code_checkout({}, hub), hub)
        self.assertEqual(task_brief.code_checkout({"code_repo": "../code"}, hub), hub / "../code")
        self.assertEqual(task_brief.code_checkout({"code_repo": "/srv/code"}, hub), pathlib.Path("/srv/code"))
    def test_out_stays_inside_the_run_folders(self):
        tmp = fresh(); (tmp / "docs/tasks_manager/_runs").mkdir(parents=True, exist_ok=True)
        ok = run(tmp, "brief", "TST-003", "--phase", "1", "--out", str(tmp / "docs/tasks_manager/_runs/TST-003/b.md"))
        self.assertEqual(ok.returncode, 0, ok.stderr)
        guard = tmp / "guard"; guard.mkdir(); (guard / "sess").write_text("marker\n")
        (tmp / "docs/tasks_manager/_runs/link").symlink_to(guard)  # a symlinked parent escaping the run folder
        for bad in (str(guard / "sess"), str(tmp / "elsewhere.md"), str(tmp / "docs/tasks_manager/_runs/link/sess"),
                    str(tmp / "docs/tasks_manager/_runs/link/new.md"), str(tmp / "docs/tasks_manager/_runs/../x.md"),
                    str(tmp / ".git/hooks/pre-commit")):
            p = run(tmp, "brief", "TST-003", "--phase", "1", "--out", bad, "--force")
            self.assertEqual(p.returncode, 2, bad); self.assertIn("--out must name a file under", p.stderr)
        self.assertEqual((guard / "sess").read_text(), "marker\n"); self.assertFalse((guard / "new.md").exists())
        verdict = tmp / "docs/tasks_manager/_runs/TST-003/review-spec.md"; verdict.write_text("## Verdict: FAIL\n")
        p = run(tmp, "brief", "TST-003", "--phase", "1", "--out", str(verdict), "--force")
        self.assertEqual(p.returncode, 2, p.stderr); self.assertEqual(verdict.read_text(), "## Verdict: FAIL\n")
        again = run(tmp, "brief", "TST-003", "--phase", "1", "--out", str(tmp / "docs/tasks_manager/_runs/TST-003/b.md"), "--force")
        self.assertEqual(again.returncode, 0, again.stderr)  # a brief is still replaceable
    def test_out_accepts_local_and_refuses_a_local_symlink_out(self):
        tmp = fresh(); away = pathlib.Path(tempfile.mkdtemp())
        ok = run(tmp, "brief", "TST-003", "--phase", "1", "--out", str(tmp / ".local/threads/b.md"))
        self.assertEqual(ok.returncode, 0, ok.stderr); self.assertTrue((tmp / ".local/threads/b.md").is_file())
        shutil.rmtree(tmp / ".local"); (tmp / ".local").symlink_to(away)
        p = run(tmp, "brief", "TST-003", "--phase", "1", "--out", str(tmp / ".local/b.md"))
        self.assertEqual(p.returncode, 2, p.stderr); self.assertFalse(any(away.iterdir()))
    def test_out_refuses_a_runs_symlink_and_the_run_guard_dir(self):
        tmp = fresh(); away = pathlib.Path(tempfile.mkdtemp()); (tmp / "docs/tasks_manager").mkdir(parents=True, exist_ok=True)
        shutil.rmtree(tmp / "docs/tasks_manager/_runs", ignore_errors=True)
        (tmp / "docs/tasks_manager/_runs").symlink_to(away)  # the whole run folder is a link out of the checkout
        p = run(tmp, "brief", "TST-003", "--phase", "1", "--out", str(tmp / "docs/tasks_manager/_runs/TST-003/b.md"))
        self.assertEqual(p.returncode, 2, p.stderr); self.assertFalse(any(away.iterdir()))
        sys.path.insert(0, str(SCRIPT.parent)); import task_brief
        try:
            os.environ["AGENTS_RUN_GUARD_DIR"] = str(tmp / "docs/_plans/_runs/guard")
            self.assertIn("--out must", task_brief.out_refusal(tmp / "docs/_plans/_runs/guard/sess", tmp))
        finally:
            del os.environ["AGENTS_RUN_GUARD_DIR"]

    def test_run_state_init_records_a_branch_it_can_call_the_runs_own_and_no_other(self):
        tmp = fresh(git=True); git = lambda *a: subprocess.run(["git", "-C", str(tmp), *a], check=True)
        git("update-ref", "refs/remotes/origin/shared", "HEAD")
        def made(branch):
            p = run(tmp, "run-state", "init", "TST-003", "--branch", branch, "--force"); self.assertEqual(p.returncode, 0, p.stderr)
            return [ln for ln in (tmp / STATE).read_text().splitlines() if ln.startswith("Created:")]
        self.assertEqual(made("feat/own"), [f"Created: feat/own {os.path.realpath(tmp / '.git')}"])
        self.assertEqual(run(tmp, "run-state", "check", "TST-003").returncode, 0)
        self.assertEqual(run(tmp, "run-state", "set", "TST-003", "--line", "Created: x /y").returncode, 2)
        self.assertEqual([made(b) for b in ("shared", "main")], [[], []])

    def test_run_state_init_refuses_an_option_like_base_and_tree_patch_cannot_write(self):
        tmp = fresh(git=True); victim = tmp / "victim"; victim.write_text("keep\n")
        p = run(tmp, "run-state", "init", "TST-003", "--base", "x", "--branch", "b")
        self.assertEqual(p.returncode, 0, p.stderr); (tmp / STATE).unlink()
        p = run(tmp, "run-state", "init", "TST-003", f"--base=--output={victim}", "--force")
        self.assertEqual(p.returncode, 2, p.stderr); self.assertFalse((tmp / STATE).exists())
        # a hand-written state.md reaches tree_patch: git must read the value as a revision, not as --output=
        sys.path.insert(0, str(SCRIPT.parents[4] / "agents-core/lib")); import task_run
        tree = subprocess.run(["git", "-C", str(tmp), "rev-parse", "HEAD^{tree}"], capture_output=True, text=True).stdout.strip()
        task_run.tree_patch(tmp, tree, f"--output={victim}", "docs/tasks_manager/_runs", pathlib.Path("o"), f"--output={victim}")
        self.assertEqual(victim.read_text(), "keep\n")
    def test_final_review_git_calls_never_read_a_revision_as_an_option(self):
        tmp = fresh(git=True); victim = tmp / "victim"; victim.write_text("keep\n")
        lib = SCRIPT.parents[4] / "agents-core/lib"; sys.path.insert(0, str(lib))
        import task_run, task_run_final
        opt = f"--output={victim}"

        class R:
            repo, runs_rel, reports_rel = tmp, "docs/tasks_manager/_runs/X", "docs/tasks_manager/_reports"
            task_rel, provider_profile = "docs/tasks_manager/_todos/X.md", None
            def objective_path(self): return tmp / "docs/tasks_manager/_objectives/X.json"
            def git(self, *a): return task_run.sh(["git", *a], tmp)
            def write_output(self, path, text): pass
            def policy(self, *a): return {}
            def check_final_capabilities(self, decision): pass
        r = R()
        tree = subprocess.run(["git", "-C", str(tmp), "rev-parse", "HEAD^{tree}"], capture_output=True, text=True).stdout.strip()
        state = type("S", (), {"front": {"base_rev": opt}})()
        for call in (lambda: task_run_final.checked_patch(r, opt, tree, []), lambda: task_run_final.package(r, opt, tmp / "d"),
                     lambda: task_run_final.current_policy(r, state)):
            try:
                call()
            except Exception:
                pass  # git refuses the value; what matters is that it wrote nothing
            self.assertEqual(victim.read_text(), "keep\n")
        # the two calls inside long methods are not reachable alone: they must keep the option terminator
        final = (lib / "task_run_final.py").read_text(); run = (lib / "task_run.py").read_text()
        self.assertIn('"diff", "--binary", "--end-of-options", before, tree,', final)
        self.assertIn('self.git("diff", "--name-only", "--end-of-options", state.front["base_rev"])', run)
if __name__ == "__main__": unittest.main()
