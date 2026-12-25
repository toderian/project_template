"""`at lease` (plugins/agents-core/lib/lease.py) and the host-wide high-water mark of `at reserve`."""
import json, os, pathlib, re, socket, subprocess, sys, tempfile, threading, time, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
AT = str(ROOT / "plugins/agents-core/bin/at")
RESERVE = ROOT / "plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh"


def kill_group(pid, argv):
    """SIGKILL the group of a pid read from a record, only when it is still the `sh -c` leader recorded as `argv`:
    pid 1 would signal every process of the user, 0 the runner's own group."""
    if type(pid) is not int or pid <= 1 or not isinstance(argv, list) or argv[:2] != ["sh", "-c"]:
        return
    try:
        if os.getpgid(pid) == pid != os.getpgrp() and \
                pathlib.Path(f"/proc/{pid}/cmdline").read_bytes() == b"".join(os.fsencode(a) + b"\0" for a in argv):
            os.killpg(pid, 9)
    except (OSError, TypeError):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = pathlib.Path(self.tmp.name) / "leases"
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID", "CLAUDE_PID", "AT_TASK_ROLE", "AGENTS_LEASE_OWNER")}
        self.env.update(AGENTS_LEASE_DIR=str(self.dir), XDG_STATE_HOME=str(pathlib.Path(self.tmp.name) / "state"))

    def at(self, *args, env=None, **kw):
        return subprocess.run([AT, "lease", *args], env={**self.env, **(env or {})}, capture_output=True, text=True, **{"timeout": 120, **kw})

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
        release = pathlib.Path(self.tmp.name) / "release"
        # the command lives until the test creates `release`; without it, it fails after 60 s or more (1200 polls),
        # or when the temporary directory is gone, so a product that blocks the calls below cannot hang the suite
        wait_for_release = ('i=0; while [ ! -e "$1" ] && [ -d "${1%/*}" ] && [ $i -lt 1200 ]; do sleep 0.05; i=$((i+1)); done; '
                            '[ -e "$1" ]')
        p = subprocess.Popen([AT, "lease", "run", "suite", "--wait", "1", "--", "sh", "-c", wait_for_release, "sh", str(release)], env=self.env)
        self.addCleanup(lambda: (release.touch(), p.kill(), p.wait()))
        end = time.monotonic() + 30
        while self.states().get("suite") != "held" and p.poll() is None and time.monotonic() < end:
            time.sleep(0.05)
        self.assertEqual(self.states().get("suite"), "held")
        self.assertEqual(self.at("take", "suite", "--ttl", "5").returncode, 3)
        release.touch()
        p.wait(timeout=30)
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


