"""`at lease` (plugins/agents-core/lib/lease.py) and the host-wide high-water mark of `at reserve`."""
import json, os, pathlib, subprocess, sys, tempfile, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
AT = str(ROOT / "plugins/agents-core/bin/at")
RESERVE = ROOT / "plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = pathlib.Path(self.tmp.name) / "leases"
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID", "CLAUDE_PID", "AT_TASK_ROLE", "AGENTS_LEASE_OWNER")}
        self.env.update(AGENTS_LEASE_DIR=str(self.dir), XDG_STATE_HOME=str(pathlib.Path(self.tmp.name) / "state"))

    def at(self, *args, env=None, **kw):
        return subprocess.run([AT, "lease", *args], env={**self.env, **(env or {})}, capture_output=True, text=True, **kw)

    def child(self):
        p = subprocess.Popen(["sleep", "30"])
        self.addCleanup(lambda: (p.kill(), p.wait()))
        return p

    def states(self):
        return {r["resource"]: r["state"] for r in json.loads(self.at("list", "--json").stdout)}


class Lease(Base):
    def test_codex_session_is_recorded_and_controls_release(self):
        c = self.child()
        self.assertEqual(self.at("take", "codex", "--ttl", "5", env={"CODEX_SESSION_ID": "codex-s1", "CLAUDE_PID": str(c.pid)}).returncode, 0)
        self.assertEqual(json.loads((self.dir / "codex.json").read_text())["session"], "codex-s1")
        self.assertEqual(self.at("release", "codex", env={"CODEX_SESSION_ID": "codex-s2"}).returncode, 3)
        self.assertEqual(self.at("release", "codex", env={"CODEX_SESSION_ID": "codex-s1"}).returncode, 0)

    def test_codex_session_cannot_clear_without_owner_override(self):
        self.assertEqual(self.at("clear", "unused", "--restored", env={"CODEX_SESSION_ID": "codex-s1"}).returncode, 3)
        self.assertEqual(self.at("clear", "unused", "--restored", env={"CODEX_SESSION_ID": "codex-s1", "AGENTS_LEASE_OWNER": "1"}).returncode, 0)

    def test_child_role_cannot_clear_without_session_id(self):
        self.assertEqual(self.at("clear", "unused", "--restored", env={"AT_TASK_ROLE": "implementer"}).returncode, 3)

    def test_race_one_winner(self):
        procs = [subprocess.Popen([AT, "lease", "take", "disk", "--ttl", "5"], env={**self.env, "CLAUDE_PID": str(self.child().pid)},
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) for i in range(2)]
        codes = sorted(p.wait() for p in procs)
        for p in procs:
            p.stdout.close(); p.stderr.close()
        self.assertEqual(codes, [0, 3])

    def test_dead_holder(self):
        kids = []
        for name, extra in (("plain", []), ("keep", ["--restore"])):
            kids.append(self.child())
            self.assertEqual(self.at("take", name, "--ttl", "5", *extra, env={"CLAUDE_PID": str(kids[-1].pid)}).returncode, 0)
        self.assertEqual(self.states(), {"plain": "held", "keep": "held"})
        for k in kids:
            k.kill(); k.wait()
        self.assertEqual(self.states(), {"keep": "owed"})
        self.assertFalse((self.dir / "plain.json").exists())
        self.assertEqual(self.at("take", "keep", "--ttl", "5").returncode, 3)
        self.assertEqual(self.at("take", "plain", "--ttl", "5").returncode, 0)

    def test_reused_pid_is_gone(self):
        c = self.child()
        self.at("take", "gpu", "--ttl", "5", env={"CLAUDE_PID": str(c.pid)})
        f = self.dir / "gpu.json"
        rec = json.loads(f.read_text())
        self.assertEqual(self.states(), {"gpu": "held"})
        rec["pid_start"] = (rec["pid_start"] or 0) + 1
        f.write_text(json.dumps(rec))
        if rec["pid_start"] == 1:
            self.skipTest("no /proc")
        self.assertEqual(self.states(), {})
        self.assertEqual(self.at("take", "gpu", "--ttl", "5").returncode, 0)

    def test_overdue_blocks_take(self):
        c = self.child()
        self.at("take", "port", "--ttl", "5", "--for", "AUTH-001", env={"CLAUDE_PID": str(c.pid)})
        f = self.dir / "port.json"
        rec = json.loads(f.read_text()); rec["start"] -= 3600
        f.write_text(json.dumps(rec))
        self.assertEqual(self.states(), {"port": "overdue"})
        r = self.at("take", "port", "--ttl", "5")
        self.assertEqual(r.returncode, 3)
        self.assertIn("AUTH-001", r.stderr)

    def test_run_releases_and_returns_code(self):
        r = self.at("run", "suite", "--", sys.executable, "-c", "import sys; sys.exit(7)")
        self.assertEqual(r.returncode, 7)
        self.assertEqual(self.states(), {})
        self.at("take", "suite", "--ttl", "5", env={"CLAUDE_PID": str(self.child().pid)})
        r = self.at("run", "suite", "--", "true")
        self.assertEqual(r.returncode, 3)

    def test_wait_queues_in_order_and_takes_on_release(self):
        fast = {"AGENTS_LEASE_POLL": "0.1"}
        holder = self.child()
        self.assertEqual(self.at("take", "lab", "--ttl", "5", "--for", "A-1", env={"CLAUDE_CODE_SESSION_ID": "s1", "CLAUDE_PID": str(holder.pid)}).returncode, 0)
        out = pathlib.Path(self.tmp.name) / "order"
        ws = []
        for name in ("B-2", "C-3"):
            ws.append(subprocess.Popen([AT, "lease", "run", "lab", "--wait", "1", "--for", name, "--", "sh", "-c", f"echo {name} >> {out}; sleep 0.3"],
                                       env={**self.env, **fast}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
            for _ in range(100):  # until this waiter is in the queue, so the order is fixed
                rows = json.loads(self.at("list", "--json").stdout)
                if rows and [w["task"] for w in rows[0]["waiting"]][-1:] == [name]:
                    break
                time.sleep(0.05)
        r = self.at("list")
        self.assertIn("2 waiting (B-2, C-3)", r.stdout)
        late = self.at("take", "lab", "--ttl", "5", env={"CLAUDE_CODE_SESSION_ID": "s9"})
        self.assertEqual(late.returncode, 3)
        self.assertEqual(self.at("release", "lab", env={"CLAUDE_CODE_SESSION_ID": "s1"}).returncode, 0)
        self.assertEqual([p.wait(timeout=30) for p in ws], [0, 0])
        self.assertEqual(out.read_text().split(), ["B-2", "C-3"])
        self.assertEqual(self.states(), {})
        self.assertFalse((self.dir / "lab.queue").exists())

    def test_free_resource_is_refused_to_a_taker_that_jumps_the_queue(self):
        w = self.child()
        self.dir.mkdir(parents=True)
        import importlib.util
        spec = importlib.util.spec_from_file_location("lease", ROOT / "plugins/agents-core/lib/lease.py")
        lease = importlib.util.module_from_spec(spec); spec.loader.exec_module(lease)
        (self.dir / "lab.queue").write_text(json.dumps([{"pid": w.pid, "pid_start": lease.start_time(w.pid), "task": "B-2", "since": time.time()}]))
        r = self.at("take", "lab", "--ttl", "5")
        self.assertEqual(r.returncode, 3)
        self.assertIn("lab is free; 1 waiting (B-2)", r.stderr)
        w.kill(); w.wait()
        self.assertEqual(self.at("take", "lab", "--ttl", "5", env={"CLAUDE_PID": str(self.child().pid)}).returncode, 0)

    def test_wait_gives_up_and_leaves_the_queue(self):
        self.at("take", "lab", "--ttl", "5", env={"CLAUDE_PID": str(self.child().pid)})
        r = self.at("run", "lab", "--wait", "0.01", "--", "true", env={"AGENTS_LEASE_POLL": "0.1"})
        self.assertEqual(r.returncode, 3)
        self.assertIn("gave up after 0.01 min", r.stderr)
        self.assertEqual(json.loads(self.at("list", "--json").stdout)[0]["waiting"], [])

    def guard(self, session, cmd, cwd):
        return self.at("guard", input=json.dumps({"session_id": session, "cwd": str(cwd), "tool_input": {"command": cmd}}))

    def repo(self, entries):
        r = pathlib.Path(self.tmp.name) / "repo"
        (r / ".agents").mkdir(parents=True, exist_ok=True)
        (r / ".agents" / "resources.json").write_text(json.dumps(entries))
        return r

    def test_guard_auto_lease_renews_and_refuses_others(self):
        r = self.repo({"lab": {"what": "box", "match": [r"docker exec\b.*\blab1\b"], "idle_minutes": 10}})
        self.assertEqual(self.guard("s1", "docker exec lab1 ls", r).returncode, 0)
        rec = json.loads((self.dir / "lab.json").read_text())
        self.assertEqual((rec["session"], rec["auto"], rec["ttl"]), ("s1", True, 10))
        rec["last_use"] -= 300
        (self.dir / "lab.json").write_text(json.dumps(rec))
        self.assertEqual(self.guard("s1", "docker exec lab1 ps", r).returncode, 0)
        self.assertGreater(json.loads((self.dir / "lab.json").read_text())["last_use"], rec["last_use"])
        g = self.guard("s2", "docker exec lab1 ls", r)
        self.assertEqual(g.returncode, 3)
        self.assertIn("holder session s1", g.stderr)
        self.assertEqual(self.guard("s2", "docker logs lab1", r).returncode, 0)
        self.assertEqual(self.guard("", "docker exec lab1 ls", r).returncode, 0)
        out = self.at("resources", "--json", cwd=r)
        self.assertEqual(out.returncode, 0)
        self.assertEqual([(x["resource"], x["state"]) for x in json.loads(out.stdout)["resources"]], [("lab", "held"), ("suite", "free")])

    def wrapped(self, cmd):
        return f"at lease run suite --wait 60 -- {cmd}"

    def test_default_suite_refuses_an_unwrapped_full_suite_and_names_the_wrapped_command(self):
        r = self.repo({})
        full = ["pytest", "pytest -q", "python -m pytest", "python3.12 -m pytest", "cd x && pytest -n 4", "npm test", "yarn test",
                "pnpm -r test", "jest", "vitest run", "npx vitest run", "go test ./...", "cargo test", "make check", "mvn test",
                "./gradlew test", "docker build .", "npm run build", ".venv/bin/pytest", "node_modules/.bin/jest", "time pytest",
                "timeout 600 pytest -q", "env X=1 pytest", "sudo pytest", "echo a\npytest", "pytest --rootdir src/",
                "pytest -p no:randomly", "pytest -W error::DeprecationWarning", "pytest tests", "pytest tests/", "mvn package",
                "mvn install", "gradle assemble", "at check", "at check --base main", "uv run pytest", "FOO=1 pytest"]
        for cmd in full:
            g = self.guard("s1", cmd, r)
            self.assertEqual(g.returncode, 3, cmd)
            self.assertIn("at lease run suite --wait 60 -- ", g.stderr, cmd)
        self.assertFalse((self.dir / "suite.json").exists())  # never an automatic lease
        self.assertIn(self.wrapped("pytest -q"), self.guard("s1", "pytest -q", r).stderr)
        self.assertIn(self.wrapped("bash -c 'cd x && pytest'"), self.guard("s1", "cd x && pytest", r).stderr)

    def test_default_suite_lets_scoped_runs_quoted_text_and_wrapped_commands_through(self):
        r = self.repo({})
        ok = ["pytest tests/test_a.py", "pytest -k slow", "pytest a.py::t", "pytest -n 4 tests/test_a.py", "npm test -- src/a.test.js",
              "jest --testPathPattern a", "jest --testPathPattern=a", "vitest run -t foo", "jest --onlyChanged", "jest --changedSince=main",
              "go test ./pkg", "go test -run X ./...", "go test -run=X ./...", "cargo test foo", "cargo test -p foo", "make build",
              "make test/foo", "make test TEST=foo", "mvn test -Dtest=A", "pnpm --filter a test", "at check --skip-commands",
              "echo pytest", "ls", 'git commit -m "fix(pytest): x"', 'echo "a; pytest -n auto"', "cat <<EOF\npytest -n auto\nEOF",
              self.wrapped("pytest"), "at lease take suite --ttl 5 --wait 5 && pytest", "/usr/bin/at lease run suite -- npm test"]
        for cmd in ok:
            self.assertEqual(self.guard("s1", cmd, r).returncode, 0, cmd)

    def test_default_suite_lease_covers_only_the_command_it_wraps(self):
        r = self.repo({})
        for cmd in [self.wrapped("true; pytest"), self.wrapped("true") + " && npm test", "at job run --name checks -- pytest",
                    "at job run --name c -- jest"]:
            g = self.guard("s1", cmd, r)
            self.assertEqual(g.returncode, 3, cmd)
            self.assertIn("at lease run suite --wait 60 --", g.stderr, cmd)
        for cmd in ["at job run --name checks -- " + self.wrapped("pytest"), "at job run --name c -- at lease run suite -- npm test"]:
            self.assertEqual(self.guard("s1", cmd, r).returncode, 0, cmd)
        self.assertIn(self.wrapped("env PYTHONPATH=src pytest"), self.guard("s1", "PYTHONPATH=src pytest", r).stderr)
        g = self.guard("s1", self.wrapped("bash -lc 'pytest -n auto'"), r)
        self.assertEqual(g.returncode, 3)
        self.assertIn("cap the workers", g.stderr)
        self.assertEqual(self.at("take", "suite", "--ttl", "5", env={"CLAUDE_CODE_SESSION_ID": "s1"}).returncode, 0)
        self.assertEqual(self.guard("s1", "pytest", r).returncode, 0)  # an explicit `at lease take` holder runs bare
        self.assertEqual(self.guard("s2", "pytest", r).returncode, 3)

    def test_default_suite_refuses_uncapped_workers_also_inside_the_wrapped_command(self):
        r = self.repo({})
        for cmd in ["pytest -n auto", "jest --maxWorkers=100%", "jest --maxWorkers 100%", 'pytest --numprocesses="auto"',
                    self.wrapped("pytest -n auto"), self.wrapped("bash -c 'cd x && jest --maxWorkers=auto'"),
                    "at lease take suite --ttl 5 && pytest -n logical"]:
            g = self.guard("s1", cmd, r)
            self.assertEqual(g.returncode, 3, cmd)
            self.assertIn("cap the workers", g.stderr, cmd)
        self.assertEqual(self.guard("s1", self.wrapped("pytest -n 4"), r).returncode, 0)
        r = self.repo({"suite": {"match": [r"^pytest"]}})
        self.assertEqual(self.guard("s1", "pytest -n auto", r).returncode, 0)

    def test_declared_wrap_resource_is_refused_unwrapped_and_never_leased_automatically(self):
        r = self.repo({"gpu": {"match": [r"train\.py"], "wrap": True}})
        g = self.guard("s1", "python train.py --epochs 3", r)
        self.assertEqual(g.returncode, 3)
        self.assertIn("at lease run gpu --wait 60 -- python train.py --epochs 3", g.stderr)
        self.assertEqual(self.guard("s1", "at lease run gpu --wait 5 -- python train.py", r).returncode, 0)
        self.assertFalse((self.dir / "gpu.json").exists())
        r = self.repo({"gpu": {"match": ["x"], "wrap": "yes"}})
        self.assertEqual(self.at("resources", cwd=r).returncode, 2)

    def test_automatic_lease_keeps_only_the_first_word_of_the_command(self):
        r = self.repo({"lab": {"match": [r"lab1"]}})
        self.assertEqual(self.guard("s1", "mysql -pSECRET lab1", r).returncode, 0)
        self.assertEqual(json.loads((self.dir / "lab.json").read_text())["reason"], "auto: mysql")

    def test_guard_fails_open_when_the_lease_table_lock_stays_taken(self):
        import fcntl
        r = self.repo({"lab": {"match": [r"lab1"]}})
        self.dir.mkdir(parents=True, exist_ok=True)
        with open(self.dir / ".lock", "a") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            t = time.time()
            g = self.at("guard", env={"AGENTS_LEASE_LOCK_WAIT": "0.3"},
                        input=json.dumps({"session_id": "s1", "cwd": str(r), "tool_input": {"command": "ssh lab1"}}))
        self.assertEqual(g.returncode, 0)
        self.assertLess(time.time() - t, 5)
        self.assertIn("stayed locked", g.stderr)

    def test_wrapped_run_holds_the_lease_only_while_the_command_runs(self):
        p = subprocess.Popen([AT, "lease", "run", "suite", "--wait", "1", "--", "sleep", "1.5"], env=self.env)
        self.addCleanup(lambda: (p.kill(), p.wait()))
        for _ in range(50):
            if self.states().get("suite") == "held":
                break
            time.sleep(0.1)
        self.assertEqual(self.states().get("suite"), "held")
        self.assertEqual(self.at("take", "suite", "--ttl", "5").returncode, 3)
        p.wait()
        self.assertEqual(self.states().get("suite"), None)

    def test_repo_declaration_replaces_or_disables_the_default_suite(self):
        r = self.repo({"suite": {"match": [r"^make e2e$"]}})
        self.assertEqual(self.guard("s1", "make e2e", r).returncode, 0)
        self.assertEqual(self.guard("s2", "make e2e", r).returncode, 3)
        self.assertEqual(self.guard("s2", "pytest", r).returncode, 0)
        r = self.repo({"suite": None})
        self.assertEqual(self.guard("s3", "npm test", r).returncode, 0)
        self.assertEqual(self.guard("s4", "npm test", r).returncode, 0)
        self.assertEqual(self.at("resources", "--json", cwd=r).returncode, 0)

    def test_guard_respects_the_queue_and_explicit_leases(self):
        r = self.repo({"lab": {"match": ["lab1"]}})
        w = self.child()
        self.dir.mkdir(parents=True)
        (self.dir / "lab.queue").write_text(json.dumps([{"pid": w.pid, "pid_start": None, "task": "B-2", "since": time.time()}]))
        g = self.guard("s1", "ssh lab1", r)
        self.assertEqual(g.returncode, 3)
        self.assertIn("lab is free; 1 waiting (B-2)", g.stderr)
        w.kill(); w.wait()
        self.assertEqual(self.at("take", "lab", "--ttl", "5", env={"CLAUDE_CODE_SESSION_ID": "s2", "CLAUDE_PID": str(self.child().pid)}).returncode, 0)
        self.assertEqual(self.guard("s1", "ssh lab1", r).returncode, 3)
        self.assertEqual(self.guard("s2", "ssh lab1", r).returncode, 0)
        self.assertNotIn("auto", json.loads((self.dir / "lab.json").read_text()))

    def test_own_automatic_lease_gives_way_to_an_explicit_one(self):
        r = self.repo({"lab": {"match": ["lab1"]}})
        self.assertEqual(self.guard("s1", "ssh lab1", r).returncode, 0)
        self.assertEqual(self.at("run", "lab", "--", "true", env={"CLAUDE_CODE_SESSION_ID": "s2"}).returncode, 3)
        self.assertEqual(self.at("run", "lab", "--", "true", env={"CLAUDE_CODE_SESSION_ID": "s1"}).returncode, 0)
        self.assertEqual(self.states(), {})

    def overdue(self, name, session, restore=False, unused_min=60):
        """An explicit lease of `session` whose TTL passed `unused_min` ago, holder alive."""
        self.assertEqual(self.at("take", name, "--ttl", "5", "--for", "OLD-1", *(["--restore"] if restore else []),
                                 env={"CLAUDE_CODE_SESSION_ID": session, "CLAUDE_PID": str(self.child().pid)}).returncode, 0)
        f = self.dir / f"{name}.json"
        rec = json.loads(f.read_text()); rec["start"] -= (5 + unused_min) * 60
        f.write_text(json.dumps(rec))

    def test_takeover_of_an_overdue_unused_lease(self):
        r = self.repo({"lab": {"match": ["lab1"], "idle_minutes": 10}})
        new = {"CLAUDE_CODE_SESSION_ID": "s2", "CLAUDE_PID": str(self.child().pid)}
        self.overdue("lab", "s1")
        f = self.dir / "lab.json"
        f.write_text(json.dumps({**json.loads(f.read_text()), "last_use": time.time() - 300}))  # overdue, but used 5 min ago
        self.assertEqual(self.at("take", "lab", "--ttl", "5", env=new, cwd=r).returncode, 3)
        self.assertEqual(self.guard("s1", "ssh lab1", r).returncode, 0)  # the holder's use renews it
        rec = json.loads((self.dir / "lab.json").read_text()); rec["last_use"] -= 3600; rec["start"] -= 3600
        (self.dir / "lab.json").write_text(json.dumps(rec))
        self.assertEqual(self.at("take", "lab", "--ttl", "5", env=new).returncode, 3)  # outside the repo: not declared, no takeover
        t = self.at("take", "lab", "--ttl", "5", "--for", "NEW-2", env=new, cwd=r)
        self.assertEqual(t.returncode, 0)
        self.assertIn("taken over: overdue, holder session s1, task OLD-1", t.stderr)
        rec = json.loads((self.dir / "lab.json").read_text())
        self.assertEqual((rec["session"], rec["task"], rec["took_from"]), ("s2", "NEW-2", "s1"))
        g = self.guard("s1", "ssh lab1", r)
        self.assertEqual(g.returncode, 3)
        self.assertIn("Your lease on lab was overdue and unused", g.stderr)

    def test_guard_takes_over_only_without_a_restore_command(self):
        r = self.repo({"lab": {"match": ["lab1"]}, "box": {"match": ["box1"], "restore": "true"}})
        self.overdue("lab", "s1"); self.overdue("box", "s1")
        self.assertEqual(self.guard("s2", "ssh lab1", r).returncode, 0)
        self.assertEqual(json.loads((self.dir / "lab.json").read_text())["took_from"], "s1")
        self.assertEqual(self.guard("s2", "ssh box1", r).returncode, 3)

    def test_takeover_runs_restore_and_a_failed_restore_leaves_it_owed(self):
        mark = pathlib.Path(self.tmp.name) / "restored"
        r = self.repo({"lab": {"match": ["lab1"], "restore": f"pwd > {mark}"}, "box": {"match": ["box1"], "restore": "exit 4"},
                       "bare": {"match": ["bare1"]}})
        new = {"CLAUDE_CODE_SESSION_ID": "s2", "CLAUDE_PID": str(self.child().pid)}
        self.overdue("lab", "s1", restore=True)
        self.assertEqual(self.at("run", "lab", "--", "true", env=new, cwd=r).returncode, 0)
        self.assertEqual(mark.read_text().strip(), str(r.resolve()))
        self.overdue("bare", "s1", restore=True)  # the holder asked for a restore and the entry has none
        self.assertEqual(self.at("take", "bare", "--ttl", "5", env=new, cwd=r).returncode, 3)
        self.overdue("box", "s1")
        t = self.at("take", "box", "--ttl", "5", env=new, cwd=r)
        self.assertEqual(t.returncode, 3)
        self.assertIn("could not be restored", t.stderr)
        self.assertEqual(self.states()["box"], "owed")
        self.assertEqual(self.at("take", "box", "--ttl", "5", env={"CLAUDE_CODE_SESSION_ID": "s1"}).returncode, 3)

    def test_owed_resource_with_a_restore_command_recovers_and_run_leases_never_pass(self):
        r = self.repo({"lab": {"match": ["lab1"], "restore": "true"}})
        c = self.child()
        self.at("take", "lab", "--ttl", "5", "--restore", env={"CLAUDE_PID": str(c.pid)})
        c.kill(); c.wait()
        self.assertEqual(self.states(), {"lab": "owed"})
        self.assertEqual(self.at("run", "lab", "--", "true", cwd=r).returncode, 0)
        p = subprocess.Popen([AT, "lease", "run", "lab", "--", "sleep", "30"], env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (p.kill(), p.wait()))
        for _ in range(100):
            if (self.dir / "lab.json").exists():
                break
            time.sleep(0.05)
        rec = json.loads((self.dir / "lab.json").read_text()); rec["start"] -= 7200
        (self.dir / "lab.json").write_text(json.dumps(rec))
        self.assertEqual(self.states(), {"lab": "overdue"})
        self.assertEqual(self.at("take", "lab", "--ttl", "5", cwd=r).returncode, 3)

    def test_bad_resource_entries_are_reported_and_skipped(self):
        r = self.repo({"ok": {"match": ["x1"]}, "Bad": {"match": ["x"]}, "nopat": {}, "re": {"match": ["("]}, "idle": {"match": ["y"], "idle_minutes": 0},
                       "rs": {"match": ["z"], "restore": ""}})
        out = self.at("resources", "--json", cwd=r)
        self.assertEqual(out.returncode, 2)
        data = json.loads(out.stdout)
        self.assertEqual([x["resource"] for x in data["resources"]], ["ok", "suite"])
        self.assertEqual(len(data["errors"]), 5)
        self.assertEqual(self.guard("s1", "y", r).returncode, 0)

    def test_clear_rules(self):
        c = self.child()
        self.at("take", "dev", "--ttl", "5", "--restore", env={"CLAUDE_PID": str(c.pid)})
        c.kill(); c.wait()
        self.assertEqual(self.states(), {"dev": "owed"})
        r = self.at("clear", "dev", "--restored", env={"CLAUDE_CODE_SESSION_ID": "s1"})
        self.assertEqual(r.returncode, 3)
        self.assertEqual(self.at("clear", "dev", "--restored", env={"CLAUDE_CODE_SESSION_ID": "s1", "AGENTS_LEASE_OWNER": "1"}).returncode, 0)
        self.at("take", "dev", "--ttl", "5", "--restore", env={"CLAUDE_PID": str(self.child().pid)})
        (self.dir / "dev.json").write_text(json.dumps({**json.loads((self.dir / "dev.json").read_text()), "pid": 2 ** 22 + 5}))
        self.assertEqual(self.states(), {"dev": "owed"})
        r = self.at("clear", "dev")
        self.assertEqual(r.returncode, 3)
        self.assertIn("restored first", r.stderr)
        self.assertEqual(self.at("clear", "dev", "--restored").returncode, 0)
        self.assertEqual(self.states(), {})

    def test_only_holder_releases(self):
        self.assertEqual(self.at("take", "bus", "--ttl", "5", env={"CLAUDE_CODE_SESSION_ID": "a", "CLAUDE_PID": str(self.child().pid)}).returncode, 0)
        self.assertEqual(self.at("release", "bus", env={"CLAUDE_CODE_SESSION_ID": "b"}).returncode, 3)
        self.assertEqual(self.at("release", "bus", env={"CLAUDE_CODE_SESSION_ID": "a"}).returncode, 0)
        self.assertEqual(self.at("release", "bus").returncode, 0)  # free: ok

    def test_shared_claude_pid_sessions_do_not_release_each_other(self):
        shared = {"CLAUDE_PID": str(self.child().pid)}
        self.assertEqual(self.at("take", "web", "--ttl", "5", env={**shared, "CLAUDE_CODE_SESSION_ID": "a"}).returncode, 0)
        self.assertEqual(self.at("release", "web", env={**shared, "CLAUDE_CODE_SESSION_ID": "b"}).returncode, 3)
        self.assertEqual(self.at("release", "web", env=shared).returncode, 3)
        self.assertEqual(self.at("take", "web", "--ttl", "5", env={**shared, "CLAUDE_CODE_SESSION_ID": "a"}).returncode, 0)  # renew
        self.assertEqual(self.at("release", "web", env={**shared, "CLAUDE_CODE_SESSION_ID": "a"}).returncode, 0)

    def test_two_runs_of_one_session_exclude_each_other(self):
        env = {"CLAUDE_CODE_SESSION_ID": "same"}
        a = subprocess.Popen([AT, "lease", "run", "lab", "--", "sleep", "30"], env={**self.env, **env}); self.addCleanup(lambda: (a.kill(), a.wait()))
        for _ in range(50):
            if "lab" in self.states(): break
            time.sleep(0.1)
        p = self.at("run", "lab", "--", "true", env=env); self.assertEqual(p.returncode, 3, p.stderr)
        self.assertIn("lab", self.states())

    def test_run_releases_on_sigterm(self):
        p = subprocess.Popen([AT, "lease", "run", "sig", "--", "sleep", "30"], env=self.env)
        self.addCleanup(p.wait)
        end = time.time() + 5
        while self.states().get("sig") != "held" and time.time() < end:
            time.sleep(0.05)
        self.assertEqual(self.states(), {"sig": "held"})
        p.terminate()
        self.assertEqual(p.wait(timeout=5), 128 + 15)
        self.assertEqual(self.states(), {})

    def test_bad_ttl_and_damaged_record(self):
        for bad in ("nan", "0", "-1", "inf"):
            self.assertEqual(self.at("take", "t", "--ttl", bad).returncode, 2, bad)
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "x.json").write_text("[1]")
        (self.dir / "y.json").write_text('{"pid": 1}')
        self.assertEqual(self.states(), {})
        self.assertEqual(self.at("take", "x", "--ttl", "5").returncode, 0)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir() if p.name.startswith(".tmp")), [])


