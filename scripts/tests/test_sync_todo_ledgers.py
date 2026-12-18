import subprocess, shutil, tempfile, unittest, pathlib
SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "plugins/agents-tasks/skills/task-ledger/scripts/sync_todo_ledgers.py"
FIX = pathlib.Path(__file__).resolve().parent / "fixtures"
def run(fixture, *args):
    tmp = pathlib.Path(tempfile.mkdtemp()); shutil.copytree(FIX / fixture, tmp, dirs_exist_ok=True)
    p = subprocess.run(["python3", str(SCRIPT), "--root", str(tmp), *args], capture_output=True, text=True)
    return p, tmp
def backlog(wip, updated, ideas, captured):
    """A copy of ledger-minimal plus `wip` in_progress tasks and `ideas` new inbox ideas."""
    tmp = pathlib.Path(tempfile.mkdtemp()); shutil.copytree(FIX / "ledger-minimal", tmp, dirs_exist_ok=True)
    tm = tmp / "docs/tasks_manager"
    (tm / "_todos/TST-002-C_oversized-execution-log.md").unlink()
    source = (tm / "_todos/TST-001-F_minimal-metadata-task.md").read_text()
    for n in range(wip):
        text = source.replace("TST-001", f"TST-01{n}").replace("| open  ", "| in_progress")
        text = text.replace("| Updated  | 2026-08-10T09:00:00", f"| Updated  | {updated}T09:00:00")
        (tm / f"_todos/TST-01{n}-F_minimal-metadata-task.md").write_text(text)
    (tm / "_inbox").mkdir(exist_ok=True)
    for n in range(1, ideas + 1):
        (tm / f"_inbox/I-{n:03d}_idea.md").write_text(
            f"| Field | Value |\n|---|---|\n| Inbox ID | I-{n:03d} |\n| Captured | {captured}T09:00:00 |\n"
            f"| Area | tst |\n| Status | new |\n\n## Idea {n}\n")
    return tmp
def sync(tmp, today, *args):
    return subprocess.run(["python3", str(SCRIPT), "--root", str(tmp), *args], capture_output=True, text=True,
                          env={**__import__("os").environ, "AT_TODAY": today})
