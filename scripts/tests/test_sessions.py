"""`at sessions` (plugins/agents-core/lib/sessions.py): which live sessions share this repository, from made-up records."""
import json, os, pathlib, subprocess, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
CORE = ROOT / "plugins/agents-core"
AT = str(CORE / "bin/at")
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
sys.path.insert(0, str(CORE / "lib"))
import lease  # noqa: E402


class Sessions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name).resolve()
        self.records = self.root / "config" / "sessions"
        self.records.mkdir(parents=True)
        self.env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CODE_ENTRYPOINT", "AT_PEER_DEPTH")}
        self.env.update(GIT_ENV, HOME=str(self.root), CLAUDE_CONFIG_DIR=str(self.root / "config"), CLAUDE_CODE_SESSION_ID="me",
                        AGENTS_RUN_GUARD_DIR=str(self.root / "guard"), AGENTS_LEASE_DIR=str(self.root / "leases"))
        for name in ("repo", "other"):
            (self.root / name / "sub").mkdir(parents=True)
            self.git(name, "init", "-q", "-b", "main")
            self.git(name, "commit", "-q", "--allow-empty", "-m", "base")
        self.git("repo", "worktree", "add", "-q", "-b", "lane", str(self.root / "lane"))
        self.live = subprocess.Popen(["sleep", "300"])
        self.addCleanup(self.live.wait)
        self.addCleanup(self.live.kill)
        self.count = 0

    def git(self, where, *args):
        subprocess.run(["git", "-C", str(self.root / where), *args], env=self.env, capture_output=True, check=True)

    def record(self, session, cwd="repo", **over):
        self.count += 1
        start = lease.start_time(self.live.pid)
        rec = {"pid": self.live.pid, "procStart": str(start) if start else None, "sessionId": session, "cwd": str(self.root / cwd),
               "name": f"name-{session}", "status": "idle", "entrypoint": "cli", **over}
        (self.records / f"{self.count}.json").write_text(json.dumps(rec))

    def at(self, *args, cwd="repo", **env):
        p = subprocess.run([AT, "sessions", *args], cwd=self.root / cwd, env={**self.env, **env}, capture_output=True, text=True)
        self.assertNotIn("Traceback", p.stderr)
        return p

    def test_lists_the_same_repo_and_its_worktrees_only(self):
        self.record("me")
        self.record("same", "repo/sub", status="busy")
        self.record("lane", "lane")
        self.record("elsewhere", "other")
        self.record("nogit", ".")
        for cwd in ("repo", "lane", "repo/sub"):
            lines = self.at(cwd=cwd).stdout.splitlines()
            self.assertEqual(len(lines), 3, lines)
            self.assertRegex(lines[0], r'"name-me".*\(this session\)$')
            self.assertRegex(lines[1], r'^busy +"name-same" .*/repo/sub \(main\) +id same$')
            self.assertRegex(lines[2], r'"name-lane" .*/lane \(lane\)')

    def test_a_dead_process_and_a_reused_pid_do_not_count(self):
        gone = subprocess.Popen(["true"])
        gone.wait()
        self.record("dead", pid=gone.pid, procStart="1")
        if lease.start_time(self.live.pid):
            self.record("reused", procStart="1")
        self.assertEqual(self.at().stdout, "no other live session in this repository\n")
        self.assertEqual(self.at("--notice").stdout, "")

    def test_damaged_records_are_counted_and_the_rest_is_listed(self):
        self.record("good")
        (self.records / "a.json").write_text("{broken")
        (self.records / "b.json").write_text('["list"]')
        (self.records / "c.json").write_text('{"pid": "7", "cwd": 3}')
        (self.records / "e.json").write_text(json.dumps({"pid": 10**20, "cwd": "/", "sessionId": "huge"}))
        (self.records / "d.key").write_text("SECRET")
        p = self.at()
        self.assertEqual(p.returncode, 0)
        self.assertIn('"name-good"', p.stdout)
        self.assertIn("unknown: 4 session record(s)", p.stdout)
        self.assertNotIn("SECRET", p.stdout + p.stderr)

    def test_records_nobody_can_read_never_say_that_nobody_is_here(self):
        (self.records / "a.json").write_text('{"processId": 7}')
        p = self.at()
        self.assertEqual(p.returncode, 0)
        self.assertTrue(p.stdout.startswith("unknown: 1 session record(s)"), p.stdout)
        self.assertNotIn("no other live session", p.stdout)

    def test_no_records_folder_is_unknown_and_not_an_error(self):
        p = self.at(CLAUDE_CONFIG_DIR=str(self.root / "missing"))
        self.assertEqual((p.returncode, p.stdout[:17]), (0, "sessions: unknown"))
        self.assertEqual(self.at("--notice", CLAUDE_CONFIG_DIR=str(self.root / "missing")).stdout, "")

    def test_outside_a_repository(self):
        self.assertEqual(self.at(cwd=".").returncode, 2)
        p = self.at("--notice", cwd=".")
        self.assertEqual((p.returncode, p.stdout), (0, ""))

    def test_armed_run_and_held_lease(self):
        self.record("same")
        guard, leases = self.root / "guard", self.root / "leases"
        guard.mkdir()
        leases.mkdir()
        (guard / "same").write_text(f"task\t{self.root}/repo\tAPP-001\nstate\t/x/_runs/big-plan/state.md\nmeta\tpid\t1\n")
        now = __import__("time").time()
        for res, session in (("suite", "same"), ("port", "else")):
            (leases / f"{res}.json").write_text(json.dumps({"pid": self.live.pid, "session": session, "start": now, "ttl": 60}))
        self.assertRegex(self.at().stdout, r"run: APP-001, big-plan  holds: suite\n")
        (guard / "same.status").write_text("kind=DONE\n")
        self.assertNotIn("run:", self.at().stdout)

    def test_notice_counts_people_sessions_in_one_line_without_their_names(self):
        self.record("me")
        self.assertEqual(self.at("--notice").stdout, "")
        self.record("worker", entrypoint="sdk-cli")
        self.assertEqual(self.at("--notice").stdout, "")
        self.assertIn("headless", self.at().stdout)
        self.record("one", name='evil"\n`rm`\x1b[31m ' + "x" * 200)
        out = self.at("--notice").stdout
        self.assertEqual(out.count("\n"), 1)
        self.assertTrue(out.startswith("1 other session is live in this repository. "), out)
        self.assertNotIn("evil", out)
        listed = [x for x in self.at().stdout.splitlines() if "evil" in x]
        self.assertEqual(len(listed), 1)
        self.assertNotRegex(listed[0], r"\x1b|`|x{60}")
        self.record("two", status="shell")
        self.assertIn("2 other sessions are live", self.at("--notice").stdout)
        self.assertRegex(self.at().stdout, r'shell +"name-two"')
        self.assertEqual(self.at("--notice", CLAUDE_CODE_ENTRYPOINT="sdk-cli").stdout, "")
        self.assertEqual(self.at("--notice", CLAUDE_CODE_SESSION_ID="").stdout, "")

    def test_the_start_hook_prints_the_notice_without_this_session(self):
        self.record("hooked")
        self.record("peer")
        hook = str(CORE / "hooks/session-drift.sh")
        env = {**self.env, "CLAUDE_CODE_SESSION_ID": ""}
        payload = json.dumps({"session_id": "hooked", "cwd": str(self.root / "repo")})
        p = subprocess.run(["bash", hook], input=payload, env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertRegex(p.stdout, r'^1 other session is live in this repository\. .*\n$')


if __name__ == "__main__":
    unittest.main()