class Service(Base):
    """`take` of a declared service or host: a hold for a task that outlives the call."""

    def setUp(self):
        super().setUp()
        self.root = pathlib.Path(self.tmp.name) / "repo"
        (self.root / ".agents").mkdir(parents=True)
        (self.root / "docs/tasks_manager/_todos").mkdir(parents=True)
        (self.root / "docs/tasks_manager/_todos_archived").mkdir()
        self.log = pathlib.Path(self.tmp.name) / "log"
        self.addCleanup(self.reap)
        self.a, self.b = self.session("a"), self.session("b")

    def session(self, name):
        return {"CLAUDE_CODE_SESSION_ID": name, "CLAUDE_PID": str(self.child().pid)}

    def reap(self):
        for f in self.dir.glob("*.json"):
            served = json.loads(f.read_text()).get("served")
            if isinstance(served, dict):
                kill_group(served.get("pid"), served.get("argv"))

    def declare(self, **entry):
        (self.root / ".agents/resources.json").write_text(json.dumps({"preview": {"kind": "service", **entry}}))

    def take(self, env, task="AUTH-001", *extra):
        return self.at("take", "preview", "--for", task, *extra, env=env, cwd=self.root)

    def record(self):
        return json.loads((self.dir / "preview.json").read_text())

    def running(self, pid):
        try:
            return pathlib.Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] != "Z"
        except OSError:
            return False

    def gone(self, pid):
        end = time.time() + 5
        while self.running(pid) and time.time() < end:
            time.sleep(0.05)
        return not self.running(pid)

    def close(self, task):
        (self.root / f"docs/tasks_manager/_todos_archived/{task}-F_x.md").write_text("x")

    def test_take_records_the_task_and_served_process_and_refuses_a_second_holder_in_one_line(self):
        self.declare(serve="sleep 30", url="http://lab.invalid/")
        self.assertEqual(self.take(self.a, "AUTH-001", "--serve").returncode, 0)
        rec = self.record()
        self.assertEqual((rec["task"], rec["session"], rec["ttl"], rec["checkout"]), ("AUTH-001", "a", 24 * 60, str(self.root.resolve())))
        self.assertTrue(self.running(rec["served"]["pid"]))
        refused = self.take(self.b, "AUTH-002")
        self.assertEqual(refused.returncode, 3)
        self.assertEqual(len(refused.stderr.strip().splitlines()), 1, refused.stderr)
        for part in ("session a", "task AUTH-001", "age 0 min"):
            self.assertIn(part, refused.stderr)
        self.assertEqual(self.take(self.a, "AUTH-001", "--serve").returncode, 0)  # renew: the same server
        self.assertEqual(self.record()["served"], rec["served"])

    def test_closed_task_takeover_stops_the_old_holder_before_the_new_server_starts(self):
        self.declare(serve=f"echo serve >> {self.log}; sleep 30", stop=f"echo stop >> {self.log}")
        self.assertEqual(self.take(self.a, "AUTH-001", "--serve").returncode, 0)
        old = self.record()["served"]["pid"]
        self.close("AUTH-001")
        r = self.take(self.b, "AUTH-002", "--serve")
        self.assertEqual(r.returncode, 0, r.stderr)
        time.sleep(0.2)
        self.assertEqual(self.log.read_text().split(), ["serve", "stop", "serve"])
        self.assertEqual((self.record()["task"], self.record()["took_from"]), ("AUTH-002", "a"))
        self.assertTrue(self.gone(old))  # the fake `stop` only logged: the recorded process is ended too

    def test_takeover_without_stop_ends_the_recorded_process(self):
        self.declare(serve="sleep 30")
        self.take(self.a, "AUTH-001", "--serve")
        pid = self.record()["served"]["pid"]
        self.close("AUTH-001")
        self.assertEqual(self.take(self.b, "AUTH-002").returncode, 0)
        self.assertTrue(self.gone(pid))
        self.assertNotIn("served", self.record())

    def test_a_process_with_another_command_line_is_never_killed(self):
        self.declare(serve="sleep 30")
        self.assertEqual(self.take(self.a, "AUTH-001", "--serve").returncode, 0)
        rec = self.record()
        kill_group(rec["served"]["pid"], rec["served"]["argv"])
        self.assertTrue(self.gone(rec["served"]["pid"]))
        other = subprocess.Popen(["sleep", "30"], start_new_session=True)
        self.addCleanup(lambda: (other.kill(), other.wait()))
        rec["served"]["pid"] = other.pid
        rec["served"]["start"] = int(pathlib.Path(f"/proc/{other.pid}/stat").read_text().rpartition(")")[2].split()[19])
        (self.dir / "preview.json").write_text(json.dumps(rec))
        self.close("AUTH-001")
        r = self.take(self.b, "AUTH-002")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("not killed", r.stderr)
        self.assertEqual(self.states(), {"preview": "owed"})
        rec = self.record()
        rec["served"]["start"] += 1  # the pid was reused: the recorded process is gone
        (self.dir / "preview.json").write_text(json.dumps(rec))
        self.assertEqual(self.take(self.b, "AUTH-002").returncode, 0)
        self.assertIsNone(other.poll())

    def test_an_open_task_keeps_its_hold_until_overdue(self):
        self.declare(max_hours=1)
        (self.root / "docs/tasks_manager/_todos/AUTH-001-F_x.md").write_text("x")
        self.take(self.a)
        self.assertEqual(self.take(self.b, "AUTH-002").returncode, 3)
        rec = self.record()
        rec["start"] -= 2 * 3600
        (self.dir / "preview.json").write_text(json.dumps(rec))
        self.assertEqual(self.take(self.b, "AUTH-002").returncode, 0)

    def test_a_committed_run_state_closes_a_task_without_a_task_file(self):
        self.declare()
        git = lambda *a: subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)
        git("init", "-q")
        state = self.root / "docs/_plans/_runs/my-plan/state.md"
        state.parent.mkdir(parents=True)
        state.write_text("| 1 | committed |\n")
        self.take(self.a, "my-plan")
        self.assertEqual(self.take(self.b, "AUTH-002").returncode, 3)  # not committed yet
        git("add", "-A"); git("commit", "-q", "-m", "s")
        self.assertEqual(self.take(self.b, "AUTH-002").returncode, 0)

    def test_a_dead_session_leaves_the_server_to_be_stopped_by_the_next_taker(self):
        self.declare(serve="sleep 30")
        holder = self.child()
        self.take({"CLAUDE_CODE_SESSION_ID": "a", "CLAUDE_PID": str(holder.pid)}, "AUTH-001", "--serve")
        pid = self.record()["served"]["pid"]
        holder.kill(); holder.wait()
        self.assertEqual(self.states(), {"preview": "owed"})
        self.assertEqual(self.take(self.b, "AUTH-002").returncode, 0)
        self.assertTrue(self.gone(pid))

    def test_release_ends_the_server_and_runs_restore_for_the_holder_only(self):
        self.declare(serve="sleep 30", restore=f"echo restore >> {self.log}")
        self.take(self.a, "AUTH-001", "--serve")
        pid = self.record()["served"]["pid"]
        self.assertEqual(self.at("release", "preview", env=self.b, cwd=self.root).returncode, 3)
        self.assertEqual(self.at("release", "preview", env=self.a, cwd=self.root).returncode, 0)
        self.assertTrue(self.gone(pid))
        self.assertEqual(self.log.read_text().split(), ["restore"])
        self.assertEqual(self.states(), {})

    def test_a_failed_stop_leaves_the_resource_owed(self):
        self.declare(stop="exit 1")
        self.take(self.a)
        self.close("AUTH-001")
        r = self.take(self.b, "AUTH-002")
        self.assertEqual(r.returncode, 3)
        self.assertIn("is owed", r.stderr)
        self.assertEqual(self.states(), {"preview": "owed"})

    def test_a_failing_serve_leaves_no_lease(self):
        self.declare(serve="false")  # not `exit`: that would skip the wrapper's tail
        r = self.take(self.a, "AUTH-001", "--serve")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
        self.assertIn("exited 1", r.stderr)
        self.assertEqual(self.states(), {})

    def test_a_failing_serve_names_the_group_its_background_child_still_runs_in(self):
        self.declare(serve="sleep 30 & false")  # nothing signals the sleeper: it ends by itself
        r = self.take(self.a, "AUTH-001", "--serve")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(self.states(), {})
        self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
        pgid = int(re.search(r"processes of group (\d+) may still run", r.stderr).group(1))
        groups = []
        for stat in pathlib.Path("/proc").glob("[0-9]*/stat"):
            try:
                groups.append(int(stat.read_text().rpartition(")")[2].split()[2]))
            except OSError:
                pass
        self.assertIn(pgid, groups)

    def test_a_health_url_that_answers_something_else_than_http_is_unhealthy(self):
        server = socket.create_server(("127.0.0.1", 0))
        server.settimeout(30)
        self.addCleanup(server.close)

        def answer():
            conn, _ = server.accept()
            with conn:
                conn.recv(4096)
                conn.sendall(b"garbage\r\n")

        threading.Thread(target=answer, daemon=True).start()
        self.declare(health=f"http://127.0.0.1:{server.getsockname()[1]}/")
        r = self.at("resources", "--health", env={"no_proxy": "*"}, cwd=self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("health fail", r.stdout)

    def test_resources_runs_the_health_check_only_with_the_health_flag(self):
        self.declare(url="http://lab.invalid/\x1b[2J", health=f"echo ran >> {self.log}", stop="true", what="box\x1b")
        line = self.at("resources", cwd=self.root).stdout.splitlines()[0]
        self.assertEqual(line, f"lease: preview is free, http://lab.invalid/[2J, health check: echo ran >> {self.log}  [box]")
        self.at("resources", "--json", cwd=self.root)
        self.assertFalse(self.log.exists())
        self.take(self.a)
        self.assertNotIn("\x1b", self.at("list").stdout)
        line = self.at("resources", "--health", cwd=self.root).stdout.splitlines()[0]
        for part in ("held", "session a", "task AUTH-001", "age 0 min", "http://lab.invalid/", "health ok"):
            self.assertIn(part, line)

    def waiting_command(self, then="true"):
        """A shell command that marks `started`, then waits for the file `go`."""
        t = self.tmp.name
        return f"touch {t}/started; while [ ! -e {t}/go ]; do sleep 0.05; done; {then}"

    def popen_until_started(self, env, *args):
        p = subprocess.Popen([AT, "lease", *args], env={**self.env, **env}, cwd=self.root, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (p.poll() is None and os.killpg(p.pid, 9), p.wait()))
        started = pathlib.Path(self.tmp.name) / "started"
        end = time.time() + 10
        while not started.exists() and time.time() < end:
            time.sleep(0.02)
        self.assertTrue(started.exists())
        return p

    def test_a_release_in_progress_is_not_taken_over_and_never_removes_another_record(self):
        self.declare(restore=self.waiting_command())
        self.take(self.a)
        self.close("AUTH-001")
        release = self.popen_until_started(self.a, "release", "preview")
        r = self.take(self.b, "AUTH-002")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("being cleaned up", r.stderr)
        (self.dir / "preview.json").write_text(json.dumps({**self.record(), "token": "someone-else"}))
        (pathlib.Path(self.tmp.name) / "go").touch()
        self.assertEqual(release.wait(timeout=20), 0)
        self.assertEqual(self.record()["token"], "someone-else")

    def test_a_killed_takeover_reruns_the_stop_on_the_next_take(self):
        self.declare(serve="sleep 30", stop=self.waiting_command(f"echo stop >> {self.log}"))
        self.take(self.a, "AUTH-001", "--serve")
        pid = self.record()["served"]["pid"]
        self.close("AUTH-001")
        taker = self.popen_until_started(self.b, "take", "preview", "--for", "AUTH-002")
        os.killpg(taker.pid, 9)
        taker.wait()
        self.assertTrue(self.running(pid))
        (pathlib.Path(self.tmp.name) / "go").touch()
        r = self.take(self.b, "AUTH-002")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.log.read_text().split(), ["stop"])
        self.assertTrue(self.gone(pid))  # `stop` exited 0 without ending it: the recorded process is ended too
        self.assertNotIn("served", self.record())

    def test_another_repository_cannot_take_over_or_release(self):
        self.declare(serve="sleep 30")
        self.take(self.a, "AUTH-001", "--serve")
        pid = self.record()["served"]["pid"]
        self.close("AUTH-001")
        other = pathlib.Path(self.tmp.name) / "other"
        (other / ".agents").mkdir(parents=True)
        (other / ".agents/resources.json").write_text(json.dumps({"preview": {"kind": "service", "stop": f"echo other >> {self.log}"}}))
        for args, env in ((("take", "preview", "--for", "B-1"), self.b), (("release", "preview"), self.a)):
            r = self.at(*args, env=env, cwd=other)
            self.assertEqual(r.returncode, 3, r.stderr)
            self.assertIn(str(self.root.resolve()), r.stderr)
        self.assertFalse(self.log.exists())
        self.assertTrue(self.running(pid))

    def test_a_linked_worktree_is_the_same_repository(self):
        self.declare()
        git = lambda *a: subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)
        git("init", "-q"); git("add", "-A"); git("commit", "-q", "-m", "r")
        wt = pathlib.Path(self.tmp.name) / "wt"
        git("worktree", "add", "-q", str(wt))
        self.assertEqual(self.at("take", "preview", "--for", "AUTH-001", env=self.a, cwd=wt).returncode, 0)
        self.assertEqual(self.at("release", "preview", env=self.a, cwd=self.root).returncode, 0)

    def test_a_server_that_outlives_its_shell_leaves_the_resource_owed(self):
        self.declare(serve="sleep 30 &\nsleep 1")
        self.take(self.a, "AUTH-001", "--serve")
        pid = self.record()["served"]["pid"]
        self.assertTrue(self.gone(pid))
        r = self.at("release", "preview", env=self.a, cwd=self.root)
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(self.states(), {"preview": "owed"})

    def test_a_recorded_command_that_is_not_a_serve_shell_is_never_signalled(self):
        self.declare(serve="sleep 30")
        self.take(self.a)
        other = subprocess.Popen(["sleep", "30"], start_new_session=True)
        self.addCleanup(lambda: (other.kill(), other.wait()))
        start = int(pathlib.Path(f"/proc/{other.pid}/stat").read_text().rpartition(")")[2].split()[19])
        (self.dir / "preview.json").write_text(json.dumps({**self.record(), "served": {"pid": other.pid, "start": start, "argv": ["sleep", "30"]}}))
        r = self.at("release", "preview", env=self.a, cwd=self.root)
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("not a `serve` shell", r.stderr)
        self.assertIsNone(other.poll())

    def test_a_recorded_pid_of_zero_or_less_does_not_read_as_a_live_holder(self):
        self.declare()
        self.take(self.a)
        rec = self.record()
        for pid in (0, -1):
            (self.dir / "preview.json").write_text(json.dumps({**rec, "service": False, "pid": pid}))
            self.assertEqual(self.states(), {})

    def test_a_late_restore_failure_does_not_overwrite_a_newer_plain_hold(self):
        (self.root / ".agents/resources.json").write_text(json.dumps(
            {"box": {"match": ["box1"], "idle_minutes": 1, "restore": self.waiting_command("exit 4")}}))
        self.assertEqual(self.at("take", "box", "--ttl", "5", env=self.a, cwd=self.root).returncode, 0)
        f = self.dir / "box.json"
        rec = json.loads(f.read_text()); rec["start"] -= 3600
        f.write_text(json.dumps(rec))
        taker = self.popen_until_started(self.b, "take", "box", "--ttl", "5")
        newer = {**json.loads(f.read_text()), "token": "newer", "session": "c"}
        f.write_text(json.dumps(newer))
        (pathlib.Path(self.tmp.name) / "go").touch()
        self.assertEqual(taker.wait(timeout=20), 3)
        self.assertEqual(json.loads(f.read_text()), newer)

    def test_a_forged_or_malformed_served_value_is_ignored(self):
        self.declare()
        self.take(self.a)
        rec = self.record()
        self.addCleanup((self.dir / "preview.json").unlink, missing_ok=True)  # before `reap`: no forged record survives
        for served in ({"pid": 1, "start": 1, "argv": ["init"]}, "junk", {"pid": "x"}):
            (self.dir / "preview.json").write_text(json.dumps({**rec, "served": served}))
            r = self.at("list", "--json")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("served", json.loads(r.stdout)[0])

    def test_the_serve_log_is_private(self):
        self.declare(serve="true")
        self.take(self.a, "AUTH-001", "--serve")
        self.assertEqual((self.dir / "preview.serve.log").stat().st_mode & 0o777, 0o600)

    def test_the_guard_refusal_of_a_service_names_the_task_flag(self):
        self.declare(match=["lab1"])
        self.take(self.a)
        r = self.at("guard", input=json.dumps({"session_id": "s2", "cwd": str(self.root), "tool_input": {"command": "ssh lab1"}}))
        self.assertIn("at lease take preview --for <task> --ttl", r.stderr)

    def test_the_seed_example_declares_valid_resources(self):
        example = json.loads((ROOT / "plugins/agents-core/seed/resources.example.json").read_text())
        del example["preview"]["health"]  # no probe of a fixed port
        (self.root / ".agents/resources.json").write_text(json.dumps(example))
        out = self.at("resources", "--json", cwd=self.root)
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertEqual([x["resource"] for x in json.loads(out.stdout)["resources"]], ["lab", "preview", "suite"])

    def test_a_service_needs_a_task_and_other_resources_still_need_a_ttl(self):
        self.declare()
        self.assertEqual(self.at("take", "preview", env=self.a, cwd=self.root).returncode, 2)
        self.assertEqual(self.at("take", "disk", env=self.a, cwd=self.root).returncode, 2)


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

    def test_ids_on_other_local_and_remote_tracking_branches_are_skipped(self):
        def g(*a):
            return subprocess.run(["git", "-C", str(self.main), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                                  check=True, capture_output=True, text=True).stdout.strip()
        base = g("symbolic-ref", "--short", "HEAD")
        for branch, path in (("feat", "_todos/AUTH-007-F_a.md"), ("far", "_todos_archived/AUTH-009-F_b.md")):
            g("checkout", "-q", "-b", branch, base)
            (self.main / "docs/tasks_manager" / path).write_text("x")
            g("add", "-f", f"docs/tasks_manager/{path}"); g("commit", "-q", "-m", branch)
        g("update-ref", "refs/remotes/origin/far", "far")
        g("checkout", "-q", base); g("branch", "-q", "-D", "far")
        self.assertTrue(self.reserve(self.wt).stdout.strip().endswith("AUTH-010-F_thing.md"))

    def test_an_id_with_too_many_digits_on_a_branch_is_ignored(self):
        def g(*a):
            subprocess.run(["git", "-C", str(self.main), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)
        for n in ("999999999", "9223372036854775807"):  # the first would make the next ID outgrow the mark
            (self.main / f"docs/tasks_manager/_todos/AUTH-{n}-F_x.md").write_text("x")
        g("add", "-A"); g("commit", "-q", "-m", "huge")
        self.assertTrue(self.reserve(self.wt).stdout.strip().endswith("AUTH-001-F_thing.md"))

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

    def test_unwritable_state_refuses_and_names_the_path(self):
        blocker = pathlib.Path(self.tmp.name) / "file"
        blocker.write_text("")
        r = self.reserve(self.main, {"XDG_STATE_HOME": str(blocker)})
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertIn(f"{blocker}/agents-template/reserve", r.stderr)
        self.assertEqual(list((self.main / "docs/tasks_manager/_todos").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