class Ledger(unittest.TestCase):
    def test_legacy_full_table_checks_clean(self):
        p, _ = run("ledger-legacy", "--check"); self.assertEqual(p.returncode, 0, p.stderr)
    def test_minimal_table_checks_clean(self):
        p, _ = run("ledger-minimal", "--check"); self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("missing Owner", p.stderr); self.assertNotIn("missing Last executed", p.stderr)
    def test_oversized_log_warns(self):
        p, _ = run("ledger-minimal", "--check"); self.assertIn("execution log exceeds 200 lines", p.stderr)
    def test_rotate_log_moves_body_and_leaves_pointer(self):
        p, tmp = run("ledger-minimal", "rotate-log", "TST-002")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue((tmp / "docs/tasks_manager/_logs/TST-002.md").exists())
        task = next((tmp / "docs/tasks_manager/_todos").glob("TST-002-*.md")).read_text()
        self.assertIn("_logs/TST-002.md", task); self.assertLess(task.count("\n"), 120)
    def test_rotate_log_is_idempotent(self):
        p1, tmp = run("ledger-minimal", "rotate-log", "TST-002")
        self.assertEqual(p1.returncode, 0, p1.stderr)
        log_path = tmp / "docs/tasks_manager/_logs/TST-002.md"
        lines_after_first = log_path.read_text().count("\n")
        p2 = subprocess.run(
            ["python3", str(SCRIPT), "--root", str(tmp), "rotate-log", "TST-002"],
            capture_output=True, text=True,
        )
        self.assertEqual(p2.returncode, 0, p2.stderr)
        lines_after_second = log_path.read_text().count("\n")
        self.assertEqual(lines_after_first, lines_after_second)
        self.assertEqual(log_path.read_text().count("# Execution log — TST-002"), 1)
        task = next((tmp / "docs/tasks_manager/_todos").glob("TST-002-*.md")).read_text()
        self.assertEqual(task.count("See [_logs/TST-002.md]"), 1)
    def test_rotate_all_moves_only_oversized_logs(self):
        p, tmp = run("ledger-minimal", "rotate-log", "--all")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("rotated 1 execution log(s)", p.stdout)
        logs = sorted(x.name for x in (tmp / "docs/tasks_manager/_logs").glob("*.md"))
        self.assertEqual(logs, ["TST-002.md"])
        p2 = subprocess.run(["python3", str(SCRIPT), "--root", str(tmp), "rotate-log", "--all"],
                            capture_output=True, text=True)
        self.assertEqual(p2.returncode, 0, p2.stderr)
        self.assertIn("rotated 0 execution log(s)", p2.stdout)
    def test_sync_rotates_oversized_logs(self):
        p, tmp = run("ledger-minimal")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue((tmp / "docs/tasks_manager/_logs/TST-002.md").exists())
        self.assertNotIn("execution log exceeds", p.stderr)
        p2 = subprocess.run(["python3", str(SCRIPT), "--root", str(tmp), "--check"],
                            capture_output=True, text=True)
        self.assertEqual(p2.returncode, 0, p2.stderr)
        self.assertNotIn("execution log exceeds", p2.stderr)
    def test_check_never_rotates(self):
        p, tmp = run("ledger-minimal", "--check")
        self.assertIn("at ledger rotate-log TST-002, or --all", p.stderr)
        self.assertFalse((tmp / "docs/tasks_manager/_logs").exists())
        p2 = subprocess.run(["python3", str(SCRIPT), "--root", str(tmp), "--check", "rotate-log", "--all"],
                            capture_output=True, text=True)
        self.assertEqual(p2.returncode, 2)
        self.assertFalse((tmp / "docs/tasks_manager/_logs").exists())
    def test_backlog_health_is_quiet_on_a_small_fresh_backlog(self):
        tmp = backlog(wip=2, updated="2026-08-10", ideas=3, captured="2026-08-05")
        p = sync(tmp, "2026-08-20")
        self.assertEqual(p.returncode, 0, p.stderr)
        for needle in ("untriaged", "in_progress at once", "not updated for more than"):
            self.assertNotIn(needle, p.stderr)
    def test_backlog_health_warns_on_stale_inbox_wip_and_stalled_work(self):
        tmp = backlog(wip=6, updated="2026-08-10", ideas=3, captured="2026-08-05")
        p = sync(tmp, "2026-10-01")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("inbox holds 3 untriaged idea(s), oldest I-001 captured 57 days ago", p.stderr)
        self.assertIn("agents-tasks:triage-inbox", p.stderr)
        self.assertIn("6 tasks are in_progress at once, more than 5", p.stderr)
        self.assertIn("6 in_progress task(s) not updated for more than 30 days, oldest first: TST-010, TST-011, TST-012",
                      p.stderr)
        check = sync(tmp, "2026-10-01", "--check")
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertIn("in_progress at once", check.stderr)
    def test_backlog_health_counts_a_large_fresh_inbox(self):
        tmp = backlog(wip=0, updated="2026-08-10", ideas=21, captured="2026-08-19")
        p = sync(tmp, "2026-08-20")
        self.assertIn("inbox holds 21 untriaged idea(s), oldest I-001 captured 1 days ago", p.stderr)
        self.assertNotIn("in_progress", p.stderr)
    def test_missing_harvest_is_warning_not_error(self):
        # ledger-legacy has a second archived task without harvest section
        p, _ = run("ledger-legacy", "--check"); self.assertEqual(p.returncode, 0); self.assertIn("Completion harvest", p.stderr)
    def test_wayfinder_map_checks_clean(self):
        p, _ = run("wayfinder-map", "--check"); self.assertEqual(p.returncode, 0, p.stderr)
    def test_wayfinder_ticket_rows_do_not_override_task_metadata(self):
        # The tickets index says claimed/resolved; the task itself must stay open with 1/3 phases,
        # because ticket rows lead with a `Ticket` column and ticket bodies use `###`, not `####`.
        p, tmp = run("wayfinder-map"); self.assertEqual(p.returncode, 0, p.stderr)
        row = [l for l in (tmp / "docs/tasks_manager/_active.md").read_text().splitlines() if "TST-003" in l][0]
        self.assertIn("| open |", row); self.assertIn("| 1/3 |", row)
    def test_run_dir_for_archived_task_warns(self):
        p, _ = run("ledger-legacy", "--check"); self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("_runs/TST-002 outlives archived task TST-002", p.stderr)
    def test_run_dir_for_active_task_is_silent(self):
        p, _ = run("ledger-minimal", "--check"); self.assertNotIn("_runs/TST-001", p.stderr)
    def test_run_dir_without_task_warns(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); shutil.copytree(FIX / "ledger-minimal", tmp, dirs_exist_ok=True)
        (tmp / "docs/tasks_manager/_runs/TST-099").mkdir()
        p = subprocess.run(["python3", str(SCRIPT), "--root", str(tmp), "--check"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr); self.assertIn("_runs/TST-099 has no matching task", p.stderr)
    def test_dropped_step_counts_as_resolved(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); shutil.copytree(FIX / "ledger-minimal", tmp, dirs_exist_ok=True)
        f = tmp / "docs/tasks_manager/_todos/TST-001-F_minimal-metadata-task.md"
        f.write_text(f.read_text().replace("- [ ] Nothing to do", "- [~] Dropped: Nothing to do"))
        p = subprocess.run(["python3", str(SCRIPT), "--root", str(tmp)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        row = [l for l in (tmp / "docs/tasks_manager/_active.md").read_text().splitlines() if "TST-001" in l][0]
        self.assertIn("| 1/1 |", row)
    def test_sync_writes_ledgers(self):
        p, tmp = run("ledger-minimal"); self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("TST-001", (tmp / "docs/tasks_manager/_active.md").read_text())
def phased(tmp, *phases, execution=""):
    """Rewrite TST-001 of a ledger-minimal copy with one `#### ` phase per (files, after) pair (after None: no line)."""
    f = tmp / "docs/tasks_manager/_todos/TST-001-F_minimal-metadata-task.md"
    body = (execution + "\n\n" if execution else "") + "\n".join(
        f"#### Phase {n}: p{n}\n\nFiles: {files}\n" + (f"After: {after}\n" if after is not None else "") + "\n- [ ] x\n"
        for n, (files, after) in enumerate(phases, 1))
    f.write_text(f.read_text().replace("#### Phase 1: Only phase\n\n- [ ] Nothing to do; this is fixture data\n", body))
    return f.read_text()
class Waves(unittest.TestCase):
    def setUp(self):
        import sys; sys.path.insert(0, str(SCRIPT.parent)); import task_waves; self.w = task_waves
        self.tmp = pathlib.Path(tempfile.mkdtemp()); shutil.copytree(FIX / "ledger-minimal", self.tmp, dirs_exist_ok=True)
    def check(self):
        return subprocess.run(["python3", str(SCRIPT), "--root", str(self.tmp), "--check"], capture_output=True, text=True).stderr
    def test_missing_execution_and_after_lines_warn(self):
        phased(self.tmp, ("src/a.py", "none"), ("src/b.py", None))
        err = self.check()
        self.assertIn("phase(s) 2 have no `After:` line", err)
        self.assertIn("no `Execution:` line under `### Phases` (computed: Execution: sequential", err)
    def test_disjoint_fences_are_one_wave_and_a_matching_line_is_quiet(self):
        line = "Execution: parallel (waves: 1: P1, P2, P3)"
        text = phased(self.tmp, ("src/a.py", "none"), ("src/b.py", "none"), ("docs/c.md", "none"), execution=line)
        self.assertEqual(self.w.phase_waves(text)["waves"], [[1, 2, 3]])
        self.assertEqual(self.w.execution_line([[1, 2, 3]]), line)
        self.assertNotIn("TST-001", self.check())
        self.setUp(); phased(self.tmp, ("src/a.py", "none"), ("src/b.py", "1"), execution="Execution: parallel (waves: 1: P1, P2)")
        self.assertIn("waves differ", self.check())
    def test_a_shared_file_starts_in_the_same_wave_and_orders_the_merge(self):
        text = phased(self.tmp, ("src/a.py, src/shared", "none"), ("src/shared/x.py", "none"), ("src/c.py", "2"))
        info = self.w.phase_waves(text)
        self.assertEqual(info["waves"], [[1, 2], [3]])
        self.assertEqual(info["merge"], [(1, 2, "src/shared")])
        out = subprocess.run(["python3", str(SCRIPT.parent / "task_brief.py"), "--root", str(self.tmp), "waves", "TST-001"],
                             capture_output=True, text=True).stdout
        self.assertIn("merge order: P1 before P2", out); self.assertIn("Execution: parallel (waves: 1: P1, P2; 2: P3)", out)
    def test_refill_lists_units_whose_dependencies_are_done_and_not_started(self):
        phased(self.tmp, ("src/a.py", "none"), ("src/b.py", "none"), ("src/c.py", "1"), ("src/d.py", "1, 2"))
        def ready(*flags):
            r = subprocess.run(["python3", str(SCRIPT.parent / "task_brief.py"), "--root", str(self.tmp), "waves", "TST-001", *flags],
                               capture_output=True, text=True)
            return r.returncode, r.stdout.strip()
        self.assertEqual(ready("--done", "P1"), (0, "ready: P2, P3"))
        self.assertEqual(ready("--done", "1", "--running", "P2"), (0, "ready: P3"))
        self.assertEqual(ready("--done", "P1,P2", "--running", "P3"), (0, "ready: P4"))
        self.assertEqual(ready("--done", "P1,P2,P3,P4"), (0, "ready: none"))
        self.assertEqual(ready("--done", "P9")[0], 2)
    def test_refill_parses_flags_in_any_order_parks_units_and_rejects_a_bad_graph(self):
        phased(self.tmp, ("src/a.py", "none"), ("src/b.py", "none"), ("src/c.py", "1"), ("src/d.py", "1, 2"))
        def ready(*flags):
            r = subprocess.run(["python3", str(SCRIPT.parent / "task_brief.py"), "--root", str(self.tmp), "waves", "TST-001", *flags],
                               capture_output=True, text=True)
            return r.returncode, r.stdout.strip()
        self.assertEqual(ready("--running", "P2", "--done=P1"), (0, "ready: P3"))
        self.assertEqual(ready("--running", "P1"), (0, "ready: P2"))
        self.assertEqual(ready("--done", ""), (0, "ready: P1, P2"))
        self.assertEqual(ready("--done", "none"), (0, "ready: P1, P2"))
        self.assertEqual(ready("--done", "P1", "--parked", "P3"), (0, "ready: P2"))
        self.assertEqual(ready("--done", "P1", "--parked", "P2"), (0, "ready: P3"))  # P4 stays blocked by parked P2
        self.setUp(); phased(self.tmp, ("src/a.py", "9"), ("src/b.py", "none"))
        self.assertEqual(ready("--done", "P2")[0], 1)
    def test_refill_counts_an_archived_child_as_done(self):
        todos = self.tmp / "docs/tasks_manager/_todos"; src = (todos / "TST-001-F_minimal-metadata-task.md").read_text()
        for n, blocked, folder in ((5, "", "_todos_archived"), (6, "| Blocked by | TST-005 |\n", "_todos"), (7, "", "_todos")):
            (self.tmp / "docs/tasks_manager" / folder / f"TST-00{n}-F_child.md").write_text(src.replace("TST-001", f"TST-00{n}").replace(
                "| Source   | add-task             |\n", f"| Source   | add-task             |\n| Parent | TST-001 |\n{blocked}"))
        r = subprocess.run(["python3", str(SCRIPT.parent / "task_brief.py"), "--root", str(self.tmp), "waves", "TST-001", "--done", "TST-005"],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ready: TST-006, TST-007"), r.stderr)
        arch = self.tmp / "docs/tasks_manager/_todos_archived/TST-005-F_child.md"
        arch.write_text(arch.read_text().replace("| Parent | TST-001 |\n", "| Parent | TST-001 |\n| Status | cancelled |\n"))
        r = subprocess.run(["python3", str(SCRIPT.parent / "task_brief.py"), "--root", str(self.tmp), "waves", "TST-001", "--done", "none"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout)  # a child blocked by a cancelled one is never offered as ready
        self.assertIn("TST-006 (blocked by cancelled TST-005)", r.stderr)
    def test_a_parent_with_two_children_needs_the_line(self):
        todos = self.tmp / "docs/tasks_manager/_todos"; src = (todos / "TST-001-F_minimal-metadata-task.md").read_text()
        for n, blocked in ((5, ""), (6, "| Blocked by | TST-005 |\n")):
            (todos / f"TST-00{n}-F_child.md").write_text(src.replace("TST-001", f"TST-00{n}").replace(
                "| Source   | add-task             |\n", f"| Source   | add-task             |\n| Parent | TST-001 |\n{blocked}"))
        err = self.check()
        self.assertIn("TST-001-F_minimal-metadata-task.md': no `Execution:` line under `### Phases` (computed: Execution: sequential", err)
        self.assertEqual(self.w.child_waves({"TST-005": [], "TST-006": ["TST-005"], "TST-007": []}), [["TST-005", "TST-007"], ["TST-006"]])
if __name__ == "__main__": unittest.main()