class Reserve(Base):
    def repo(self, root, prefix="AUTH"):
        tm = root / "docs/tasks_manager"
        for d in ("_todos", "_todos_archived", "_inbox", "_inbox_archived"):
            (tm / d).mkdir(parents=True, exist_ok=True)
        (tm / "_areas.md").write_text(f"| Area | Prefix |\n|---|---|\n| x | {prefix} | y |\n")

    def reserve(self, root, env=None):
        r = subprocess.run(["bash", str(RESERVE), "--root", str(root), "task", "AUTH", "F", "thing"],
                           env={**self.env, **(env or {})}, capture_output=True, text=True)
        return r

    def setUp(self):
        super().setUp()
        self.main = pathlib.Path(self.tmp.name) / "main"
        self.main.mkdir()
        g = lambda *a, cwd=self.main: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True,
                                                       env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                                            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
        g("init", "-q"); g("commit", "-q", "--allow-empty", "-m", "i")
        self.wt = pathlib.Path(self.tmp.name) / "wt"
        g("worktree", "add", "-q", str(self.wt))
        self.repo(self.main); self.repo(self.wt)

    def test_two_checkouts_differ(self):
        a = self.reserve(self.main).stdout.strip()
        b = self.reserve(self.wt).stdout.strip()
        self.assertTrue(a.endswith("AUTH-001-F_thing.md"), a)
        self.assertTrue(b.endswith("AUTH-002-F_thing.md"), b)

    def test_stale_host_lock_is_taken_over(self):
        self.reserve(self.main)
        lock = next((pathlib.Path(self.env["XDG_STATE_HOME"]) / "agents-template/reserve").glob("*.lock"), None)
        self.assertIsNone(lock)  # released
        d = pathlib.Path(self.env["XDG_STATE_HOME"]) / "agents-template/reserve"
        key = next(d.glob("*-AUTH")).name[:-5]
        (d / f"{key}.lock").mkdir()
        dead = subprocess.Popen(["true"]); dead.wait()
        (d / f"{key}.lock/pid").write_text(str(dead.pid))
        self.assertTrue(self.reserve(self.wt).stdout.strip().endswith("AUTH-002-F_thing.md"))

    def test_unwritable_state_behaves_as_before(self):
        blocker = pathlib.Path(self.tmp.name) / "file"
        blocker.write_text("")
        env = {"XDG_STATE_HOME": str(blocker)}
        a = self.reserve(self.main, env)
        b = self.reserve(self.wt, env)
        self.assertEqual((a.returncode, b.returncode, a.stderr, b.stderr), (0, 0, "", ""))
        self.assertTrue(a.stdout.strip().endswith("AUTH-001-F_thing.md"))
        self.assertTrue(b.stdout.strip().endswith("AUTH-001-F_thing.md"))  # as today: the checkouts do not see each other


if __name__ == "__main__":
    unittest.main()
