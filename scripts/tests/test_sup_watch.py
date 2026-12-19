#!/usr/bin/env python3
"""Tests for plugins/agents-core/lib/sup_watch.py: one pass of the watcher (through `step`) and the detached process."""
import argparse, contextlib, io, json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "plugins/agents-core/lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lease, sup_state as st, sup_watch as sw
# never the host's notify command: the watcher's clean env drops GIT_CONFIG_*, so the global config is reached through HOME
os.environ.update(HOME=tempfile.mkdtemp(prefix="sup-watch-home-"), GIT_CONFIG_NOSYSTEM="1")
os.environ.pop("XDG_CONFIG_HOME", None)
from test_sup_workers import FAKE_CLAUDE

P = "p"
LIB = ROOT / "plugins/agents-core/lib"
FAKE_AT = """#!/usr/bin/env python3
import os, sys, time
d = os.environ["FAKE_AT_DIR"]
a = sys.argv[1:]
open(d + "/argv.log", "a").write(" ".join(a) + "\\n")
key = "-".join(a[:2])
if os.path.exists(f"{d}/sleep-{key}"): time.sleep(float(open(f"{d}/sleep-{key}").read()))
if os.path.exists(f"{d}/rc-{key}"):
    sys.stderr.write("refused: " + open(f"{d}/rc-{key}").read().strip() + "\\n"); sys.exit(3)
if a[:2] == ["sup", "start-worker"]:  # the real command, so the watcher is tested against the real sup_workers
    sys.path.insert(0, os.environ["FAKE_LIB"])
    import argparse, sup_workers
    top = argparse.ArgumentParser(); sup_workers.register(top.add_subparsers())
    args = top.parse_args(a[1:]); sys.exit(args.func(args))
if a[:2] == ["sup", "worktree"]:
    print(d + "/wt")
"""


def git(path, *a):
    return subprocess.run(["git", "-C", str(path), *a], capture_output=True, text=True, check=True).stdout.strip()


def sid(n):
    return "abcd1234-0000-4000-8000-00000000000%d" % n


