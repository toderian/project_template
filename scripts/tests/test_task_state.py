import os, pathlib, subprocess, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_task_brief import SCRIPT, STATE, fresh, run

CORE = pathlib.Path(__file__).resolve().parents[2] / "plugins/agents-core/lib"
TASK = "docs/tasks_manager/_todos"
ENV = {**os.environ, "AT_CORE_LIB": str(CORE)}


def at_task(tmp, *args):
    return subprocess.run(["python3", str(SCRIPT), "--root", str(tmp), *args], capture_output=True, text=True, env=ENV)


def task_text(tmp):
    return next((tmp / TASK).glob("TST-003*.md")).read_text()


class TaskState(unittest.TestCase):
    def setUp(self):
        self.tmp = fresh(git=True)
        run(self.tmp, "run-state", "init", "TST-003")

    def check_ok(self):
        c = at_task(self.tmp, "run-state", "check", "TST-003")
        self.assertEqual(c.returncode, 0, c.stderr)

    def test_set_then_check_and_show(self):
        sha = subprocess.run(["git", "-C", str(self.tmp), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        p = at_task(self.tmp, "run-state", "set", "TST-003", "--phase", "1", "--status", "committed", "--verdict", "PASS",
                    "--commit", sha, "--note", "first done", "--current-phase", "2")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(f"| 1 | committed | 0 | PASS | PASS | — | 0 | {sha} | — |", p.stdout)
        self.check_ok()
        s = (self.tmp / STATE).read_text()
        self.assertIn("current_phase: 2", s)
        self.assertTrue(s.rstrip().endswith("Note: first done"))
        out = at_task(self.tmp, "run-state", "show", "TST-003").stdout
        self.assertIn("Next: phase 2 (pending)", out)
        self.assertIn("Note=2", out)  # the init note and the new one

    def test_set_refusals_leave_file_untouched(self):
        before = (self.tmp / STATE).read_text()
        for args in (["--phase", "1", "--status", "flying"], ["--phase", "9", "--status", "fixing"],
                     ["--phase", "1", "--spec", "MAYBE"], ["--phase", "1", "--commit", "deadbeef", "--status", "committed"],
                     ["--phase", "1", "--line", "Random: text"], ["--status", "fixing"]):
            p = at_task(self.tmp, "run-state", "set", "TST-003", *args)
            self.assertEqual(p.returncode, 2, (args, p.stderr))
            self.assertEqual(len(p.stderr.strip().splitlines()), 1, p.stderr)
        self.assertIn("pending, implementing", at_task(self.tmp, "run-state", "set", "TST-003", "--phase", "1", "--status", "x").stderr)
        self.assertEqual((self.tmp / STATE).read_text(), before)

    def test_concurrent_sets_keep_every_row(self):
        procs = [subprocess.Popen(["python3", str(SCRIPT), "--root", str(self.tmp), "run-state", "set", "TST-003", "--phase", str(n),
                                   "--status", "implementing"], stdout=subprocess.DEVNULL, env=ENV) for n in (1, 2, 3, 1, 2, 3)]
        self.assertEqual([p.wait() for p in procs], [0] * 6)
        self.assertEqual((self.tmp / STATE).read_text().count("| implementing |"), 3)
        self.check_ok()

    def test_log_appends_in_order_inside_the_execution_log(self):
        for text in ("first line", "second line"):
            self.assertEqual(at_task(self.tmp, "log", "TST-003", text).returncode, 0)
        t = task_text(self.tmp)
        self.assertLess(t.index("## Execution log"), t.index("- first line"))
        self.assertLess(t.index("- first line"), t.index("- second line"))
        self.assertLess(t.index("- second line"), t.index("## Completion harvest"))
        self.assertEqual(at_task(self.tmp, "log", "TST-999", "x").returncode, 1)

    def test_tick_phase_criterion_acceptance_and_noop(self):
        p = at_task(self.tmp, "tick", "TST-003", "--phase", "1", "--criterion", "2")
        self.assertEqual(p.returncode, 0, p.stderr)
        t = task_text(self.tmp)
        self.assertIn("- [ ] Map current widget write paths", t)
        self.assertIn("- [x] List existing tests", t)
        self.assertEqual(at_task(self.tmp, "tick", "TST-003", "--phase", "1").returncode, 0)
        t = task_text(self.tmp)
        self.assertNotIn("- [ ] Map current", t)
        self.assertIn("- [ ] Add `WidgetValidator`", t)
        again = at_task(self.tmp, "tick", "TST-003", "--phase", "1")
        self.assertEqual((again.returncode, task_text(self.tmp)), (0, t))
        self.assertIn("already ticked", again.stdout)
        self.assertEqual(at_task(self.tmp, "tick", "TST-003", "--acceptance").returncode, 0)
        self.assertNotIn("- [ ] Malformed widgets", task_text(self.tmp))
        for args in (["--phase", "9"], ["--phase", "2", "--criterion", "7"], []):
            self.assertEqual(at_task(self.tmp, "tick", "TST-003", *args).returncode, 2, args)
        self.check_ok()

    def test_cells_are_escaped_and_control_characters_refused(self):
        before = (self.tmp / STATE).read_text()
        self.assertEqual(at_task(self.tmp, "run-state", "set", "TST-003", "--phase", "1", "--agent", "a|b").returncode, 0)
        self.assertIn("agent=a|b", at_task(self.tmp, "run-state", "show", "TST-003").stdout)
        self.assertEqual(at_task(self.tmp, "run-state", "set", "TST-003", "--phase", "1", "--status", "reviewing").returncode, 0)
        self.assertIn("a\\|b", (self.tmp / STATE).read_text())
        self.assertIn("agent=a|b", at_task(self.tmp, "run-state", "show", "TST-003").stdout)
        kept = (self.tmp / STATE).read_text()
        p = at_task(self.tmp, "run-state", "set", "TST-003", "--phase", "1", "--agent", "x\nNote: y")
        self.assertEqual(p.returncode, 2); self.assertEqual(len(p.stderr.strip().splitlines()), 1)
        self.assertEqual((self.tmp / STATE).read_text(), kept)
        self.assertNotEqual(before, kept)

    def test_ledger_stays_fresh_after_tick_and_log(self):
        sync = SCRIPT.parent / "sync_todo_ledgers.py"
        subprocess.run(["python3", str(sync), "--root", str(self.tmp)], check=True, capture_output=True)
        self.assertEqual(at_task(self.tmp, "tick", "TST-003", "--phase", "1").returncode, 0)
        self.assertEqual(at_task(self.tmp, "log", "TST-003", "a", "b\n## Evil").returncode, 0)
        self.assertIn("- a b ## Evil", task_text(self.tmp)); self.assertNotIn("\n## Evil", task_text(self.tmp))
        c = subprocess.run(["python3", str(sync), "--check", "--root", str(self.tmp)], capture_output=True, text=True)
        self.assertEqual(c.returncode, 0, c.stderr)

    def test_live_lock_bad_frontmatter_and_bad_id(self):
        lock = self.tmp / "docs/tasks_manager/_runs/TST-003/lock"
        lock.write_text(f"{os.getpid()} host now\n")
        p = at_task(self.tmp, "run-state", "set", "TST-003", "--phase", "1", "--status", "fixing")
        self.assertEqual(p.returncode, 2); self.assertIn("holds this run", p.stderr)
        lock.write_text("999999999 host now\n")
        self.assertEqual(at_task(self.tmp, "run-state", "set", "TST-003", "--phase", "1", "--status", "fixing").returncode, 0)
        (self.tmp / STATE).write_text("---\ntask: TST-003\n")
        self.assertEqual(at_task(self.tmp, "run-state", "show", "TST-003").returncode, 2)
        for cmd in (["log", "../x", "t"], ["tick", "../x", "--phase", "1"], ["run-state", "show", "../x"]):
            self.assertEqual(at_task(self.tmp, *cmd).returncode, 2, cmd)


if __name__ == "__main__":
    unittest.main()
