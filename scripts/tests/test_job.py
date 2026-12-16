"""`at job` and `at wait` (plugins/agents-core/lib/job.py): blocking waits with a timeout and a path fence."""
import json, os, pathlib, subprocess, tempfile, threading, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
AT = str(ROOT / "plugins/agents-core/bin/at")


class Job(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = pathlib.Path(self.tmp.name).resolve() / "jobs"
        self.env = {**os.environ, "AGENTS_JOB_DIR": str(self.dir)}
        self.addCleanup(lambda: self.at("job", "stop", "slow"))

    def at(self, *args, **kw):
        return subprocess.run([AT, *args], env=self.env, capture_output=True, text=True, timeout=30, **kw)

    def test_exit_code_and_tail_from_one_wait(self):
        r = self.at("job", "run", "--name", "a", "--", "sh", "-c", "echo hello; sleep 1; exit 3")
        self.assertEqual(r.returncode, 0)
        self.assertIn("job a pid ", r.stdout)
        w = self.at("job", "wait", "a")
        self.assertEqual(w.returncode, 3)
        self.assertIn("rc=3", w.stdout)
        self.assertIn("hello", w.stdout)
        self.assertEqual(self.at("job", "wait", "a").returncode, 3)  # a second wait on the ended job returns too

    def test_run_wait_returns_job_code(self):
        r = self.at("job", "run", "--name", "b", "--wait", "--", "sh", "-c", "exit 4")
        self.assertEqual(r.returncode, 4)

    def test_timeout_exits_124_and_leaves_job_running(self):
        self.at("job", "run", "--name", "slow", "--", "sleep", "30")
        w = self.at("job", "wait", "slow", "--timeout", "0.5")
        self.assertEqual(w.returncode, 124)
        self.assertEqual(w.stdout.strip(), "still running; wait again: at job wait slow")
        ls = self.at("job", "list").stdout
        self.assertIn("slow\trunning\tage ", ls)
        self.assertEqual(self.at("job", "run", "--name", "slow", "--", "true").returncode, 3)  # name in use

    def test_stop_ends_the_job(self):
        self.at("job", "run", "--name", "slow", "--", "sleep", "30")
        self.assertEqual(self.at("job", "stop", "slow").returncode, 0)
        self.assertEqual(self.at("job", "wait", "slow", "--timeout", "10").returncode, 143)

    def test_unknown_job_and_bad_name(self):
        self.assertEqual(self.at("job", "wait", "nope").returncode, 2)
        self.assertEqual(self.at("job", "run", "--name", "Bad_Name", "--", "true").returncode, 2)

    def test_wait_finds_a_job_started_from_another_repo_and_refuses_to_guess_between_two(self):
        root = pathlib.Path(self.tmp.name).resolve()
        for repo in ("edge", "hub", "third"):
            subprocess.run(["git", "init", "-q", str(root / repo)], check=True)
        env = {k: v for k, v in os.environ.items() if k not in ("AGENTS_JOB_DIR", "CLAUDECODE", "CLAUDE_CODE_SESSION_ID")}
        env["XDG_STATE_HOME"] = str(root / "state")

        def at_in(repo, *a):
            return subprocess.run([AT, *a], capture_output=True, text=True, cwd=root / repo, env=env, timeout=30)
        self.assertEqual(at_in("edge", "job", "run", "--name", "suite", "--wait", "--", "true").returncode, 0)
        w = at_in("hub", "job", "wait", "suite", "--timeout", "10")
        self.assertEqual(w.returncode, 0, w.stderr); self.assertIn("job suite rc=0", w.stdout)
        self.assertEqual(at_in("hub", "job", "run", "--name", "suite", "--wait", "--", "true").returncode, 0)
        w = at_in("third", "job", "wait", "suite", "--timeout", "1")
        self.assertEqual(w.returncode, 2); self.assertIn("2 jobs named suite in other repos", w.stderr)

    def test_the_default_wait_stays_under_the_claude_code_background_limit(self):
        import sys
        sys.path.insert(0, str(ROOT / "plugins/agents-core/lib"))
        import job
        old = dict(os.environ); self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        for k in ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "AGENTS_JOB_WAIT_TIMEOUT"):
            os.environ.pop(k, None)
        self.assertEqual(job.default_timeout(), 540.0)
        os.environ["CLAUDE_CODE_SESSION_ID"] = "s"; self.assertEqual(job.default_timeout(), 170.0)
        os.environ["AGENTS_JOB_WAIT_TIMEOUT"] = "60"; self.assertEqual(job.default_timeout(), 60.0)

    def test_wait_file_match_and_fail(self):
        self.at("job", "run", "--name", "c", "--wait", "--", "echo", "ready now")
        log = self.dir / "c" / "log"
        r = self.at("wait", "--file", str(log), "--match", "ready")
        self.assertEqual(r.returncode, 0)
        self.assertIn("ready now", r.stdout)
        r = self.at("wait", "--file", str(log), "--match", "never", "--fail", "ready")
        self.assertEqual(r.returncode, 1)

    def test_wait_file_sees_a_line_written_later(self):
        d = self.dir / "d"
        d.mkdir(parents=True)
        f = d / "log"
        threading.Timer(0.6, lambda: f.write_text("noise\nDONE ok\n")).start()
        self.assertEqual(self.at("wait", "--file", str(f), "--match", "DONE").returncode, 0)

    def test_wait_file_timeout_names_the_rerun(self):
        d = self.dir / "e"
        d.mkdir(parents=True)
        (d / "log").write_text("nothing\n")
        r = self.at("wait", "--file", str(d / "log"), "--match", "x y", "--timeout", "0.5")
        self.assertEqual(r.returncode, 124)
        self.assertTrue(r.stdout.startswith("still running; wait again: at wait --file "))
        self.assertIn("--match 'x y'", r.stdout)

    def test_wait_file_outside_the_fence_exits_2(self):
        outside = pathlib.Path(self.tmp.name) / "secret.txt"
        outside.write_text("match\n")
        r = self.at("wait", "--file", str(outside), "--match", "match")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("match\n", r.stdout)
        link = self.dir / "link"  # a symlink inside the fence must not lead out of it
        self.dir.mkdir(parents=True, exist_ok=True)
        link.symlink_to(outside)
        self.assertEqual(self.at("wait", "--file", str(link), "--match", "match").returncode, 2)
        self.assertEqual(self.at("wait", "--file", str(self.dir / ".." / "secret.txt"), "--match", "match").returncode, 2)

    def test_wait_file_allows_task_run_folders(self):
        with tempfile.TemporaryDirectory() as t:
            repo = pathlib.Path(t).resolve()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            run = repo / "docs" / "tasks_manager" / "_runs" / "T-1"
            run.mkdir(parents=True)
            (run / "state.md").write_text("status: done\n")
            r = subprocess.run([AT, "wait", "--file", str(run / "state.md"), "--match", "done"],
                               env=self.env, cwd=repo, capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            (repo / "docs" / "other.md").write_text("done\n")
            r = subprocess.run([AT, "wait", "--file", "docs/other.md", "--match", "done"],
                               env=self.env, cwd=repo, capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 2)

    def test_default_dir_under_a_symlinked_state_home_still_reads_its_own_log(self):
        real = pathlib.Path(self.tmp.name).resolve() / "real"
        real.mkdir()
        link = pathlib.Path(self.tmp.name) / "link"
        link.symlink_to(real)
        env = {k: v for k, v in self.env.items() if k != "AGENTS_JOB_DIR"}
        env["XDG_STATE_HOME"] = str(link)
        def at(*a):
            return subprocess.run([AT, *a], env=env, capture_output=True, text=True, timeout=30)
        out = at("job", "run", "--name", "s", "--wait", "--", "echo", "symlinked ok").stdout
        log = out.split("log ")[1].split()[0]
        r = at("wait", "--file", log, "--match", "symlinked")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_last_line_without_newline_matches_and_fails(self):
        d = self.dir / "n"
        d.mkdir(parents=True)
        (d / "log").write_bytes(b"first\nDONE")
        self.assertEqual(self.at("wait", "--file", str(d / "log"), "--match", "DONE").returncode, 0)
        self.assertEqual(self.at("wait", "--file", str(d / "log"), "--match", "zzz", "--fail", "DONE").returncode, 1)

    def test_atomic_replacement_with_larger_content_is_read_from_the_start(self):
        d = self.dir / "r"
        d.mkdir(parents=True)
        f = d / "log"
        f.write_text("old\n")
        def swap():
            new = d / "log.new"
            new.write_text("GO\n" + "x" * 5000 + "\n")  # bigger than the offset, match before it
            os.replace(new, f)
        threading.Timer(0.7, swap).start()
        self.assertEqual(self.at("wait", "--file", str(f), "--match", "GO").returncode, 0)

    def test_reused_pid_is_not_signalled(self):
        self.at("job", "run", "--name", "slow", "--", "sleep", "30")
        mf = self.dir / "slow" / "meta.json"
        meta = json.loads(mf.read_text())
        meta["start"] += 1  # same pid, other start time: the pid now belongs to someone else
        mf.write_text(json.dumps(meta))
        self.assertIn("not running", self.at("job", "stop", "slow").stdout)
        self.assertTrue(pathlib.Path(f"/proc/{meta['pid']}").exists())
        meta["start"] -= 1
        mf.write_text(json.dumps(meta))  # restore so the cleanup stop kills it


if __name__ == "__main__":
    unittest.main()