class Watch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        t = Path(self.tmp.name).resolve(); self.fake = t / "fake"; (self.fake / "wt").mkdir(parents=True)
        self.old = dict(os.environ); self.addCleanup(lambda: (os.environ.clear(), os.environ.update(self.old)))
        self.cwd = os.getcwd(); self.addCleanup(lambda: os.chdir(self.cwd))
        os.environ.update(AGENTS_SUP_DIR=str(t / "sup"), AGENTS_LEASE_DIR=str(t / "leases"), FAKE_AT_DIR=str(self.fake),
                          AGENTS_NOTIFY_CMD="true",
                          FAKE_DIR=str(self.fake), FAKE_LIB=str(LIB), AGENTS_AT_BIN=str(self.fake / "at"),
                          AGENTS_CLAUDE_BIN=str(self.fake / "claude"), CLAUDE_CONFIG_DIR=str(t / "claude"))
        for k in ("AGENTS_SUPERVISOR", "CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID", "AGENTS_SUP_CHAT_TOKEN", "AGENTS_SUP_TASK", "AGENTS_SUP_ORIG_PATH"):
            os.environ.pop(k, None)
        for name, body in (("at", FAKE_AT), ("claude", FAKE_CLAUDE)):
            (self.fake / name).write_text(body); (self.fake / name).chmod(0o755)
        self.hub = t / "hub"; self.hub.mkdir()
        git(self.hub, "init", "-q", "-b", "main"); git(self.hub, "config", "user.name", "T"); git(self.hub, "config", "user.email", "t@x.invalid")
        git(self.hub, "commit", "-q", "--allow-empty", "-m", "base")
        git(self.hub, "worktree", "add", "-q", "--detach", str(self.fake / "wt"))
        st.set_config(P, hub=str(self.hub))
        import sup_workers
        self.sw = sup_workers
        for name, val in (("POLL_DELAY", 0),):
            old_v = getattr(sup_workers, name); setattr(sup_workers, name, val); self.addCleanup(setattr, sup_workers, name, old_v)
        old_t = sw.TICK_TIMEOUT; self.addCleanup(lambda: setattr(sw, "TICK_TIMEOUT", old_t))

    def row(self, n=1, task="TASK-1", state="running", alive=True, **kw):
        st.set_worker(P, sid(n), **{"task": task, "state": state, "mode": "bg", "cwd": str(self.fake / "wt"), **kw})
        with open(self.fake / "sessions", "a") as f:
            f.write(sid(n) + "\n")
        if not alive:
            self.kill(n)

    def kill(self, n):
        with open(self.fake / "dead", "a") as f:
            f.write(sid(n) + "\n")

    def pack(self, *tasks, parallel=True, state="running", name="pk"):
        st.write_pack(P, {"name": name, "tasks": list(tasks), "parallel": parallel, "state": state})

    def argv(self):
        f = self.fake / "argv.log"
        return f.read_text().splitlines() if f.exists() else []

    def claude(self):
        f = self.fake / "claude.log"
        return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []

    def kinds(self):
        return [e["kind"] for e in st.events_since(P, 0)]

    def state(self, n=1):
        return st.worker_for(P, session=sid(n))["state"]

    def test_dead_worker_is_restarted_twice_then_dead_once_with_one_queue_entry_and_a_notice(self):
        st.set_config(P, land="manual"); self.row(alive=False); self.row(2, "TASK-2")
        for _ in range(2):
            self.assertEqual(sw.step(P, None, tick=False)[:2], ["dead TASK-1, restart %d" % (_ + 1), "restarted TASK-1"])
            self.assertEqual(self.state(), "running")
        self.assertEqual(self.state(2), "running")
        self.assertEqual(sw.step(P, None, tick=False), ["dead TASK-1", "notified dead TASK-1"])
        self.assertEqual(self.state(), "stopped"); self.assertEqual(sw.step(P, None, tick=False), [])
        self.assertEqual(self.kinds(), ["restarted", "restarted", "dead"])
        self.assertEqual([e.get("reason") for e in st.events_since(P, 0) if e["kind"] == "restarted"], ["dead", "dead"])
        self.assertEqual([(q["source"], q["blocking"], q["task"]) for q in st.queue(P)], [("watcher", False, "TASK-1")])
        self.assertIn("notify p: dead TASK-1", self.argv())
        resumes = [c for c in self.claude() if "--resume" in c["argv"]]
        self.assertEqual(resumes[0]["argv"][-1], "Continue the task. Read your answers with: at sup inbox --task TASK-1")

    def test_a_waiting_worker_whose_session_is_reaped_is_parked_and_the_answer_wakes_it(self):
        st.set_config(P, land="manual"); self.row(state="waiting", waiting_for="Q1", alive=False)
        self.assertEqual(sw.step(P, None, tick=False), ["parked TASK-1 (session gone while waiting for Q1)"])
        self.assertEqual(sw.step(P, None, tick=False), [])
        row = st.worker_for(P, session=sid(1))
        self.assertEqual((row["state"], row.get("restarts", 0), self.kinds()), ("waiting", 0, []))
        st.inbox_add(P, "TASK-1", "yes"); st.set_worker(P, sid(1), state="stopped", waiting_for=None)  # what `at sup answer` does
        self.assertEqual(sw.step(P, None, tick=False), ["restarted TASK-1"]); self.assertEqual(self.kinds(), ["restarted"])

    def transcript(self, n=1, text="Working.", ago=0.0):
        """The session's transcript under $CLAUDE_CONFIG_DIR/projects, its last assistant message `text`, written `ago` s ago."""
        d = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / "-wt"; d.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - ago))
        f = d / f"{sid(n)}.jsonl"
        f.write_text(json.dumps({"type": "assistant", "uuid": f"u{n}-{ts}", "timestamp": ts,
                                 "message": {"content": [{"type": "text", "text": text}]}}) + "\n")
        os.utime(f, (time.time() - ago, time.time() - ago))
        return f

    def test_a_usage_limit_parks_the_worker_with_one_notice_skips_ticks_and_wakes_it_after_the_reset(self):
        st.set_config(P, land="manual"); self.row(); self.row(2, "TASK-2")
        at = time.gmtime(time.time() + 3 * 3600)
        clock = f"{(at.tm_hour % 12) or 12}:{at.tm_min:02d}{'pm' if at.tm_hour >= 12 else 'am'}"
        for n in (1, 2):
            self.transcript(n, f"You've hit your 5-hour limit \u00b7 resets {clock} (UTC)", ago=60)
        with st.locked(P): st.emit(P, "ask", "TASK-3", sid(3))  # an event a tick would handle
        acts = sw.step(P, None)
        self.assertEqual([a.split(" until ")[0] for a in acts], ["limited TASK-1", "limited TASK-2", "notified limited TASK-1"])
        self.assertEqual(self.kinds(), ["ask", "limited", "limited"]); self.assertEqual(len(st.queue(P)), 1)
        self.assertNotIn("sup tick", " ".join(self.argv()))  # no tick while the account is limited
        self.kill(1)  # a limited session that exits is not dead: it waits for the reset
        self.assertEqual(sw.step(P, None, tick=False), [])
        st.set_worker(P, sid(1), limited=st.now()); st.set_worker(P, sid(2), limited="2020-01-01T00:00:00+0000")
        self.assertEqual(sw.step(P, None, tick=False), ["restarted TASK-2 (limit)"])  # TASK-1 within the grace after the reset
        resume = [c["argv"] for c in self.claude() if "--resume" in c["argv"]]
        self.assertEqual(resume, [["--bg", "--resume", sid(2), self.sw.LIMIT_TEXT.format(task="TASK-2")]])
        self.assertEqual(sw.step(P, None, tick=False), [])  # the same limit message is not read as a new limit
        self.assertEqual(st.worker_for(P, session=sid(2)).get("limited"), None)

    def test_an_answer_wake_clears_a_stale_limit_so_no_second_wake_follows(self):
        st.set_config(P, land="manual"); self.row(state="stopped", limited="2020-01-01T00:00:00+0000")
        st.inbox_add(P, "TASK-1", "go")
        self.assertEqual(sw.step(P, None, tick=False), ["restarted TASK-1"])
        self.assertIsNone(st.worker_for(P, session=sid(1)).get("limited"))
        self.assertEqual(sw.step(P, None, tick=False), [])
        self.assertEqual(len([c for c in self.claude() if "--resume" in c["argv"]]), 1)

    def test_a_silent_running_worker_gets_one_stalled_wake_unless_its_task_holds_a_lease_or_runs_a_background_command(self):
        st.set_config(P, land="manual", stall_minutes=30); self.row(); self.transcript(1, ago=31 * 60)
        self.row(2, "TASK-2"); self.transcript(2, ago=29 * 60)
        with lease.locked() as d:
            lease.write(d, "lab", {"pid": os.getpid(), "pid_start": lease.start_time(os.getpid()), "session": None,
                                   "task": "TASK-1", "start": time.time(), "ttl": 60})
        self.assertEqual(sw.step(P, None, tick=False), [])  # a job of the task holds a lease
        (Path(os.environ["AGENTS_LEASE_DIR"]) / "lab.json").unlink()
        f, old = self.transcript(1, ago=31 * 60), time.time() - 31 * 60
        started = {"type": "user", "toolUseResult": {"stdout": "", "backgroundTaskId": "b1"},
                   "message": {"content": [{"type": "tool_result", "content": "Command running in background with ID: b1."}]}}
        started2 = {**started, "toolUseResult": {"stdout": "", "backgroundTaskId": "b2"}}
        with open(f, "a") as fh: fh.write(json.dumps(started) + "\n" + json.dumps(started2) + "\n")
        os.utime(f, (old, old))
        self.assertEqual(sw.step(P, None, tick=False), [])  # a background command still runs: a wake would stop it
        ended = {"type": "user", "message": {"content": "<task-notification>\n<task-id>b1</task-id>\n<status>completed</status>"}}
        with open(f, "a") as fh: fh.write(json.dumps(ended) + "\n")
        os.utime(f, (old, old))
        self.assertEqual(sw.step(P, None, tick=False), [])  # b2 still runs
        queued = {"type": "attachment", "attachment": {"type": "queued_command",  # the notice as it lands mid-turn
                                                       "prompt": "<task-notification>\n<task-id>b2</task-id>\n<status>completed</status>"}}
        with open(f, "a") as fh: fh.write(json.dumps(queued) + "\n")
        os.utime(f, (old, old))
        self.assertEqual(sw.step(P, None, tick=False), ["stalled TASK-1", "restarted TASK-1 (stalled)"])
        self.assertEqual(sw.step(P, None, tick=False), [])  # once per silence
        self.assertEqual(self.kinds(), ["stalled", "restarted"])
        self.assertEqual(len([c for c in self.claude() if "--resume" in c["argv"]]), 1)

    def test_a_failing_agents_call_declares_nobody_dead_and_one_call_serves_every_row(self):
        self.row(); self.row(2, "TASK-2")
        self.assertEqual(sw.step(P, None, tick=False), [])
        self.assertEqual(len([c for c in self.claude() if c["argv"][0] == "agents"]), 1)
        (self.fake / "agents.fail").write_text(""); self.kill(1)
        self.assertEqual(sw.step(P, None, tick=False), []); self.assertEqual(self.kinds(), [])
        self.assertEqual((self.state(), self.state(2)), ("running", "running"))

    def test_an_unknown_stale_starting_row_is_dropped_and_a_fresh_one_is_left(self):
        st.set_worker(P, sid(1), task="TASK-1", state="starting", started=st.now())
        st.set_worker(P, sid(2), task="TASK-2", state="starting", started="2020-01-01T00:00:00+0000")
        self.assertEqual(sw.step(P, None, tick=False), ["start abandoned TASK-2"])
        self.assertEqual([w["task"] for w in st.workers(P)], ["TASK-1"])

    def test_overdue_and_owed_leases_each_give_one_event(self):
        gone = subprocess.run([sys.executable, "-c", "import os; print(os.getpid())"], capture_output=True, text=True)
        with lease.locked() as d:
            me = {"pid": os.getpid(), "pid_start": lease.start_time(os.getpid()), "session": None, "task": "TASK-1",
                  "start": time.time() - 7200, "ttl": 1}
            lease.write(d, "lab", me)
            lease.write(d, "target", {**me, "pid": int(gone.stdout), "pid_start": None, "restore": True})
            lease.write(d, "fresh", {**me, "start": time.time(), "ttl": 60})
        acts = sw.step(P, None, tick=False)
        self.assertEqual(sorted(a for a in acts if not a.startswith("notified")), ["overdue lab", "owed target"])
        self.assertEqual(sw.step(P, None, tick=False), [])
        ev = {e["kind"]: e for e in st.events_since(P, 0)}
        self.assertEqual((ev["overdue"]["resource"], ev["owed"]["resource"], ev["owed"]["task"]), ("lab", "target", "TASK-1"))
        self.assertEqual(len(st.queue(P)), 2)  # both reach the owner without a tick

    def test_unread_answer_wakes_a_stopped_row_in_its_cwd_with_the_task_environment_once(self):
        self.row(state="stopped"); self.row(2, "TASK-2", state="stopped"); st.inbox_add(P, "TASK-1", "go")
        os.chdir("/")
        self.assertEqual(sw.step(P, None, tick=False), ["restarted TASK-1"])
        resume = [c for c in self.claude() if "--resume" in c["argv"]]
        self.assertEqual([c["argv"] for c in resume], [["--bg", "--resume", sid(1), "Read your answers with: at sup inbox --task TASK-1"]])
        self.assertEqual(resume[0]["cwd"], str(self.fake / "wt"))  # its env: the --settings saved at launch, not this process's
        self.assertEqual(self.kinds(), ["restarted"]); self.assertEqual(self.state(), "running")
        self.assertEqual(st.events_since(P, 0)[0]["reason"], "answer")
        self.assertEqual(sw.step(P, None, tick=False), [])

    def test_an_acknowledged_entry_never_wakes_again(self):
        self.row(state="stopped"); st.inbox_add(P, "TASK-1", "go"); st.inbox_ack(P, "TASK-1", "A1")
        self.assertEqual(sw.step(P, None, tick=False), []); self.assertEqual(self.claude(), [])

    def test_wake_gives_up_after_three_failures_with_one_dead_event_and_a_new_answer_tries_again(self):
        self.row(state="stopped"); st.inbox_add(P, "TASK-1", "go"); (self.fake / "resume.copy").write_text("")
        for _ in range(5): sw.step(P, None, tick=False)
        self.assertEqual(len([c for c in self.claude() if "--resume" in c["argv"]]), 3); self.assertEqual(self.kinds(), ["dead"])
        st.inbox_add(P, "TASK-1", "again")
        sw.step(P, None, tick=False)
        self.assertEqual(len([c for c in self.claude() if "--resume" in c["argv"]]), 4)

    def test_a_headless_wake_stores_the_pid_so_the_next_pass_sees_a_live_row(self):
        (self.fake / "hold").write_text("4"); self.row(state="stopped", mode="headless", pid=999999999, restarts=2)
        st.inbox_add(P, "TASK-1", "go")
        self.assertEqual(sw.step(P, None, tick=False), ["restarted TASK-1"])
        pid = st.worker_for(P, session=sid(1))["pid"]; self.assertNotEqual(pid, 999999999)
        for _ in range(3): self.assertEqual(sw.step(P, None, tick=False), [])  # alive: no `dead`, no second resume
        time.sleep(0.5); self.assertEqual(len([c for c in self.claude() if "--resume" in c["argv"]]), 1)
        self.assertEqual(self.kinds(), ["restarted"]); os.kill(pid, 9)

    def test_an_unacked_answer_wakes_once_and_a_final_dead_is_not_woken_or_declared_again(self):
        st.set_config(P, land="manual"); self.row(state="stopped"); st.inbox_add(P, "TASK-1", "go")
        resumes = lambda: len([c for c in self.claude() if "--resume" in c["argv"]])
        sw.step(P, None, tick=False)
        for _ in range(3):
            st.set_worker(P, sid(1), state="waiting", waiting_for=None)  # parked again, answer still unacked
            self.assertEqual(sw.step(P, None, tick=False), [])
        self.assertEqual(resumes(), 1)
        self.kill(1); st.set_worker(P, sid(1), state="running", restarts=2)
        self.assertEqual(sw.step(P, None, tick=False), ["dead TASK-1", "notified dead TASK-1"])
        for _ in range(3): self.assertEqual(sw.step(P, None, tick=False), [])
        self.assertEqual((resumes(), self.kinds().count("dead")), (1, 1))
        st.inbox_add(P, "TASK-1", "new")  # a new entry: the wake makes the dead notice stale
        self.assertEqual(sw.step(P, None, tick=False), ["restarted TASK-1", "closed Q1: moot: TASK-1 restarted (event 3)"])
        self.assertEqual(resumes(), 2)

    def test_an_owner_touch_gives_a_final_dead_row_its_restarts_back(self):
        st.set_config(P, land="manual"); self.row(restarts=2, alive=False); st.inbox_add(P, "TASK-1", "go"); sw.step(P, None, tick=False)
        st.touch(P, "answered Q1"); sw.step(P, None, tick=False)
        self.assertEqual(self.state(), "running")

    def test_a_lease_whose_task_is_free_text_still_gives_overdue_and_the_pass_goes_on(self):
        with lease.locked() as d:
            lease.write(d, "lab", {"pid": os.getpid(), "pid_start": lease.start_time(os.getpid()), "session": "x",
                                   "task": "nightly build", "start": time.time() - 7200, "ttl": 1})
        self.assertEqual(sw.step(P, None, tick=False)[0], "overdue lab")
        self.assertEqual(st.events_since(P, 0)[0]["resource"], "lab")

    def test_a_part_that_raises_is_logged_and_the_next_part_still_runs(self):
        old = sw._leases; self.addCleanup(setattr, sw, "_leases", old)
        def boom(*a): raise RuntimeError("kaput")
        sw._leases = boom
        st.set_worker(P, sid(2), task="TASK-2", state="starting", started="2020-01-01T00:00:00+0000")
        self.assertEqual(sw.step(P, None, tick=False), ["start abandoned TASK-2"])
        self.assertIn("kaput", (st.profile_dir(P) / "watch.log").read_text())

    def test_a_dead_row_whose_task_is_archived_on_its_branch_is_done_not_dead(self):
        st.set_config(P, land="manual")
        (self.hub / "docs/tasks_manager/_todos_archived").mkdir(parents=True)
        (self.hub / "docs/tasks_manager/_todos_archived/TASK-1-F_x.md").write_text("x")
        git(self.hub, "add", "-A"); git(self.hub, "commit", "-q", "-m", "archive")
        self.row(alive=False)
        self.assertEqual(sw.step(P, None, tick=False), ["done TASK-1 (inferred)"])
        self.assertEqual((self.state(), self.kinds()), ("done", ["done"])); self.assertTrue(st.events_since(P, 0)[0]["inferred"])
        self.assertEqual([c for c in self.claude() if "--resume" in c["argv"]], [])

    def test_a_landed_task_settles_its_row_and_closes_the_watchers_queue_entries(self):
        self.row(state="stopped", restarts=2); st.set_config(P, land="manual")
        st.queue_add(P, "TASK-1", "dead TASK-1", source="watcher", blocking=False)
        st.queue_add(P, "TASK-1", "worker question", source="worker")
        self.assertEqual(sw.step(P, None, tick=False), [])
        with st.locked(P): st.emit(P, "landed", "TASK-1", sid(1))
        self.assertEqual(sw.step(P, None, tick=False), ["settled TASK-1"])
        self.assertEqual(self.state(), "done"); self.assertEqual([q["source"] for q in st.queue(P)], ["worker"])

    def test_the_commands_but_run_refuse_in_a_worker_session(self):
        os.environ["AGENTS_SUP_TASK"] = "TASK-1"; a = argparse.Namespace(profile=P, interval=1.0, no_tick=True)
        self.assertEqual([sw.cmd_once(a), sw.cmd_status(a), sw.cmd_start(a), sw.cmd_stop(a)], [3, 3, 3, 3])
        self.assertEqual(self.argv(), [])

    def test_free_resource_adds_an_inbox_entry_once_and_the_next_pass_wakes(self):
        self.row(state="waiting", waiting_for="full-suite")
        with st.locked(P): st.emit(P, "need", "TASK-1", sid(1), resource="full-suite", minutes=20)
        self.assertEqual(sw.step(P, None, tick=False), ["free full-suite for TASK-1"])
        self.assertEqual(st.inbox(P, "TASK-1")[0]["text"], 'free: run "at sup need full-suite --minutes 20" again')
        self.assertEqual(sw.step(P, None, tick=False), ["restarted TASK-1"])
        st.set_worker(P, sid(1), state="waiting", waiting_for="full-suite")
        st.inbox_ack(P, "TASK-1", "A1")
        self.assertEqual(sw.step(P, None, tick=False), [])

    def test_free_resource_needs_a_grant_or_auto_and_a_free_lease(self):
        self.row(state="waiting", waiting_for="lab")
        with st.locked(P): st.emit(P, "need", "TASK-1", sid(1), resource="lab", minutes=5)
        self.assertEqual(sw.step(P, None, tick=False), [])
        with st.locked(P): st.emit(P, "granted", "TASK-1", sid(1), resource="lab")
        with lease.locked() as d:
            lease.write(d, "lab", {"pid": os.getpid(), "pid_start": lease.start_time(os.getpid()), "session": None,
                                   "start": time.time(), "ttl": 60})
        self.assertEqual(sw.step(P, None, tick=False), [])
        (Path(os.environ["AGENTS_LEASE_DIR"]) / "lab.json").unlink()
        self.assertEqual(sw.step(P, None, tick=False), ["free lab for TASK-1"])

    def test_a_queued_grant_wakes_the_waiting_worker_when_the_holder_releases(self):
        held = Path(os.environ["AGENTS_LEASE_DIR"]) / "lab.json"
        self.row(1, "TASK-1", state="waiting", waiting_for="lab")
        with st.locked(P):
            st.emit(P, "need", "TASK-1", sid(1), resource="lab", minutes=15)
            st.emit(P, "granted", "TASK-1", resource="lab", queued=True, minutes=60)
        with lease.locked() as d:
            lease.write(d, "lab", {"pid": os.getpid(), "pid_start": lease.start_time(os.getpid()), "session": None,
                                   "task": "TASK-9", "start": time.time(), "ttl": 60})
        self.assertEqual(sw.step(P, None, tick=False), [])  # still held: it stays waiting, nobody is woken
        held.unlink()
        self.assertEqual(sw.step(P, None, tick=False), ["free lab for TASK-1"])
        self.assertEqual(st.inbox(P, "TASK-1")[0]["text"], 'free: run "at sup need lab --minutes 60" again')  # the granted length

    def test_a_ticks_escalation_closes_once_its_need_is_handled(self):
        self.row(state="waiting", waiting_for="lab")
        with st.locked(P):
            st.emit(P, "need", "TASK-1", sid(1), resource="lab", minutes=5)
            q = st.queue_add(P, "TASK-1", "The tick could not handle event 1", source="tick"); st.queue_mark(P, q, event=1, after=1)
        self.assertEqual(sw.step(P, None, tick=False), ["all packs blocked on you: Q1"])  # its only worker waits on it
        with st.locked(P): st.emit(P, "denied", "TASK-1", resource="lab", reason="not in the task file")
        self.assertEqual(sw.step(P, None, tick=False), ["closed Q1: handled: lab was granted, denied or released"])
        self.assertEqual(st.queue(P, open_only=False)[0]["by"], "sup")

    def test_one_notice_when_every_live_worker_waits_on_the_owner_then_a_reminder_at_the_interval(self):
        self.row(1, "TASK-1", state="waiting", waiting_for="Q1"); self.row(2, "TASK-2", state="waiting", waiting_for="Q2")
        st.queue_add(P, "TASK-1", "which db?", recommendation="pg"); st.queue_add(P, "TASK-2", "which port?")
        st.queue_mark(P, "Q1", for_owner=True, note="owner call: db")
        notes = lambda: [l for l in self.argv() if l.startswith("notify")]
        self.assertEqual(sw.step(P, None, tick=False), [])  # TASK-2 waits on the supervisor, not the owner
        st.queue_mark(P, "Q2", for_owner=True, note="owner call: port")
        self.assertEqual(sw.step(P, None, tick=False), ["all packs blocked on you: Q1,Q2"])
        self.assertEqual(sw.step(P, None, tick=False), [])  # exactly one notice
        self.assertEqual(len(notes()), 1); self.assertIn("Q1 TASK-1: owner call: db (recommend: pg); Q2 TASK-2", notes()[0])
        def age(sec):
            m = json.loads((st.profile_dir(P) / "watch.json").read_text()); m["owner"]["at"] -= sec
            (st.profile_dir(P) / "watch.json").write_text(json.dumps(m))
        age(3600); self.assertEqual(sw.step(P, None, tick=False), [])  # owner_remind_minutes is off by default
        st.set_config(P, owner_remind_minutes=30)
        self.assertEqual(sw.step(P, None, tick=False), ["still waiting on you: Q1,Q2"])
        self.assertEqual(sw.step(P, None, tick=False), [])
        age(1801); self.assertEqual(sw.step(P, None, tick=False), ["still waiting on you: Q1,Q2"])
        self.assertEqual(len(notes()), 3)
        self.row(3, "TASK-3")  # a worker that runs: not every worker is blocked, so no reminder
        age(1801); self.assertEqual(sw.step(P, None, tick=False), []); self.assertEqual(len(notes()), 3)

    def test_a_refused_start_is_retried_only_after_an_owner_touch_or_a_pack_change(self):
        self.pack("TASK-1", "TASK-2"); (self.fake / "rc-sup-start-worker").write_text("over the cap\n")
        self.assertEqual(sw.step(P, None, tick=False), ["start_refused TASK-1", "start_refused TASK-2",
                                                       "notified start_refused TASK-1", "notified start_refused TASK-2"])
        starts = lambda: [l for l in self.argv() if l.startswith("sup start-worker")]
        self.assertEqual(starts()[0], f"sup start-worker TASK-1 --profile {P}"); self.assertEqual(len(starts()), 2)
        self.assertEqual(st.events_since(P, 0)[0]["reason"], "refused: over the cap")
        self.assertEqual(sw.step(P, None, tick=False), []); self.assertEqual(len(starts()), 2)
        self.assertEqual(len((st.profile_dir(P) / "watch.log").read_text().splitlines()), 6)  # no line per pass
        st.touch(P, "answered Q1")
        self.assertEqual(sw.step(P, None, tick=False), []); self.assertEqual(len(starts()), 4)  # same reason: no new event
        self.pack("TASK-1", "TASK-2", "TASK-3")
        sw.step(P, None, tick=False); self.assertEqual(len(starts()), 7)
        self.assertEqual(st.events_since(P, 0)[-1]["task"], "TASK-3")
        (self.fake / "rc-sup-start-worker").unlink(); st.touch(P, "again")
        self.assertEqual([a for a in sw.step(P, None, tick=False) if a.startswith("started")], ["started TASK-1", "started TASK-2", "started TASK-3"])

    def test_a_failed_claude_start_leaves_no_row_and_the_retry_after_a_touch_starts_the_worker(self):
        self.pack("TASK-1"); (self.fake / "bg.fail").write_text("no network")
        self.assertEqual(sw.step(P, None, tick=False), ["start_refused TASK-1", "notified start_refused TASK-1"])
        self.assertEqual(st.workers(P), []); self.assertIn("no network", st.events_since(P, 0)[0]["reason"])
        (self.fake / "bg.fail").unlink(); self.assertEqual(sw.step(P, None, tick=False), [])
        st.touch(P, "answered Q1")
        self.assertEqual(sw.step(P, None, tick=False), ["started TASK-1", "closed Q1: moot: TASK-1 started (event 2)"])  # the notice closes itself
        q = st.queue(P, open_only=False)[0]; self.assertEqual((q["by"], q["notice"]), ("sup", "start_refused")); self.assertEqual(st.queue(P), [])
        self.assertEqual((st.worker_for(P, task="TASK-1")["state"], self.kinds()), ("running", ["start_refused", "started"]))

    def test_an_untrusted_workspace_switches_the_profile_to_headless_and_retries_in_the_same_pass(self):
        self.pack("TASK-1"); (self.fake / "bg.fail").write_text("")
        (self.fake / "hold").write_text("4")  # the headless worker lives across both steps: without it the second step may see it dead
        self.assertEqual(sw.step(P, None, tick=False), ["started TASK-1"])
        self.assertEqual((st.config(P)["worker_mode"], st.worker_for(P, task="TASK-1")["mode"]), ("headless", "headless"))
        self.assertIn("worker_mode is now headless", (st.profile_dir(P) / "watch.log").read_text())
        self.pack("TASK-1", "TASK-2")
        self.assertEqual(sw.step(P, None, tick=False), ["started TASK-2"])
        self.assertIn(f"sup start-worker TASK-2 --headless --profile {P}", self.argv())  # the config key is passed on

    def test_an_untrusted_added_folder_switches_to_headless_too(self):
        self.pack("TASK-1")
        # This launch returns before the detached fake writes its log. Wait for its last fixture write before cleanup.
        with (self.fake / "claude").open("a") as script:
            script.write('\nif a[:1] == ["-p"]:\n    sys.stdout.flush()\n    open(d + "/headless-finished", "w").close()\n')
        (self.fake / "bg.fail").write_text("Added folder not trusted: /hub/shared (part of the repository at /hub). Leave out its --add-dir")
        self.assertEqual(sw.step(P, None, tick=False), ["started TASK-1"])
        self.assertEqual(st.worker_for(P, task="TASK-1")["mode"], "headless")
        finished = self.fake / "headless-finished"
        deadline = time.monotonic() + 10
        while not finished.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(finished.exists(), "headless fixture process did not finish its writes")

    def test_a_claude_start_failure_is_retried_after_5_then_15_minutes_and_a_task_file_edit_retries_at_once(self):
        self.pack("TASK-1"); (self.fake / "bg.fail").write_text("no network")
        todo = self.hub / "docs/tasks_manager/_todos"; todo.mkdir(parents=True); (todo / "TASK-1-F_x.md").write_text("a")
        starts = lambda: [l for l in self.argv() if l.startswith("sup start-worker")]
        def age(sec):
            m = json.loads((st.profile_dir(P) / "watch.json").read_text()); m["start_backoff"]["TASK-1"]["at"] -= sec
            (st.profile_dir(P) / "watch.json").write_text(json.dumps(m))
        sw.step(P, None, tick=False); sw.step(P, None, tick=False); self.assertEqual(len(starts()), 1)
        age(301); sw.step(P, None, tick=False); self.assertEqual(len(starts()), 2)
        age(301); sw.step(P, None, tick=False); self.assertEqual(len(starts()), 2)  # the second wait is 15 minutes
        age(900); sw.step(P, None, tick=False); self.assertEqual(len(starts()), 3)
        age(10 ** 6); sw.step(P, None, tick=False); self.assertEqual(len(starts()), 3)  # then only on a key change
        (todo / "TASK-1-F_x.md").write_text("b"); sw.step(P, None, tick=False); self.assertEqual(len(starts()), 4)
        self.assertEqual(self.kinds().count("start_refused"), 1)  # the owner is told once

    def test_a_refusal_that_only_names_claude_is_not_a_claude_failure_and_an_old_memory_is_retried(self):
        self.pack("TASK-2", name="claude-hooks")
        todo = self.hub / "docs/tasks_manager/_todos"; todo.mkdir(parents=True)
        (todo / "TASK-2-x.md").write_text("# x\n\n| Blocked by | TASK-9 |\n")
        starts = lambda: [l for l in self.argv() if l.startswith("sup start-worker TASK-2")]
        mem = lambda: json.loads((st.profile_dir(P) / "watch.json").read_text())
        for n in range(1, 5):  # four refusals, each after 5 minutes: never the 15 minutes or the stop of a claude failure
            sw.step(P, None, tick=False); self.assertEqual(len(starts()), n); self.assertEqual(mem()["start_backoff"]["TASK-2"]["n"], 0)
            m = mem(); m["start_backoff"]["TASK-2"]["at"] -= 301; (st.profile_dir(P) / "watch.json").write_text(json.dumps(m))
        m = mem(); del m["start_backoff"]["TASK-2"]; (st.profile_dir(P) / "watch.json").write_text(json.dumps(m))  # as 1.17.0 left it
        sw.step(P, None, tick=False); self.assertEqual(len(starts()), 5)

    def test_a_start_refused_before_claude_is_retried_every_5_minutes_and_starts_once_the_cause_is_gone(self):
        self.pack("TASK-2")
        todo = self.hub / "docs/tasks_manager/_todos"; todo.mkdir(parents=True)
        (todo / "TASK-2-x.md").write_text("# x\n\n| Blocked by | TASK-9 |\n")  # open and outside the pack: offered, refused
        starts = lambda: [l for l in self.argv() if l.startswith("sup start-worker TASK-2")]
        def age(sec):
            m = json.loads((st.profile_dir(P) / "watch.json").read_text()); m["start_backoff"]["TASK-2"]["at"] -= sec
            (st.profile_dir(P) / "watch.json").write_text(json.dumps(m))
        sw.step(P, None, tick=False); sw.step(P, None, tick=False); self.assertEqual(len(starts()), 1)
        st.emit(P, "landed", task="TASK-9")  # the cause goes away; nothing the key sees changes
        sw.step(P, None, tick=False); self.assertEqual(len(starts()), 1)
        age(301); self.assertEqual(sw.step(P, None, tick=False), ["started TASK-2", "closed Q1: moot: TASK-2 started (event 3)"])
        self.assertEqual(len(starts()), 2)
        self.assertEqual(self.kinds().count("start_refused"), 1)  # the owner is told once

    def test_a_session_not_yet_in_agents_is_waited_for_and_one_that_never_shows_is_not_orphaned(self):
        self.pack("TASK-1"); (self.fake / "agents.skip").write_text("2")
        self.assertEqual(sw.step(P, None, tick=False), ["started TASK-1"])
        self.assertEqual(st.worker_for(P, task="TASK-1")["state"], "running")
        st.drop_worker(P, st.worker_for(P, task="TASK-1")["session"]); (self.fake / "agents.fail").write_text("")
        st.touch(P, "x")
        acts = sw.step(P, None, tick=False)
        self.assertEqual(acts[0], "start_refused TASK-1"); self.assertEqual(st.workers(P), [])
        self.assertEqual(self.claude()[-1]["argv"][0], "stop")

    def test_the_cap_is_never_exceeded_across_a_wake_and_a_start(self):
        st.set_config(P, cap=1); self.pack("TASK-1", "TASK-2"); self.row(state="stopped"); st.inbox_add(P, "TASK-1", "go")
        self.assertEqual(sw.step(P, None, tick=False), ["restarted TASK-1"])
        self.assertEqual(len(st.live_workers(P)), 1); self.assertFalse([l for l in self.argv() if "start-worker" in l])
        st.set_worker(P, sid(1), state="stopped"); st.inbox_add(P, "TASK-1", "again"); (self.fake / "resume.copy").write_text("")
        why = "wake failed TASK-1: resume: claude started a copy e8ad3784 instead (stopped)"
        self.assertEqual(sw.step(P, None, tick=False), [why])
        self.assertIn(why, (st.profile_dir(P) / "watch.log").read_text())  # the reason reaches the log
        self.assertFalse([l for l in self.argv() if "start-worker" in l])  # a row due for a wake keeps its slot

    def test_a_paused_pack_gets_no_start_wake_or_landing_and_an_owner_stop_is_never_woken(self):
        self.pack("TASK-1", "TASK-2", "TASK-3", state="paused")
        self.row(1, "TASK-1", state="stopped"); st.inbox_add(P, "TASK-1", "go")
        self.row(2, "TASK-2", state="done")
        self.assertEqual(sw.step(P, None, tick=False), [])
        self.assertEqual(self.argv(), []); self.assertEqual(self.claude(), [])
        self.pack("TASK-1", "TASK-2", "TASK-3")
        st.set_config(P, land="manual")
        st.set_worker(P, sid(1), stopped_by="owner")
        self.assertEqual(sw.step(P, None, tick=False), ["started TASK-3"]); self.assertEqual(self.state(), "stopped")
        self.assertEqual([c for c in self.claude() if "--resume" in c["argv"]], [])

    def test_a_refused_landing_is_retried_only_when_the_branch_tip_changes_or_the_owner_touches(self):
        self.pack("TASK-1"); self.row(state="done"); (self.fake / "rc-sup-land").write_text("conflict\n")
        git(self.hub, "branch", "task/TASK-1")
        lands = lambda: [l for l in self.argv() if l.startswith("sup land")]
        self.assertEqual(sw.step(P, None, tick=False), ["land_refused TASK-1", "notified land_refused TASK-1"])
        self.assertEqual(sw.step(P, None, tick=False), []); self.assertEqual(len(lands()), 1)
        git(self.hub, "checkout", "-q", "task/TASK-1"); git(self.hub, "commit", "-q", "--allow-empty", "-m", "fix"); git(self.hub, "checkout", "-q", "main")
        self.assertEqual(sw.step(P, None, tick=False)[0], "land_refused TASK-1"); self.assertEqual(len(lands()), 2)
        sw.step(P, None, tick=False); self.assertEqual(len(lands()), 2)
        st.touch(P, "answered Q1"); sw.step(P, None, tick=False); self.assertEqual(len(lands()), 3)
        self.assertEqual(len(st.queue(P)), 1)
        self.assertEqual(sum(cmd.startswith("notify ") for cmd in self.argv()), 1)
        (self.fake / "rc-sup-land").write_text("missing review\n")
        st.touch(P, "review"); sw.step(P, None, tick=False)
        self.assertEqual(len(st.queue(P)), 2)
        (self.fake / "rc-sup-land").unlink()
        st.touch(P, "again"); self.assertEqual(sw.step(P, None, tick=False), ["landed TASK-1", "settled TASK-1"])  # the open land_refused entry is closed
        self.assertEqual(self.kinds().count("landed"), 1); self.assertEqual(sw.step(P, None, tick=False), [])

    def test_a_refusal_the_worker_can_fix_restarts_it_twice_then_reaches_the_owner_as_a_blocking_entry(self):
        self.pack("TASK-1"); self.row(state="done"); git(self.hub, "branch", "task/TASK-1")
        (self.fake / "rc-sup-land").write_text("conflict landing TASK-1; resolve in the task worktree: a.txt\n")
        (self.fake / "hold").write_text("4")

        def again(n):  # the restarted worker closes out again on a new tip and stops
            git(self.hub, "checkout", "-q", "task/TASK-1"); git(self.hub, "commit", "-q", "--allow-empty", "-m", f"fix {n}")
            git(self.hub, "checkout", "-q", "main")
            st.set_worker(P, st.worker_for(P, task="TASK-1")["session"], state="done")

        for n in (1, 2):
            acts = sw.step(P, None, tick=False)
            self.assertIn(f"restarted TASK-1 (land_refused {n}/2)", acts)
            self.assertFalse([a for a in acts if "notif" in a]); self.assertEqual(st.queue(P), [])  # the owner is not needed yet
            again(n)
        self.assertEqual(sum(l.startswith(f"sup start-worker TASK-1 --repair") for l in self.argv()), 2)
        self.assertIn("landing refused: refused: conflict landing TASK-1", st.inbox(P, "TASK-1")[0]["text"])
        acts = sw.step(P, None, tick=False)  # the third refusal is the owner's
        self.assertEqual(acts, ["land_refused TASK-1", "notified land_refused TASK-1"])
        q = st.queue(P)[0]; self.assertTrue(q["blocking"] and q["for_owner"])
        self.assertIn("BLOCKING", __import__("sup_digest").digest(P, self.hub))

    def test_a_running_pack_without_a_live_worker_tells_the_owner_once_and_closes_the_entry_when_it_moves(self):
        self.pack("TASK-1"); self.row(state="done"); st.set_config(P, land="manual")  # nothing starts or lands it
        self.assertEqual(sw.step(P, None, tick=False), [])  # the idle clock starts

        def age(sec):
            m = json.loads((st.profile_dir(P) / "watch.json").read_text()); m["pack_idle"]["pk"]["since"] -= sec
            (st.profile_dir(P) / "watch.json").write_text(json.dumps(m))
        age(14 * 60); self.assertEqual(sw.step(P, None, tick=False), [])
        age(60); self.assertEqual(sw.step(P, None, tick=False), ["notified pack stalled pk"])
        q = st.queue(P)[0]; self.assertTrue(q["blocking"] and q["for_owner"]); self.assertIn("TASK-1 stopped", q["question"])
        age(3600); self.assertEqual(sw.step(P, None, tick=False), [])  # told once
        st.set_worker(P, sid(1), state="running")
        self.assertEqual(sw.step(P, None, tick=False), [f"closed {q['id']}: pack pk moves again"]); self.assertEqual(st.queue(P), [])
        st.set_config(P, pack_stall_minutes=0); st.set_worker(P, sid(1), state="done")
        self.assertEqual(sw.step(P, None, tick=False), [])
        self.assertNotIn("pk", json.loads((st.profile_dir(P) / "watch.json").read_text()).get("pack_idle", {}))  # off: no clock

    def test_a_refusal_only_the_owner_can_fix_never_restarts_the_worker(self):
        self.pack("TASK-1"); self.row(state="done"); git(self.hub, "branch", "task/TASK-1")
        (self.fake / "rc-sup-land").write_text("landing checkout /hub has uncommitted changes: x.txt\n")
        self.assertEqual(sw.step(P, None, tick=False), ["land_refused TASK-1", "notified land_refused TASK-1"])
        self.assertFalse([l for l in self.argv() if "start-worker" in l])
        self.assertTrue(st.queue(P)[0]["for_owner"])

    def test_a_dirty_hub_refusal_is_retried_once_the_hub_is_committed_without_a_touch(self):
        self.pack("TASK-1"); self.row(state="done"); (self.fake / "rc-sup-land").write_text("landing checkout has uncommitted changes\n")
        git(self.hub, "branch", "task/TASK-1"); (self.hub / "old.txt").write_text("x")
        lands = lambda: [l for l in self.argv() if l.startswith("sup land")]
        sw.step(P, None, tick=False); sw.step(P, None, tick=False); self.assertEqual(len(lands()), 1)
        (self.fake / "rc-sup-land").unlink(); git(self.hub, "add", "old.txt"); git(self.hub, "commit", "-q", "-m", "old files")
        self.assertIn("landed TASK-1", sw.step(P, None, tick=False)); self.assertEqual(len(lands()), 2)
        self.assertIsNone(sw.hub_dirty_warning(self.hub)); (self.hub / "new.txt").write_text("y")
        self.assertIn("1 uncommitted change(s)", sw.hub_dirty_warning(self.hub))  # what `init` and `watch start` print

    def test_stale_tips_are_repaired_before_the_starts_of_the_pass(self):
        st.write_pack(P, {"name": "pk", "tasks": ["TASK-1"], "parallel": True, "state": "running", "branches": {"sib": "feat/x"}})
        calls = []
        def repair(profile, name):
            calls.append(len(self.argv())); return [f"tip {name}/sib: feat/x was reset; landed tip is now its head abc"]
        old = self.sw.repair_tips; self.sw.repair_tips = repair; self.addCleanup(setattr, self.sw, "repair_tips", old)
        acts = sw.step(P, None, tick=False)
        self.assertEqual(acts[0], "tip pk/sib: feat/x was reset; landed tip is now its head abc"); self.assertEqual(calls, [0])  # before start-worker ran

    def test_landing_of_a_done_or_dead_final_worker_when_land_is_auto_and_land_manual_skips(self):
        self.row(state="done"); self.row(2, "TASK-2"); self.row(3, "TASK-3", restarts=2, alive=False)
        self.assertEqual(sw.step(P, None, tick=False), ["dead TASK-3", "landed TASK-1", "notified dead TASK-3"])  # died mid-task: no landing
        (self.hub / "docs/tasks_manager/_todos_archived").mkdir(parents=True)
        (self.hub / "docs/tasks_manager/_todos_archived/TASK-3-F_x.md").write_text("x")
        git(self.hub, "add", "-A"); git(self.hub, "commit", "-q", "-m", "archive")
        st.set_worker(P, sid(3), waiting_for="Q3")
        self.assertEqual(sw.step(P, None, tick=False), [])  # closed out, but it was waiting: still no landing
        self.assertFalse([l for l in self.argv() if l.startswith("sup land TASK-3")])
        st.set_worker(P, sid(3), waiting_for=None)
        self.assertEqual(sw.step(P, None, tick=False), ["landed TASK-3", "settled TASK-3"])  # the dead notice is closed too
        self.assertEqual(sw.step(P, None, tick=False), []); self.assertEqual(self.kinds().count("landed"), 2)
        self.row(4, "TASK-4", state="done"); st.set_config(P, land="manual")
        self.assertEqual(sw.step(P, None, tick=False), [])

    def test_a_blocked_stop_and_ticks_paused_reach_the_owner_without_a_tick(self):
        with st.locked(P):
            st.emit(P, "stopped", "TASK-1", sid(1), status="BLOCKED"); st.emit(P, "stopped", "TASK-2", sid(2), status="EMPTY")
        self.assertEqual(sw.step(P, None, tick=False), ["notified stopped BLOCKED TASK-1"])
        self.assertEqual(self.argv(), [f"notify {P}: stopped BLOCKED TASK-1"])
        self.assertEqual(sw.step(P, None, tick=False), [])

    def test_without_a_notify_command_a_notice_is_queued_and_never_logged_as_notified(self):
        os.environ.pop("AGENTS_NOTIFY_CMD")  # the hub has no agents.notifyCommand either
        with st.locked(P):
            st.emit(P, "stopped", "TASK-1", sid(1), status="BLOCKED")
        self.assertEqual(sw.step(P, None, tick=False), ["stopped BLOCKED TASK-1 (notify off)"])
        self.assertEqual(self.argv(), [])  # `at notify` is not run for nothing
        self.assertEqual([q["question"] for q in st.queue(P)], ["stopped BLOCKED TASK-1:"])
        import sup_digest
        self.assertIn("NOTIFY OFF: no notify command", sup_digest.digest(P, self.hub))
        git(self.hub, "config", "agents.notifyCommand", "true")  # the hub's own setting counts
        self.assertEqual(sw.notify_command(P), "true")

    def test_a_worker_past_its_token_budget_gets_one_park_note_and_the_owner_one_notice(self):
        os.environ["CLAUDE_CONFIG_DIR"] = str(self.fake / "cfg")
        self.row()
        proj = self.fake / "cfg" / "projects" / "".join(c if c.isascii() and c.isalnum() else "-" for c in str(self.fake / "wt"))
        proj.mkdir(parents=True)
        usage = {"input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 100}
        (proj / f"{sid(1)}.jsonl").write_text(json.dumps({"message": {"id": "m1", "model": "m", "usage": usage}}) + "\n")
        self.assertEqual(sw.step(P, None, tick=False), [])  # no budget set: the 5M default, far above
        st.set_config(P, token_budget_per_task=0)
        self.assertEqual(sw.step(P, None, tick=False), [])  # 0 turns the check off
        st.set_config(P, token_budget_per_task=1000)
        self.assertEqual(sw.step(P, None, tick=False), [])  # 510 ieq, under the budget
        usage["output_tokens"] = 300
        (proj / f"{sid(1)}.jsonl").write_text(json.dumps({"message": {"id": "m1", "model": "m", "usage": usage}}) + "\n")
        self.assertEqual(sw.step(P, None, tick=False), ["budget TASK-1 2k"])
        self.assertEqual(sw.step(P, None, tick=False), [])
        notes = st.inbox(P, "TASK-1")
        self.assertEqual(len(notes), 1); self.assertIn("Start no more review or fix rounds", notes[0]["text"])
        self.assertIn("Run: BLOCKED owner-only: token budget: 2k spent", notes[0]["text"])
        self.assertEqual([a for a in self.argv() if a.startswith("notify")],
                         [f"notify {P}: TASK-1 spent 2k tokens, past its budget; told to stop for you"])

    def test_the_token_budget_sums_every_session_of_the_task(self):
        os.environ["CLAUDE_CONFIG_DIR"] = str(self.fake / "cfg")
        proj = self.fake / "cfg" / "projects" / "".join(c if c.isascii() and c.isalnum() else "-" for c in str(self.fake / "wt"))
        proj.mkdir(parents=True)
        usage = {"input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 120}
        for n in (1, 2):  # each session alone (610 ieq) stays under 1000; together they pass it
            (proj / f"{sid(n)}.jsonl").write_text(json.dumps({"message": {"id": f"m{n}", "model": "m", "usage": usage}}) + "\n")
        st.set_config(P, token_budget_per_task=1000)
        with st.locked(P):
            st.emit(P, "started", "TASK-1", sid(1)); st.emit(P, "restarted", "TASK-1", sid(2), reason="handoff")
        self.row(2, "TASK-1")
        self.assertEqual(sw.step(P, None, tick=False), ["budget TASK-1 1k"])

    def usage(self, n, context):
        """Session n's main transcript where it is looked for first, its last usage entry holding `context` tokens."""
        os.environ["CLAUDE_CONFIG_DIR"] = str(self.fake / "cfg")
        proj = self.fake / "cfg" / "projects" / "".join(c if c.isascii() and c.isalnum() else "-" for c in str(self.fake / "wt"))
        proj.mkdir(parents=True, exist_ok=True)
        usage = {"input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": context - 10, "output_tokens": 1}
        (proj / f"{sid(n)}.jsonl").write_text(json.dumps({"message": {"id": f"m{context}", "model": "m", "usage": usage}}) + "\n")

    def test_a_worker_past_its_context_budget_gets_one_handoff_note_per_session(self):
        st.set_config(P, land="manual"); self.row(); self.usage(1, 149000)
        self.assertEqual(sw.step(P, None, tick=False), [])  # under the default budget of 150k
        self.usage(1, 160000)
        self.assertEqual(sw.step(P, None, tick=False), ["context TASK-1 160k"])
        self.assertEqual(sw.step(P, None, tick=False), [])
        notes = st.inbox(P, "TASK-1")
        self.assertEqual(len(notes), 1); self.assertIn("end your turn with the line `Run: HANDOFF`", notes[0]["text"])
        flag = st.profile_dir(P) / "notes" / "TASK-1"  # what hooks/sup-note.sh shows the busy worker
        self.assertEqual((flag.read_text().strip(), st.worker_for(P, session=sid(1))["context_note"]), (notes[0]["text"], "A1"))
        st.set_worker(P, sid(1), state="waiting", waiting_for="Q1")  # parked: the note is no answer and wakes nothing
        self.assertEqual(sw.step(P, None, tick=False), [])
        st.set_config(P, context_budget=0); self.row(2, "TASK-2"); self.usage(2, 900000)
        self.assertEqual(sw.step(P, None, tick=False), [])  # 0: off

    def test_a_handoff_stop_starts_a_fresh_session_of_the_task_that_resumes_from_state_md(self):
        st.set_config(P, land="manual"); self.pack("TASK-1")
        self.row(state="stopped", restarts=1)
        st.inbox_add(P, "TASK-1", "context budget: ..."); st.note_flag(P, "TASK-1", "context budget: ...")
        with st.locked(P):
            st.emit(P, "stopped", "TASK-1", sid(1), status="HANDOFF")
        self.assertEqual(sw.step(P, None, tick=False), ["restarted TASK-1 (handoff)"])
        new = st.worker_for(P, task="TASK-1")
        self.assertNotEqual(new["session"], sid(1)); self.assertEqual((new["state"], new.get("restarts", 0)), ("running", 0))
        self.assertIsNone(st.worker_for(P, session=sid(1)))
        self.assertEqual([(e["kind"], e.get("reason")) for e in st.events_since(P, 0)][1:],
                         [("started", None), ("restarted", "handoff")])
        self.assertEqual(st.events_since(P, 0)[-1]["session"], new["session"])
        calls = self.claude()
        self.assertIn(["stop", sid(1)[:8]], [c["argv"][:2] for c in calls])
        start = next(c for c in calls if c["argv"][0] == "--bg")
        self.assertEqual(start["cwd"], str(self.fake / "wt"))
        self.assertTrue(start["argv"][-1].endswith(self.sw.HANDOFF_TEXT))
        self.assertNotIn("--resume", [a for c in calls for a in c["argv"]])
        self.assertIn("Earlier context budget notes in your inbox are handled", self.sw.HANDOFF_TEXT)
        self.assertEqual((st.inbox(P, "TASK-1", unread_only=True), (st.profile_dir(P) / "notes" / "TASK-1").exists()), ([], False))
        self.assertEqual(sw.step(P, None, tick=False), [])  # handled once

    def test_a_handoff_event_with_another_session_id_finds_the_row_by_its_task_and_a_refused_start_is_retried(self):
        st.set_config(P, land="manual"); self.pack("TASK-1"); self.row(state="stopped")
        with st.locked(P):  # a bg-spare session: the hook's session id is not the row's
            st.emit(P, "stopped", "TASK-1", sid(9), status="HANDOFF")
        (self.fake / "rc-sup-start-worker").write_text("session cap 3 reached\n")
        self.assertEqual(sw.step(P, None, tick=False)[:1], ["start_refused TASK-1"])
        self.assertEqual(st.worker_for(P, task="TASK-1")["session"], sid(1))
        self.assertEqual(sw.step(P, None, tick=False), [])  # tried again, the same reason is not told twice
        self.assertEqual(len([a for a in self.argv() if a.startswith("sup start-worker TASK-1 --handoff")]), 2)
        (self.fake / "rc-sup-start-worker").unlink()
        self.assertIn("restarted TASK-1 (handoff)", sw.step(P, None, tick=False))
        self.assertNotEqual(st.worker_for(P, task="TASK-1")["session"], sid(1))
        self.assertIn(["stop", sid(1)[:8]], [c["argv"][:2] for c in self.claude()])

    def test_past_max_handoffs_the_stop_is_gave_up_for_the_owner_and_no_session_starts(self):
        st.set_config(P, land="manual", max_handoffs=1); self.pack("TASK-1")
        mem = sw._memory(P); mem["handoffs"] = {"TASK-1": 1}; sw._remember(P, mem)
        self.row(state="stopped")
        with st.locked(P):
            st.emit(P, "stopped", "TASK-1", sid(1), status="HANDOFF")
        self.assertEqual(sw.step(P, None, tick=False), ["handoff cap TASK-1", "notified stopped GAVE_UP TASK-1"])
        self.assertEqual([c for c in self.claude() if c["argv"][0] == "--bg"], [])
        self.assertEqual(st.worker_for(P, task="TASK-1")["session"], sid(1))
        self.assertEqual([(q["source"], q["task"]) for q in st.queue(P)], [("watcher", "TASK-1")])
        self.assertIn("context handoff cap of 1 reached", st.queue(P)[0]["question"])

    def test_a_running_worker_silent_since_an_old_non_blocking_ask_gives_the_owner_one_notice_and_is_not_woken(self):
        st.set_config(P, land="manual", stall_minutes=120); self.row(); self.row(2, "TASK-2"); self.row(3, "TASK-3"); self.row(4, "TASK-4")
        for n in (1, 2, 3):
            self.transcript(n, ago=31 * 60)
        self.transcript(4, ago=60)  # TASK-4 writes its transcript: busy in its own turn, not polling
        old = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(time.time() - 31 * 60))
        with st.locked(P):
            for task, n, blocking in (("TASK-1", 1, False), ("TASK-3", 3, True), ("TASK-2", 2, False), ("TASK-4", 4, False)):
                qid = st.queue_add(P, task, "which name?", blocking=blocking)
                st.emit(P, "ask", task, sid(n), q=qid, blocking=blocking)
            st.emit(P, "need", "TASK-2", sid(2), resource="db", minutes=5)  # TASK-2 did something since its ask
            rows = st.queue(P)
            for r in rows:
                r["ts"] = old
            st.write_json(st.profile_dir(P) / "queue.json", rows)
        self.assertEqual(sw.step(P, None, tick=False), ["ask busy TASK-1 Q1"])  # Q2 blocks: its worker waits on it openly
        self.assertEqual(sw.step(P, None, tick=False), [])
        q = st.queue(P)[-1]
        self.assertEqual((q["source"], q["blocking"], q["task"]), ("watcher", False, "TASK-1"))
        self.assertEqual([a for a in self.argv() if a.startswith("notify")], [f"notify {P}: {q['question']}"])
        self.assertEqual(([c for c in self.claude() if c["argv"][0] in ("stop", "--bg") or "--resume" in c["argv"]], self.state()),
                         ([], "running"))

    def test_the_owner_is_notified_once_an_hour_before_the_chat_token_expires_and_again_after_a_renewal(self):
        d = st.root() / "_tokens"; d.mkdir(mode=0o700, parents=True)
        def token(name, expires, profile=P):
            (d / name).write_text(json.dumps({"session_id": "s-" + name, "expires": expires, "profile": profile})); (d / name).chmod(0o600)
        token("a" * 32, time.time() + 7200); token("b" * 32, time.time() + 600, profile="other")
        self.assertEqual(sw.step(P, None, tick=False), [])  # two hours left; another profile's token is not ours
        token("a" * 32, time.time() + 1800)
        acts = sw.step(P, None, tick=False)
        self.assertEqual(len(acts), 1); self.assertRegex(acts[0], r"^chat s-aaaaaa token expires \d\d:\d\d$")
        self.assertEqual(sw.step(P, None, tick=False), [])
        token("a" * 32, time.time() + 1700)  # a renewal is a new expiry
        self.assertEqual(len(sw.step(P, None, tick=False)), 1)
        self.assertEqual(len([a for a in self.argv() if a.startswith(f"notify {P}: chat s-aaaaaa token expires")]), 2)

    def test_watch_json_is_saved_after_the_step_that_changed_it(self):
        self.pack("TASK-1"); (self.fake / "rc-sup-start-worker").write_text("no\n"); seen = []
        def spy(profile, mem, acts): seen.append(json.loads((st.profile_dir(profile) / "watch.json").read_text()))
        old = sw._landing; sw._landing = spy; self.addCleanup(setattr, sw, "_landing", old)
        sw.step(P, None, tick=False)
        self.assertIn("TASK-1", seen[0]["start_tried"])  # on disk before the landing step ran

    def test_tick_runs_on_events_not_on_an_empty_log_and_not_with_no_tick(self):
        self.assertEqual(sw.step(P, None), [])
        with st.locked(P): st.emit(P, "ask", "TASK-1", sid(1))
        self.assertEqual(sw.step(P, None, tick=False), []); self.assertEqual(self.argv(), [])
        self.assertEqual(sw.step(P, None), ["tick"]); self.assertEqual(self.argv(), [f"sup tick --profile {P}"])
        self.assertFalse((st.profile_dir(P) / "tick.pid").exists())

    def test_no_second_tick_while_one_runs(self):
        with st.locked(P): st.emit(P, "ask", "TASK-1", sid(1))
        (st.profile_dir(P) / "tick.pid").write_text(f"{os.getpid()}\n")
        self.assertEqual(sw.step(P, None), [])

    def test_three_failed_ticks_pause_until_an_owner_touch(self):
        with st.locked(P): st.emit(P, "ask", "TASK-1", sid(1))
        ticks = lambda: [l for l in self.argv() if l.startswith("sup tick")]
        (self.fake / "rc-sup-tick").write_text("boom\n")
        self.assertEqual(sw.step(P, None), ["tick_failed"]); self.assertEqual(sw.step(P, None), ["tick_failed"])
        self.assertEqual(sw.step(P, None), ["tick_failed", "ticks_paused"])
        self.assertEqual(sw.step(P, None), ["notified ticks_paused"]); self.assertEqual(sw.step(P, None), [])
        self.assertEqual(self.kinds().count("ticks_paused"), 1); self.assertEqual(len(ticks()), 3)
        st.touch(P, "answered Q1")
        self.assertEqual(sw.step(P, None), ["tick_failed"]); self.assertEqual(len(ticks()), 4)

    def test_a_good_tick_resets_the_failure_count(self):
        with st.locked(P): st.emit(P, "ask", "TASK-1", sid(1))
        rc = self.fake / "rc-sup-tick"; rc.write_text("boom\n")
        sw.step(P, None); sw.step(P, None); rc.unlink()
        self.assertEqual(sw.step(P, None), ["tick"]); rc.write_text("boom\n")
        self.assertEqual(sw.step(P, None), ["tick_failed"]); self.assertEqual(sw.step(P, None), ["tick_failed"])

    def test_a_tick_past_the_timeout_is_killed_and_fails(self):
        with st.locked(P): st.emit(P, "ask", "TASK-1", sid(1))
        (self.fake / "sleep-sup-tick").write_text("30"); sw.TICK_TIMEOUT = 0.5
        t0 = time.time(); self.assertEqual(sw.step(P, None), ["tick_failed"]); self.assertLess(time.time() - t0, 10)


class Process(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        t = Path(self.tmp.name)
        self.old = dict(os.environ); self.addCleanup(lambda: (os.environ.clear(), os.environ.update(self.old)))
        os.environ.update(AGENTS_SUP_DIR=str(t / "sup"), AGENTS_LEASE_DIR=str(t / "leases"), AGENTS_NOTIFY_CMD="true")
        for k in ("CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID", "AGENTS_SUP_CHAT_TOKEN"):
            os.environ.pop(k, None)
        self.addCleanup(lambda: sw.cmd_stop(self.args()))

    def args(self):
        return argparse.Namespace(profile=P, interval=1.0, no_tick=True)

    def test_start_refuses_a_second_watcher_and_stop_ends_it_cleanly(self):
        self.assertEqual(sw.cmd_status(self.args()), 3)
        os.environ.pop("AGENTS_NOTIFY_CMD")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(sw.cmd_start(self.args()), 3)  # owner notices would go nowhere
        self.assertIn("no notify command", err.getvalue()); self.assertFalse(sw.running_pid(P))
        os.environ["AGENTS_NOTIFY_CMD"] = "true"
        self.assertEqual(sw.cmd_start(self.args()), 0)
        pid = sw.running_pid(P); self.assertTrue(pid)
        self.assertEqual((st.profile_dir(P) / "watch.pid").read_text().split(), [str(pid), str(lease.start_time(pid))])
        self.assertEqual(sw.cmd_status(self.args()), 0); self.assertEqual(sw.cmd_start(self.args()), 3)
        time.sleep(1.5)
        self.assertEqual(sw.cmd_stop(self.args()), 0)
        self.assertFalse((st.profile_dir(P) / "watch.pid").exists()); self.assertEqual(sw.cmd_status(self.args()), 3)
        log = (st.profile_dir(P) / "watch.log").read_text()
        self.assertIn("watcher started", log); self.assertIn("watcher stopped", log); self.assertNotIn("Traceback", log)

    def test_a_failing_pass_is_logged_and_the_loop_goes_on(self):
        # fail in the lease step: the lease directory is below a plain file
        blocker = Path(self.tmp.name) / "blocker"; blocker.write_text("x")
        os.environ["AGENTS_LEASE_DIR"] = str(blocker / "leases")
        self.assertEqual(sw.cmd_start(self.args()), 0)
        log, end = st.profile_dir(P) / "watch.log", time.time() + 30  # a loaded host needs more than the 2.5 s two passes take
        while time.time() < end and not (log.is_file() and log.read_text().count("pass failed") >= 2):
            time.sleep(0.25)
        self.assertTrue(sw.running_pid(P))
        self.assertGreaterEqual(log.read_text().count("pass failed"), 2)


if __name__ == "__main__":
    unittest.main()
