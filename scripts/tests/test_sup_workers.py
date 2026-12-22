#!/usr/bin/env python3
"""Tests for plugins/agents-core/lib/sup_workers.py with a fake `claude` and a fake `at`."""
import argparse, io, json, os, shutil, subprocess, sys, tempfile, time, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "plugins/agents-core/lib"))
import sup_state as st
import sup_workers as sw

FAKE_CLAUDE = """#!/usr/bin/env python3
import json, os, sys
d = os.environ["FAKE_DIR"]
def env_of(a):  # like claude 2.1.33x: a bg session never sees the launching env, only --settings env
    if "--bg" not in a: return dict(os.environ)
    return json.loads(a[a.index("--settings") + 1]).get("env", {}) if "--settings" in a else {}
a = sys.argv[1:]
with open(d + "/claude.log", "a") as f:
    e = env_of(a)
    f.write(json.dumps({"argv": a, "cwd": os.getcwd(), "sup": e.get("AGENTS_SUPERVISOR"), "task": e.get("AGENTS_SUP_TASK"),
                        "path": e.get("PATH"), "gitcfg": sorted(k for k in os.environ if k.startswith("GIT_CONFIG"))}) + "\\n")
def has(n): return os.path.exists(d + "/" + n)
def lines(n): return open(d + "/" + n).read().split() if has(n) else []
if has("hold") and a[0] == "-p":
    import time; time.sleep(float(open(d + "/hold").read()))
if "--resume" in a:
    sid = a[a.index("--resume") + 1]
    if has("resume.copy"): print("started a copy as e8ad3784")
    else:
        print("woke session " + sid[:8] + " with its saved options")
        open(d + "/stopped", "w").write(" ".join(x for x in lines("stopped") if x != sid[:8]))
    sys.exit(int(os.environ.get("FAKE_RESUME_RC", "0")))
if a[0] == "--bg":
    if has("bg.fail"):
        sys.stderr.write((open(d + "/bg.fail").read().strip() or "Workspace not trusted") + "\\n"); sys.exit(1)
    import uuid; sid = str(uuid.uuid4())  # like the real CLI: --bg picks the id and ignores --session-id
    open(d + "/sessions", "a").write(sid + "\\n")
    print("backgrounded \\u00b7 " + sid[:8] + " \\u00b7 " + a[a.index("--name") + 1])
elif a[0] == "agents":
    if has("agents.fail"): sys.exit(1)
    left = int(open(d + "/agents.skip").read()) if has("agents.skip") else 0
    if left > 0:
        open(d + "/agents.skip", "w").write(str(left - 1)); print("[]"); sys.exit(0)
    import time; held = has("gone_at") and time.time() < float(open(d + "/gone_at").read())  # a stopped session still exiting
    print(json.dumps([{"sessionId": s, "name": "x", "pid": None if (s[:8] in lines("stopped") and not held) or s in lines("dead") else 77} for s in lines("sessions")]))
elif a[0] == "stop":
    if has("stop.fail"): sys.exit(1)
    open(d + "/stopped", "a").write(a[1] + " ")
    if has("linger"):
        import time; open(d + "/gone_at", "w").write(str(time.time() + float(open(d + "/linger").read())))
elif a[0] == "-p":
    print("{}")
"""
FAKE_AT = """#!/usr/bin/env python3
import os, sys
a = sys.argv[1:]
open(os.environ["FAKE_DIR"] + "/at.log", "a").write(" ".join(a) + "\\n")
if a[:2] == ["sup", "ready"]:
    if os.environ.get("FAKE_READY_RC", "0") != "0":
        print("phase 1 has no Files: fence"); sys.exit(1)
elif a[:2] == ["sup", "worktree"]:
    print("created worktree"); print(os.environ["FAKE_DIR"] + "/wt")
"""
TASK = """| Field | Value |
|---|---|
| Task ID | TASK-0 |
{rows}
## Ready task

Resources: none

### Phases

#### Phase 1: Build

Files: `src/TASK-0.py`
- Checks: `true`
- [ ] do it

### Acceptance criteria

- [ ] works

### Unattended run

Authorised: x
Owner only: y
Defaults: z
"""
SID = "abcd1234-0000-4000-8000-00000000000%d"


def git(path, *a):
    return subprocess.run(["git", "-C", str(path), *a], capture_output=True, text=True, check=True).stdout.strip()


class Workers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.addCleanup(self.tmp.cleanup)  # a fake session may still be writing
        self.old = dict(os.environ); self.addCleanup(lambda: (os.environ.clear(), os.environ.update(self.old)))
        t = Path(self.tmp.name).resolve(); (t / "wt").mkdir()
        for name, body in (("claude", FAKE_CLAUDE), ("at", FAKE_AT)):
            (t / name).write_text(body); (t / name).chmod(0o755)
        os.environ.update(AGENTS_SUP_DIR=str(t / "sup"), AGENTS_CLAUDE_BIN=str(t / "claude"), AGENTS_AT_BIN=str(t / "at"),
                          FAKE_DIR=str(t))
        for k in ("FAKE_READY_RC", "FAKE_RESUME_RC", "CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID", "AGENTS_SUP_CHAT_TOKEN", "AGENTS_SUP_TASK",
                  "AGENTS_SUP_ORIG_PATH"):
            os.environ.pop(k, None)
        self.t, self.fill = t, True
        self.hub = t / "hub"; self.hub.mkdir()
        git(self.hub, "init", "-q", "-b", "main"); git(self.hub, "config", "user.name", "T"); git(self.hub, "config", "user.email", "t@x.invalid")
        git(self.hub, "commit", "-q", "--allow-empty", "-m", "base")
        git(self.hub, "worktree", "add", "-q", "--detach", str(t / "wt"))
        st.set_config("p", hub=str(self.hub))
        sw.POLL_DELAY = 0
        self.addCleanup(lambda: setattr(sw, "POLL_DELAY", 0.5))
        top = argparse.ArgumentParser(); sub = top.add_subparsers(); sw.register(sub); self.top = top

    def write_task(self, task, root=None, **rows):
        """A task file that passes `at sup ready`, with the meta rows given (`Repos`, `Blocked by`)."""
        d = (root or self.hub) / "docs/tasks_manager/_todos"; d.mkdir(parents=True, exist_ok=True)
        (d / f"{task}-x.md").write_text(TASK.replace("TASK-0", task).format(rows="".join(f"| {k.replace('_', ' ')} | {v} |\n" for k, v in rows.items())))

    def cli(self, *argv, profile=True):
        if argv[:1] == ("start-pack",) and self.fill and (pack := st.read_pack("p", argv[1])):  # start-pack reads every task file: write the ones a test did not
            for t in pack["tasks"]:
                if not list((self.hub / "docs/tasks_manager").glob(f"*/{t}-*.md")):
                    self.write_task(t)
        args = self.top.parse_args(list(argv) + (["--profile", "p"] if profile else []))
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = args.func(args)
        return rc, out.getvalue(), err.getvalue()

    def log(self):
        p = self.t / "claude.log"
        return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []

    def at_log(self):
        p = self.t / "at.log"
        return p.read_text().splitlines() if p.exists() else []

    def running_pack(self, tasks=("TASK-1", "TASK-2", "TASK-3"), parallel=False, name="a"):
        self.assertEqual(self.cli("pack", name, *tasks, *(["--parallel"] if parallel else ["--serial"]))[0], 0)
        rc, _, err = self.cli("start-pack", name); self.assertEqual(rc, 0, err)

    def add_session(self, sid):
        with open(self.t / "sessions", "a") as f:
            f.write(sid + "\n")

    def live_row(self, n=1, task="TASK-1", **kw):
        st.set_worker("p", SID % n, **{"task": task, "mode": "bg", "cwd": str(self.t / "wt"), "state": "running", **kw})
        self.add_session(SID % n)

    def test_start_worker_refusals_each_give_exit_3_and_one_reason(self):
        rc, _, err = self.cli("start-worker", "TASK-1")
        self.assertEqual((rc, err.count("\n")), (3, 1)); self.assertIn("no pack", err)
        self.cli("pack", "a", "TASK-1", "TASK-2")
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn("new, not running", err)
        self.cli("start-pack", "a")
        os.environ["FAKE_READY_RC"] = "1"
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn("Files: fence", err)
        self.assertEqual(st.workers("p"), [])  # a refused start leaves no row
        os.environ.pop("FAKE_READY_RC")
        st.set_worker("p", SID % 9, task="TASK-1", state="running")
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn("live worker", err)
        self.cli("cap", "1")
        rc, _, err = self.cli("start-worker", "TASK-2"); self.assertEqual(rc, 3); self.assertIn("cap 1", err)
        self.assertEqual(self.log(), [])

    def test_pinned_check_runs_in_sibling_before_dispatch_and_before_lease(self):
        import checkout_readiness
        self.repos()
        self.task_file("TASK-1", "sib")
        (self.sib / "ready.sh").write_text('test -f dependency || { echo "install dependency" >&2; exit 1; }\n')
        git(self.sib, "add", "ready.sh"); git(self.sib, "commit", "-qm", "add trusted prerequisite")
        git(self.sib, "config", "--local", "agents.readinessCheck", "ready.sh")
        self.cli("pack", "a", "TASK-1", "--branch", "sib=feat/work")
        self.assertEqual(self.cli("start-pack", "a")[0], 0)
        pack_wt = self.t / "sib-a"
        (self.sib / "dependency").touch()
        (pack_wt / "ready.sh").write_text("exit 0\n")
        code, _, err = self.cli("start-worker", "TASK-1")
        self.assertEqual(code, 3); self.assertIn(str(pack_wt), err); self.assertIn("install dependency", err)
        self.assertEqual(self.log(), [])
        (pack_wt / "dependency").touch()
        self.assertEqual(self.cli("start-worker", "TASK-1")[0], 0)
        row = st.worker_for("p", task="TASK-1")
        (pack_wt / "dependency").unlink()
        with self.assertRaisesRegex(checkout_readiness.NotReady, "install dependency"):
            sw.recheck("p", row, "full-suite")

    def test_required_peer_refuses_before_launch_using_sibling_consent(self):
        self.repos()
        self.task_file("TASK-1", "sib")
        d = self.hub / ".agents"; d.mkdir()
        (d / "review-policy.json").write_text(json.dumps({"version": 1, "gates": {"final": {"providers": ["codex"]}}}))
        git(self.hub, "add", ".agents"); git(self.hub, "commit", "-qm", "owner policy")
        git(self.t / "wt", "checkout", "--detach", "main")
        self.cli("pack", "a", "TASK-1", "--branch", "sib=feat/work"); self.cli("start-pack", "a")
        code, _, err = self.cli("start-worker", "TASK-1")
        self.assertEqual(code, 3); self.assertIn(str(self.t / "sib-a"), err); self.assertIn("requires codex", err)
        self.assertEqual(self.log(), [])

    def test_start_worker_registers_the_row_sets_the_environment_and_emits_started(self):
        self.running_pack()
        os.environ.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.hooksPath", GIT_CONFIG_VALUE_0="/dev/null",
                          AGENTS_SUP_ORIG_PATH="/usr/bin:/bin", PATH="/restricted:" + os.path.dirname(shutil.which("git")))  # git stays reachable for the landed check
        rc, out, _ = self.cli("start-worker", "TASK-1")
        row = st.worker_for("p", task="TASK-1")
        self.assertEqual((rc, out), (0, f"started TASK-1 {row['session']}\n"))
        self.assertRegex(row["session"], r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[0-9a-f]{4}-[0-9a-f]{12}$")
        bg = self.log()[0]
        self.assertEqual(bg["argv"][:5], ["--bg", "--name", "p-TASK-1", "--permission-mode", "auto"])
        self.assertEqual(open(self.t / "sessions").read().split(), [row["session"]])
        self.assertEqual((bg["sup"], bg["task"], bg["cwd"]), ("p", "TASK-1", os.path.realpath(self.t / "wt")))
        self.assertEqual((bg["gitcfg"], bg["path"]), ([], "/usr/bin:/bin"))  # finding security-10
        for text in ("WAITING supervisor", "profile p", "at sup inbox --ack", "at sup release", "--minutes", "run the resource's script yourself",
                     "You are on task/TASK-1 in a task worktree on purpose"):
            self.assertIn(text, bg["argv"][-1])
        self.assertEqual((row["mode"], row["state"], row["pack"]), ("bg", "running", "a"))
        ev = st.events_since("p", 0)
        self.assertEqual([(e["kind"], e["session"]) for e in ev], [("started", row["session"])])

    def test_worker_model_is_fixed_at_launch_and_reviewer_model_reaches_the_prompt(self):
        self.running_pack()
        st.set_config("p", worker_model="claude-opus-4-1", reviewer_model="claude-sonnet-4-5")
        self.assertEqual(self.cli("start-worker", "TASK-1")[0], 0)
        row = st.worker_for("p", task="TASK-1")
        bg = self.log()[0]["argv"]
        self.assertEqual(bg[bg.index("--model") + 1], "claude-opus-4-1")
        self.assertIn("Dispatch every reviewer subagent with model claude-sonnet-4-5.", bg[-1])
        st.set_worker("p", row["session"], state="waiting", waiting_for="lab")
        self.assertTrue(sw.wake("p", row["session"], "go"))
        self.assertEqual(self.log()[-1]["argv"], ["--bg", "--resume", row["session"], "go"])  # a bg resume keeps the launch model
        st.set_config("p", worker_model=None, reviewer_model="bad model; x")
        self.assertEqual((sw.model_flags("p"), sw.worker_prompt("p", "TASK-2")),  # unset: opus, never the owner's default
                         (["--model", "opus"], sw.WORKER_PROMPT.format(task="TASK-2", profile="p")))
        st.set_config("p", worker_model="inherit")
        self.assertEqual(sw.model_flags("p"), [])

    def test_a_failed_start_leaves_no_row_and_the_retry_reuses_the_worktree(self):
        self.running_pack()
        git(self.hub, "worktree", "add", "-q", "-b", "task/TASK-1", str(self.t / "hub-rm-1"))
        (self.t / "bg.fail").write_text("")
        rc, _, err = self.cli("start-worker", "TASK-1")
        self.assertEqual(rc, 3); self.assertIn("Workspace not trusted", err)
        self.assertEqual((st.workers("p"), st.events_since("p", 0)), ([], []))
        (self.t / "bg.fail").unlink()
        self.assertEqual(self.cli("start-worker", "TASK-1")[0], 0)
        self.assertEqual(st.worker_for("p", task="TASK-1")["cwd"], str(self.t / "hub-rm-1"))
        self.assertFalse([l for l in self.at_log() if l.startswith("sup worktree")])

    def test_a_session_not_yet_in_agents_is_waited_for_and_one_that_never_shows_is_stopped(self):
        self.running_pack()
        (self.t / "agents.skip").write_text("2")
        self.assertEqual(self.cli("start-worker", "TASK-1")[0], 0)  # two empty answers, then the session shows
        self.assertEqual(st.worker_for("p", task="TASK-1")["state"], "running")
        st.drop_worker("p", st.worker_for("p", task="TASK-1")["session"])
        (self.t / "agents.fail").write_text("")
        rc, _, err = self.cli("start-worker", "TASK-1")
        self.assertEqual(rc, 3); self.assertIn("not in `claude agents`", err)
        self.assertEqual(st.workers("p"), [])
        self.assertEqual(self.log()[-1]["argv"][0], "stop")  # the orphan is stopped, not left running

    def test_a_starting_row_counts_against_the_cap_so_two_starts_cannot_both_pass(self):
        self.running_pack(("TASK-1", "TASK-2"), parallel=True); self.cli("cap", "1")
        st.set_worker("p", SID % 1, task="TASK-1", state="starting")
        rc, _, err = self.cli("start-worker", "TASK-2"); self.assertEqual(rc, 3); self.assertIn("cap 1", err)

    def test_headless_start_uses_claude_p_with_a_session_id_and_records_the_pid(self):
        self.running_pack()
        rc, out, _ = self.cli("start-worker", "TASK-1", "--headless"); self.assertEqual(rc, 0)
        row = st.worker_for("p", task="TASK-1")
        self.assertEqual(row["mode"], "headless"); self.assertRegex(row["session"], r"^[0-9a-f-]{36}$"); self.assertGreater(row["pid"], 0)
        self.assertTrue((st.profile_dir("p") / "logs").is_dir())
        for _ in range(100):
            if self.log(): break
            time.sleep(0.05)
        self.assertEqual(self.log()[0]["argv"][:6], ["-p", "--session-id", row["session"], "--permission-mode", "auto", "--model"])
        self.assertEqual(self.cli("stop-worker", "TASK-1")[0], 0)
        st.set_config("p", worker_model="claude-opus-4-1")
        self.assertEqual(self.cli("start-worker", "TASK-2", "--headless")[0], 0)
        for _ in range(100):
            if len(self.log()) > 1 and self.log()[-1]["argv"][0] == "-p": break
            time.sleep(0.05)
        self.assertEqual(self.log()[-1]["argv"][3:7], ["--permission-mode", "auto", "--model", "claude-opus-4-1"])

    def test_stop_worker_marks_the_row_first_then_stops_the_short_id(self):
        self.running_pack(); self.cli("start-worker", "TASK-1"); sid = st.worker_for("p", task="TASK-1")["session"]
        rc, _, _ = self.cli("stop-worker", "TASK-1"); self.assertEqual(rc, 0)
        self.assertEqual(self.log()[-1]["argv"], ["stop", sid[:8]])
        row = st.worker_for("p", task="TASK-1"); self.assertEqual((row["state"], row["stopped_by"]), ("stopped", "owner"))
        self.assertEqual(self.cli("stop-worker", "TASK-1")[0], 3)
        self.assertNotIn("sup:", (st.profile_dir("p") / "touch.log").read_text())

    def test_stop_worker_from_a_supervisor_session_is_not_the_owner_and_a_failed_stop_restores_the_row(self):
        self.live_row(1, state="waiting", waiting_for="lab")
        os.environ["CLAUDE_CODE_SESSION_ID"] = "some-supervisor-session"
        self.assertEqual(self.cli("stop-worker", "TASK-1")[0], 0)
        row = st.worker_for("p", task="TASK-1"); self.assertEqual((row["state"], row["stopped_by"]), ("stopped", "sup"))
        self.assertIn("\tsup: stop-worker TASK-1", (st.profile_dir("p") / "touch.log").read_text())
        st.set_worker("p", SID % 1, state="waiting", waiting_for="lab", stopped_by=None)
        (self.t / "stop.fail").write_text("")
        self.assertEqual(self.cli("stop-worker", "TASK-1")[0], 3)
        row = st.worker_for("p", task="TASK-1"); self.assertEqual((row["state"], row["waiting_for"]), ("waiting", "lab"))

    def test_a_bg_start_carries_the_identity_in_settings_and_blanks_stale_values(self):
        os.environ["AGENTS_SUP_CHAT_TOKEN"] = "x" * 32; os.environ["AGENTS_SUP_ORIG_PATH"] = "/usr/bin:/bin"
        flags = sw.bg_env_flags(sw.clean_env(AGENTS_SUPERVISOR="p", AGENTS_SUP_TASK="TASK-1"))
        self.assertEqual(flags[0], "--settings")
        self.assertEqual(json.loads(flags[1])["env"], {"AGENTS_SUPERVISOR": "p", "AGENTS_SUP_TASK": "TASK-1", "AGENTS_SUP_TOPIC": "",
                                                       "AGENTS_SUP_CHAT_TOKEN": "", "AGENTS_SUP_ORIG_PATH": "", "PATH": "/usr/bin:/bin"})

    def test_wake_stops_then_resumes_in_the_row_cwd_with_the_task_environment(self):
        self.live_row(1, state="waiting", waiting_for="lab", cwd=str(self.t / "wt"))
        os.environ["AGENTS_SUP_ORIG_PATH"] = "/usr/bin:/bin"; os.environ["AGENTS_SUP_CHAT_TOKEN"] = "x" * 32
        os.chdir("/")
        self.assertTrue(sw.wake("p", SID % 1, "go"))
        calls = self.log()
        self.assertEqual([c["argv"] for c in calls], [["stop", (SID % 1)[:8]], ["agents", "--json", "--all"],  # waits until it exited
                                                      ["--bg", "--resume", SID % 1, "go"]])
        for c in calls:
            if c["argv"][0] == "stop":  # the global listing needs no task environment
                self.assertEqual((c["cwd"], c["sup"], c["task"], c["path"]), (str(self.t / "wt"), "p", "TASK-1", "/usr/bin:/bin"))
        self.assertEqual(calls[-1]["cwd"], str(self.t / "wt"))  # the resume: its env is the one saved at launch (--settings)
        self.assertEqual(st.worker_for("p", task="TASK-1")["state"], "waiting")  # the caller (the watcher) sets `running`
        os.environ["FAKE_RESUME_RC"] = "1"
        self.assertFalse(sw.wake("p", SID % 1, "go"))

    def test_wake_is_false_when_the_resume_started_a_copy_or_the_stop_failed_on_a_live_session(self):
        self.live_row(1, state="stopped")
        (self.t / "resume.copy").write_text("")
        self.assertFalse(sw.wake("p", SID % 1, "go"))
        (self.t / "resume.copy").unlink(); (self.t / "stop.fail").write_text(""); (self.t / "stopped").write_text("")
        self.assertFalse(sw.wake("p", SID % 1, "go"))  # stop failed and `agents` shows it running
        (self.t / "dead").write_text(SID % 1 + "\n")
        self.assertTrue(sw.wake("p", SID % 1, "go"))  # stop failed but the session is already stopped

    def test_wake_never_puts_a_bad_session_into_argv(self):
        st.set_worker("p", "--dangerously-skip-permissions", task="TASK-3", mode="bg", state="stopped", cwd=str(self.t / "wt"))
        self.assertFalse(sw.wake("p", "--dangerously-skip-permissions", "go")); self.assertEqual(self.log(), [])
        self.live_row(1)
        self.assertEqual(self.cli("stop-worker", "TASK-1")[0], 0)
        st.set_worker("p", "-bad", task="TASK-2", state="running", mode="bg")
        before = len(self.log()); self.assertEqual(self.cli("stop-worker", "TASK-2")[0], 3); self.assertEqual(len(self.log()), before)
        self.assertEqual(st.worker_for("p", task="TASK-2")["state"], "running")

    def test_headless_wake_resumes_with_claude_p(self):
        st.set_worker("p", SID % 1, task="TASK-1", mode="headless", state="waiting", cwd=str(self.t / "wt"), pid=999999999)
        pid = sw.wake("p", SID % 1, "go")
        self.assertGreater(pid, 1)  # the Popen pid, for the row
        for _ in range(100):
            if self.log(): break
            time.sleep(0.05)
        self.assertEqual(self.log()[0]["argv"], ["-p", "--resume", SID % 1, "--permission-mode", "auto", "--model", "opus", "--output-format", "json", "go"])
        st.set_config("p", worker_model="claude-opus-4-1")  # a headless wake keeps the configured model
        self.assertEqual(sw.wake("p", SID % 1, "go2") > 1, True)
        deadline = time.monotonic() + 5
        while len(self.log()) < 2 and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.log()), 2, "second headless wake did not record its invocation")
        logs = sorted(p.name for p in (st.profile_dir("p") / "logs").iterdir())
        self.assertEqual(logs, ["TASK-1.wake-1.json", "TASK-1.wake-2.json"])
        self.assertEqual(self.log()[-1]["argv"][3:7], ["--permission-mode", "auto", "--model", "claude-opus-4-1"])

    def test_a_headless_start_follows_worker_mode_and_the_prompt_says_arm_and_never_disarm(self):
        self.running_pack(); st.set_config("p", worker_mode="headless")
        self.assertEqual(self.cli("start-worker", "TASK-1")[0], 0)
        self.assertEqual(st.worker_for("p", task="TASK-1")["mode"], "headless")
        for _ in range(100):
            if self.log(): break
            time.sleep(0.05)
        self.assertIn("Arm the run guard first", self.log()[0]["argv"][-1]); self.assertIn("never disarm", self.log()[0]["argv"][-1])

    def test_the_prompt_bounds_needs_keeps_required_checks_and_never_polls_the_inbox(self):
        p = sw.WORKER_PROMPT.format(task="TASK-1", profile="p")
        for rule in ("`Resources:` line and ask within it", "say in --reason", "never dropped because its lease is busy",
                     "`Authorised:` line may waive it", "`ask --no-block` never ends your turn", "Never wait in a shell loop"):
            self.assertIn(rule, p)

    def test_wake_due_wakes_once_per_inbox_id_and_never_on_a_final_dead_or_a_fresh_claim(self):
        row = lambda **kw: {"session": SID % 1, "task": "TASK-1", "state": "stopped", **kw}
        st.inbox_add("p", "TASK-1", "go")
        self.assertIsNotNone(sw.wake_due("p", row()))
        self.assertIsNone(sw.wake_due("p", row(woken="A1")))  # already woken for A1
        self.assertIsNone(sw.wake_due("p", row(dead_key="A1")))
        self.assertIsNone(sw.wake_due("p", row(waking=st.now())))
        self.assertIsNotNone(sw.wake_due("p", row(waking="2020-01-01T00:00:00+0000")))  # an old claim expires
        self.assertIsNotNone(sw.wake_due("p", row(woken="A1", restart_pending=True, restarts=1)))
        st.inbox_add("p", "TASK-1", "more")
        self.assertIsNotNone(sw.wake_due("p", row(woken="A1", dead_key="A1")))  # a new entry
        st.set_worker("p", SID % 2, task="TASK-2", state="stopped", waking=st.now())
        self.assertEqual(sw.slots_used("p"), 1)  # a claim counts against the cap

    def test_is_alive_checks_the_agents_pid_and_a_failing_call_is_unknown(self):
        self.live_row(1); (self.t / "dead").write_text(SID % 2 + "\n"); self.add_session(SID % 2)
        self.assertTrue(sw.is_alive({"session": SID % 1, "mode": "bg"}))
        self.assertFalse(sw.is_alive({"session": SID % 2, "mode": "bg"}))
        self.assertFalse(sw.is_alive({"session": "nope", "mode": "bg"}))
        (self.t / "agents.fail").write_text("")
        self.assertIsNone(sw.agents()); self.assertIsNone(sw.is_alive({"session": SID % 1, "mode": "bg"}))
        self.assertTrue(sw.is_alive({"session": SID % 1, "mode": "headless", "pid": os.getpid()}))
        self.assertFalse(sw.is_alive({"session": SID % 1, "mode": "headless", "pid": 999999999}))
        self.assertFalse(sw.is_alive({"session": SID % 1, "mode": "headless", "pid": 12345678901234567890}))  # no OverflowError
        self.assertTrue(sw.is_alive({"session": SID % 1, "mode": "headless", "pid": 999999999, "state": "waiting"}))

    def test_next_tasks_serial_moves_on_only_when_the_previous_task_is_landed(self):
        self.running_pack(("TASK-1", "TASK-2", "TASK-3"), name="s")
        self.assertEqual(sw.next_tasks("p"), ["TASK-1"])
        st.set_worker("p", SID % 1, task="TASK-1", state="running")
        self.assertEqual(sw.next_tasks("p"), [])
        st.set_worker("p", SID % 1, state="done")
        self.assertEqual(sw.next_tasks("p"), [])  # done is not landed (finding 10)
        st.emit("p", "landed", task="TASK-1")
        self.assertEqual(sw.next_tasks("p"), ["TASK-2"])
        st.set_worker("p", SID % 2, task="TASK-2", state="stopped")
        self.assertEqual(sw.next_tasks("p"), [])
        self.cli("pause-pack", "s")
        self.assertEqual(sw.next_tasks("p"), [])

    def test_next_tasks_parallel_gives_all_under_the_cap_and_a_row_due_for_a_wake_holds_a_slot(self):
        self.running_pack(("TASK-7", "TASK-8", "TASK-9", "TASK-10"), parallel=True, name="q")
        self.assertEqual(sw.next_tasks("p"), ["TASK-7", "TASK-8", "TASK-9"])
        st.set_worker("p", SID % 1, task="TASK-7", state="running")
        self.assertEqual(sw.next_tasks("p"), ["TASK-8", "TASK-9"])
        self.cli("cap", "2")
        self.assertEqual(sw.next_tasks("p"), ["TASK-8"])
        st.set_worker("p", SID % 1, state="stopped"); st.set_worker("p", SID % 2, task="TASK-8", state="running")
        st.inbox_add("p", "TASK-7", "go")
        self.assertEqual(sw.next_tasks("p"), [])  # TASK-7 is stopped with an answer: its slot is kept for the wake
        st.inbox_ack("p", "TASK-7", "A1")
        self.assertEqual(sw.next_tasks("p"), ["TASK-9"])

    def test_wake_due_skips_owner_stops_paused_packs_acked_entries_and_exhausted_causes(self):
        self.running_pack(("TASK-1",), name="q")
        row = lambda **kw: {"session": SID % 1, "task": "TASK-1", "state": "stopped", **kw}
        self.assertIsNone(sw.wake_due("p", row()))
        st.inbox_add("p", "TASK-1", "go")
        self.assertEqual(sw.wake_due("p", row())[0], "Read your answers with: at sup inbox --task TASK-1")
        self.assertIsNone(sw.wake_due("p", row(stopped_by="owner")))
        self.assertIsNone(sw.wake_due("p", row(wake_fail=3, wake_key="A1")))
        self.assertIsNotNone(sw.wake_due("p", row(wake_fail=3, wake_key="A0")))  # a new inbox entry is a new cause
        self.assertEqual(sw.wake_due("p", row(state="running")), None)
        self.cli("pause-pack", "q"); self.assertIsNone(sw.wake_due("p", row()))
        self.cli("start-pack", "q"); st.inbox_ack("p", "TASK-1", "A1"); self.assertIsNone(sw.wake_due("p", row()))
        self.assertTrue(sw.wake_due("p", row(restart_pending=True))[0].startswith("Continue the task."))

    def test_every_command_but_packs_refuses_in_a_worker_session(self):
        os.environ["AGENTS_SUP_TASK"] = "TASK-1"
        for argv in (("pack", "a", "TASK-1"), ("cap", "2"), ("start-worker", "TASK-1"), ("stop-worker", "TASK-1")):
            rc, _, err = self.cli(*argv); self.assertEqual(rc, 3, argv); self.assertIn("not for a worker", err)
        self.assertEqual(self.cli("packs")[0], 0)

    def test_an_agent_session_without_a_chat_token_may_write_a_new_pack_but_not_start_or_replace_a_started_one(self):
        os.environ["CLAUDE_CODE_SESSION_ID"] = "agent-session"
        rc, _, err = self.cli("pack", "a", "TASK-1", "TASK-2"); self.assertEqual(rc, 0, err)
        rc, _, err = self.cli("start-pack", "a"); self.assertEqual(rc, 3); self.assertIn("only the owner's chat", err)
        os.environ.pop("CLAUDE_CODE_SESSION_ID"); self.running_pack(("TASK-1", "TASK-2"))
        os.environ["CLAUDE_CODE_SESSION_ID"] = "agent-session"
        for state in ("running", "paused"):
            st.write_pack("p", {**st.read_pack("p", "a"), "state": state})
            rc, _, err = self.cli("pack", "a", "TASK-1"); self.assertEqual(rc, 3, state); self.assertIn(f"is {state}", err)
        st.set_worker("p", "agent-session", task="TASK-1", state="running", mode="bg")  # now a registered worker
        rc, _, err = self.cli("pack", "b", "TASK-3"); self.assertEqual(rc, 3); self.assertIn("worker session", err)
        self.assertIsNone(st.read_pack("p", "b"))

    def test_pack_order_and_cap_validation_and_touch_log(self):
        self.assertEqual(self.cli("pack", "a", "TASK-1", "bad")[0], 2)
        self.assertEqual(self.cli("pack", "a", "TASK-1", "TASK-1")[0], 2)
        self.assertEqual(self.cli("pack", "a", "TASK-1", "TASK-2", "TASK-3")[0], 0)
        self.assertEqual(self.cli("pack", "b", "TASK-3")[0], 3)
        self.assertEqual(self.cli("pack", "a", "TASK-1", "TASK-2", "--serial")[0], 0)
        self.assertEqual(self.cli("order", "a", "TASK-2", "TASK-3")[0], 2)
        self.assertEqual(self.cli("order", "a", "TASK-2", "TASK-1")[0], 0)
        self.assertEqual(st.read_pack("p", "a")["tasks"], ["TASK-2", "TASK-1"])
        self.assertEqual(self.cli("order", "zz", "TASK-1")[0], 3)
        self.cli("start-pack", "a")
        st.set_worker("p", SID % 3, task="TASK-1", state="running")
        self.assertEqual(self.cli("order", "a", "TASK-2")[0], 0)
        self.assertEqual(st.read_pack("p", "a")["tasks"], ["TASK-1", "TASK-2"])
        self.assertEqual(self.cli("pack", "a", "TASK-1")[0], 3)
        self.assertEqual(self.cli("close-pack", "a")[0], 3)
        for bad in (0, 9):
            self.assertEqual(self.cli("cap", str(bad))[0], 2)
        self.assertEqual(self.cli("cap", "8")[0], 0); self.assertEqual(st.config("p")["cap"], 8)
        log = (st.profile_dir("p") / "touch.log").read_text()
        for what in ("pack a", "start-pack a", "order a", "cap 8"):
            self.assertIn(what, log)
        self.assertNotIn("cap 9", log)
        out = self.cli("packs")[1]; self.assertIn("a running serial TASK-1 TASK-2", out)

    def test_a_pack_is_parallel_by_default_and_offers_every_ready_task_up_to_the_cap(self):
        self.blocked("TASK-3", "TASK-1")
        self.assertEqual(self.cli("pack", "d", "TASK-1", "TASK-2", "TASK-3")[0], 0)
        self.assertTrue(st.read_pack("p", "d")["parallel"])
        self.assertEqual(self.cli("start-pack", "d")[0], 0)
        self.assertEqual(sw.next_tasks("p"), ["TASK-1", "TASK-2"])  # TASK-3 waits for its blocker
        self.cli("cap", "1"); self.assertEqual(sw.next_tasks("p"), ["TASK-1"])
        self.assertEqual(self.cli("pack", "e", "TASK-4", "--serial", "--parallel")[0], 2)

    # pack branches, pack worktrees, the worker's map and the one-task-per-repo rule
    def repos(self):
        self.sib = self.t / "sib"; self.sib.mkdir()
        git(self.sib, "init", "-q", "-b", "dev"); git(self.sib, "config", "user.name", "T"); git(self.sib, "config", "user.email", "t@x.invalid")
        git(self.sib, "commit", "-q", "--allow-empty", "-m", "sib base")
        (self.hub / ".config").mkdir(); (self.hub / ".local").mkdir()
        (self.hub / ".config" / "repos.project.md").write_text(
            "| Repo | Required | Role | Default branch | Integration branch | Work mode |\n|---|---|---|---|---|---|\n"
            "| hub | yes | x | main | main | default-branch |\n| sib | no | x | dev | dev | ask |\n| a-b | no | x | unknown | unknown | ask |\n")
        (self.hub / ".local" / "repos.map").write_text(f"# map\nhub: {self.hub}\nsib: {self.sib}\n")
        self.wt = self.t / "wt"

    def task_file(self, task, repos, root=None):
        self.write_task(task, root, Repos=repos)

    def test_start_pack_makes_branch_and_worktree_and_is_safe_twice_and_refuses_a_foreign_path(self):
        self.repos()
        self.assertEqual(self.cli("pack", "a", "TASK-1", "--branch", "sib=feat/x")[0], 0)
        self.assertEqual(st.read_pack("p", "a")["branches"], {"sib": "feat/x"})
        self.assertEqual(self.cli("pack", "a", "TASK-1", "TASK-2")[0], 0)  # written again without --branch: kept
        self.assertEqual(st.read_pack("p", "a")["branches"], {"sib": "feat/x"})
        for _ in range(2):
            self.assertEqual(self.cli("start-pack", "a")[0], 0)
        pw = self.t / "sib-a"
        self.assertEqual(git(pw, "symbolic-ref", "--short", "HEAD"), "feat/x")
        self.assertEqual(git(pw, "rev-parse", "HEAD"), git(self.sib, "rev-parse", "dev"))
        self.cli("pause-pack", "a"); git(self.sib, "worktree", "remove", str(pw)); pw.mkdir()
        rc, _, err = self.cli("start-pack", "a")
        self.assertEqual(rc, 3); self.assertIn("is not a worktree of sib on feat/x", err)

    def test_start_pack_attaches_to_an_existing_branch_and_falls_back_to_the_checked_out_one_for_na(self):
        self.repos()
        git(self.sib, "branch", "feat/old"); git(self.sib, "commit", "-q", "--allow-empty", "-m", "later")
        self.cli("pack", "a", "TASK-1", "--branch", "sib=feat/old"); self.assertEqual(self.cli("start-pack", "a")[0], 0)
        self.assertEqual(git(self.t / "sib-a", "symbolic-ref", "--short", "HEAD"), "feat/old")
        r = self.hub / ".config" / "repos.project.md"; r.write_text(r.read_text().replace("| dev | dev |", "| dev | N/A |"))
        git(self.sib, "checkout", "-q", "-b", "elsewhere")
        self.cli("pack", "b", "TASK-2", "--branch", "sib=feat/new")
        rc, out, _ = self.cli("start-pack", "b")
        self.assertEqual(rc, 0); self.assertIn("branching from elsewhere", out)
        self.assertEqual(git(self.t / "sib-b", "rev-parse", "HEAD"), git(self.sib, "rev-parse", "elsewhere"))

    def test_hand_start_refuses_a_task_whose_repo_is_held_and_a_relative_map_path_and_a_linked_map_dir(self):
        self.repos()
        for t in ("TASK-1", "TASK-2"):
            self.task_file(t, "`sib`")
        self.cli("pack", "a", "TASK-1", "TASK-2", "--parallel", "--branch", "sib=feat/x"); self.cli("start-pack", "a")
        st.set_worker("p", SID % 1, task="TASK-1", state="running")
        rc, _, err = self.cli("start-worker", "TASK-2"); self.assertEqual(rc, 3); self.assertIn("TASK-1 holds repo 'sib'", err)
        (self.hub / ".local" / "repos.map").write_text("sib: rel/path\n")
        rc, _, err = self.cli("pack", "c", "TASK-5", "--branch", "sib=f/z"); self.assertEqual(rc, 3); self.assertIn("'sib' is not absolute", err)
        (self.hub / ".local" / "repos.map").write_text(f"sib: {self.sib}\n")
        st.drop_worker("p", SID % 1); self.task_file("TASK-2", "hub", self.wt)
        (self.t / "elsewhere").mkdir(); (self.wt / ".local").symlink_to(self.t / "elsewhere")
        rc, _, err = self.cli("start-worker", "TASK-2"); self.assertEqual(rc, 3); self.assertIn("symbolic link", err)
        self.assertEqual(list((self.t / "elsewhere").iterdir()), [])

    def test_pack_branch_refuses_an_unknown_slug_a_slug_without_a_map_line_and_a_bad_branch(self):
        self.repos()
        for argv, word in ((("--branch", "nope=x"), "'nope'"), (("--branch", "a-b=x"), "'a-b' has no path"),
                           (("--branch", "sib=-x"), "not a usable"), (("--branch", "sib=dev"), "default or integration"),
                           (("--branch", "sib=f/x", "--branch", "sib=f/y"), "twice"), (("--branch", "sib=a..b"), "not a usable")):
            rc, _, err = self.cli("pack", "a", "TASK-1", *argv)
            self.assertEqual(rc, 3, argv); self.assertIn(word, err)
        self.assertIsNone(st.read_pack("p", "a"))

    def test_start_worker_writes_a_map_that_resolves_and_keeps_the_first_tip_in_the_pack(self):
        self.repos()
        self.task_file("TASK-1", "sib", self.wt)
        self.cli("pack", "a", "TASK-1", "--branch", "sib=feat/x"); self.cli("start-pack", "a")
        self.assertEqual(self.cli("start-worker", "TASK-1")[0], 0)
        lines = (self.wt / ".local" / "repos.map").read_text().splitlines()
        self.assertIn(f"sib: {self.t / 'sib-a'}", lines); self.assertIn(f"hub: {self.hub}", lines)
        row = st.worker_for("p", task="TASK-1")
        tip = git(self.sib, "rev-parse", "dev")
        self.assertEqual(st.read_pack("p", "a")["tips"], {"sib": tip})
        git(self.t / "sib-a", "commit", "-q", "--allow-empty", "-m", "phase 1")
        self.cli("pause-pack", "a"); self.assertEqual(self.cli("start-pack", "a")[0], 0)
        self.assertEqual(st.read_pack("p", "a")["tips"], {"sib": tip})  # a second start-pack keeps the first tip
        os.environ["FAKE_READY_RC"] = "1"; self.assertEqual(self.cli("start-worker", "TASK-1")[0], 3); os.environ.pop("FAKE_READY_RC")
        self.assertEqual(st.read_pack("p", "a")["tips"], {"sib": tip})  # and so does a failed worker start
        self.assertIn("one commit per phase", next(l for l in self.log() if l["argv"][0] == "--bg")["argv"][-1])

    def test_start_worker_links_the_local_paths_and_refuses_what_is_in_the_way(self):
        self.repos(); (self.hub / ".gitignore").write_text("lab\nnotes.txt\nout\n")
        git(self.wt, "init", "-q", "-b", "main"); (self.wt / ".gitignore").write_text("lab\nnotes.txt\nout\n")  # the branch's own ignore lines decide
        conf = st.profile_dir("p") / "conf"; conf.mkdir()
        local = lambda *e: (conf / "profile.json").write_text(json.dumps({"local": list(e)}))
        self.running_pack(); self.write_task("TASK-1")
        local("lab/results/", "notes.txt", "out/")  # a directory entry is created in the hub; a missing file entry is skipped, said
        (self.hub / "out").mkdir(); (self.hub / "out" / "a").write_text("x"); (self.wt / "out").mkdir()
        rc, _, err = self.cli("start-worker", "TASK-1")  # a real directory in the way
        self.assertEqual(rc, 3); self.assertIn(str(self.wt / "out"), err); self.assertEqual(st.workers("p"), [])
        (self.wt / "out").rmdir()
        rc, out, _ = self.cli("start-worker", "TASK-1")
        self.assertEqual(rc, 0); self.assertIn("local notes.txt: not in the hub, skipped", out)
        self.assertEqual(((self.wt / "lab/results").resolve(), (self.wt / "out/a").read_text()), (self.hub / "lab/results", "x"))
        self.assertFalse((self.wt / "notes.txt").exists())
        st.drop_worker("p", st.worker_for("p", task="TASK-1")["session"])
        self.assertEqual(self.cli("start-worker", "TASK-1")[0], 0)  # a restart keeps the links
        st.drop_worker("p", st.worker_for("p", task="TASK-1")["session"])
        (self.wt / "out").unlink(); (self.wt / "out").symlink_to(self.t)  # a link to elsewhere is never followed or replaced
        self.assertEqual(self.cli("start-worker", "TASK-1")[0], 3); self.assertEqual((self.wt / "out").resolve(), self.t)
        for bad in ("../x", "/abs", ".local/repos.map", ".local", "a//b", "nope/", ":x"):  # not valid, or not ignored by git in the hub
            local(bad); self.assertEqual(self.cli("start-worker", "TASK-1")[0], 3, bad)
        local("lab", "lab/x"); self.assertIn("parent of another", self.cli("start-worker", "TASK-1")[2])
        (conf / "profile.json").write_text("{bad"); self.assertIn("profile.json cannot be read", self.cli("start-worker", "TASK-1")[2])

    def test_a_link_is_made_only_where_the_task_worktree_ignores_it_and_never_through_a_link_or_a_file(self):
        self.repos(); (self.hub / ".gitignore").write_text("shared/\nlab\nd\nf/x\nd/x\n"); (self.hub / "shared").mkdir()
        git(self.wt, "init", "-q", "-b", "main"); (self.wt / ".gitignore").write_text("shared/\nlab\nf\nf/x\n")
        conf = st.profile_dir("p") / "conf"; conf.mkdir()
        local = lambda e: (conf / "profile.json").write_text(json.dumps({"local": [e]}))
        self.running_pack(); self.write_task("TASK-1")
        local("shared")  # `shared/` ignores a directory, not the link: the link would be committable
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn("does not ignore shared", err)
        self.assertFalse(os.path.lexists(self.wt / "shared")); self.assertTrue((self.hub / "shared").is_dir())
        (self.wt / "f").write_text("x"); local("f/x/")  # a file at a parent of the link
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn("cannot link", err)
        (self.t / "other").mkdir(); (self.wt / "d").symlink_to(self.t / "other"); local("d/x/")  # a link at a parent
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn("would lie outside", err)
        self.assertEqual(list((self.t / "other").iterdir()), []); self.assertFalse((self.hub / "d").exists())

    def test_close_pack_removes_only_a_clean_worktree_at_the_tip_and_keeps_the_branch(self):
        self.repos(); self.cli("pack", "a", "TASK-1", "--branch", "sib=feat/x"); self.cli("start-pack", "a")
        wt = self.t / "sib-a"; (wt / "half.py").write_text("x")
        rc, out, _ = self.cli("close-pack", "a"); self.assertEqual(rc, 0); self.assertIn("kept", out); self.assertIn("uncommitted changes", out); self.assertTrue(wt.exists())
        (wt / "half.py").unlink(); git(wt, "commit", "-q", "--allow-empty", "-m", "phase 1")
        rc, out, _ = self.cli("close-pack", "a"); self.assertIn("not at the landed tip", out); self.assertTrue(wt.exists())
        st.write_pack("p", {**st.read_pack("p", "a"), "tips": {"sib": git(wt, "rev-parse", "HEAD")}})
        (self.sib / ".git/info/exclude").write_text("*.log\n")
        (wt / "run.log").write_text("evidence")  # an ignored file survives: the worktree stays
        rc, out, _ = self.cli("close-pack", "a"); self.assertIn("1 ignored file(s)", out); self.assertTrue((wt / "run.log").exists())
        (wt / "run.log").unlink()
        rc, out, _ = self.cli("close-pack", "a"); self.assertIn(f"removed {wt}", out); self.assertFalse(wt.exists())
        git(self.sib, "rev-parse", "--verify", "feat/x")  # the branch is still there (git raises when it is gone)

    def test_a_pack_without_branches_writes_no_map_and_no_worktree(self):
        self.repos()
        self.running_pack(("TASK-1",))
        self.assertEqual(self.cli("start-worker", "TASK-1")[0], 0)
        self.assertFalse((self.wt / ".local").exists()); self.assertFalse((self.t / "sib-a").exists())

    def test_two_tasks_on_one_pack_repo_are_never_offered_together_and_the_second_follows_the_first_landing(self):
        self.repos()
        for t, r in (("TASK-1", "sib"), ("TASK-2", "sib"), ("TASK-3", "hub")):
            self.task_file(t, r)
        self.cli("pack", "a", "TASK-1", "TASK-2", "TASK-3", "--parallel", "--branch", "sib=feat/x"); self.cli("start-pack", "a")
        self.assertEqual(sw.next_tasks("p"), ["TASK-1", "TASK-3"])
        st.set_worker("p", SID % 1, task="TASK-1", state="running")
        self.assertEqual(sw.next_tasks("p"), ["TASK-3"])
        st.set_worker("p", SID % 1, state="done")
        self.assertEqual(sw.next_tasks("p"), ["TASK-3"])
        st.emit("p", "landed", task="TASK-1")
        self.assertEqual(sw.next_tasks("p"), ["TASK-2", "TASK-3"])

    def blocked(self, task, cell):
        self.write_task(task, Blocked_by=cell)

    def test_blocked_by_offers_the_task_after_its_blocker_landed_and_a_started_blocker_alone_does_not_free_it(self):
        self.running_pack(("TASK-1", "TASK-2"), parallel=True)
        self.blocked("TASK-2", "`TASK-1` Phase 1, TASK-1")  # after start-pack: a phase in the cell is refused by the pack check, and offers must still read it
        self.assertEqual(sw.next_tasks("p"), ["TASK-1"])
        st.set_worker("p", SID % 1, task="TASK-1", state="done")
        self.assertEqual(sw.next_tasks("p"), [])
        rc, _, err = self.cli("start-worker", "TASK-2")
        self.assertNotEqual(rc, 0); self.assertIn("TASK-2 is blocked by TASK-1", err)
        st.emit("p", "landed", task="TASK-1")
        self.assertEqual(sw.next_tasks("p"), ["TASK-2"])

    def test_a_done_blocker_whose_code_pr_waits_for_the_owner_frees_its_child_which_starts_stacked_on_the_pr(self):
        self.running_pack(("TASK-1", "TASK-2"), parallel=True)
        self.blocked("TASK-2", "TASK-1")
        run = self.t / "wt1/docs/tasks_manager/_runs/TASK-1"; run.mkdir(parents=True)
        url = "https://github.com/acme/code/pull/7"
        (run / "state.md").write_text(f"PR: {url}\nMerge pending: {url} feat/x no merge grant for TASK-1\n")
        st.set_worker("p", SID % 1, task="TASK-1", state="running", cwd=str(self.t / "wt1"))
        self.assertEqual(sw._blockers("p", self.hub, "TASK-2"), ["TASK-1"])  # still working: it blocks
        st.set_worker("p", SID % 1, state="done")
        self.assertEqual((sw._blockers("p", self.hub, "TASK-2"), sw.next_tasks("p")), ([], ["TASK-2"]))
        self.assertIn(f"run `at pr stack {url} --branch <next> --task TASK-2` and open your PR with feat/x as its base",
                      sw.worker_prompt("p", "TASK-2"))
        self.assertNotIn("at pr stack", sw.worker_prompt("p", "TASK-1"))
        self.assertIn("first read `at sup inbox --task TASK-1`", sw.worker_prompt("p", "TASK-1", repair=True))
        self.assertNotIn("refused your closed-out task", sw.worker_prompt("p", "TASK-1"))
        (run / "state.md").write_text(f"Merge pending: {url} feat/x no merge grant\nMerged: {url} abc 2026-12-01T00:00:00Z\n")
        self.assertEqual(sw._blockers("p", self.hub, "TASK-2"), ["TASK-1"])  # merged, not landed: blocks as before
        (run / "state.md").unlink()
        self.assertEqual(sw._blockers("p", self.hub, "TASK-2"), ["TASK-1"])  # unreadable: blocks as before

    def test_an_injected_url_or_branch_never_reaches_the_prompt_nor_frees_the_child(self):
        self.running_pack(("TASK-1", "TASK-2"), parallel=True)
        self.blocked("TASK-2", "TASK-1")
        run = self.t / "wt1/docs/tasks_manager/_runs/TASK-1"; run.mkdir(parents=True)
        (run / "state.md").write_text("Merge pending: https://github.com/a/$(touch x)/pull/7 feat g\n"
                                      "Merge pending: https://github.com/a/b/pull/8 f;rm g\n"
                                      "Merge pending: https://github.com/a/b/pull/9\n")
        st.set_worker("p", SID % 1, task="TASK-1", state="done", cwd=str(self.t / "wt1"))
        self.assertEqual(sw._blockers("p", self.hub, "TASK-2"), ["TASK-1"])
        prompt = sw.worker_prompt("p", "TASK-2")
        self.assertNotIn("at pr stack", prompt); self.assertNotIn("$(", prompt); self.assertNotIn(";rm", prompt)

    def test_once_the_worktree_is_gone_the_hint_reads_the_hubs_run_state(self):
        self.running_pack(("TASK-1", "TASK-2"), parallel=True)
        self.blocked("TASK-2", "TASK-1")
        run = self.hub / "docs/tasks_manager/_runs/TASK-1"; run.mkdir(parents=True)
        url = "https://github.com/acme/code/pull/7"
        (run / "state.md").write_text(f"Merge pending: {url} feat/x no merge grant\n")
        st.set_worker("p", SID % 1, task="TASK-1", state="done", cwd=str(self.t / "gone"))  # removed by `at sup land`
        self.assertEqual(sw.pending_merges("p", "TASK-1"), [(url, "feat/x")])
        self.assertIn(f"at pr stack {url} --branch <next> --task TASK-2", sw.worker_prompt("p", "TASK-2"))

    def test_an_awaiting_merge_line_of_a_recorded_pr_gives_the_stack_hint(self):
        self.running_pack(("TASK-1", "TASK-2"), parallel=True)
        self.blocked("TASK-2", "TASK-1")
        run = self.hub / "docs/tasks_manager/_runs/TASK-1"; run.mkdir(parents=True)
        url = "https://github.com/acme/code/pull/7"
        (run / "state.md").write_text(f"PR: {url}\n")
        todo = self.hub / "docs/tasks_manager/_todos"; todo.mkdir(parents=True, exist_ok=True)
        (todo / "TASK-1-F_x.md").write_text(f"- Awaiting merge: {url}\n- Awaiting merge: {url}9\n")
        st.set_worker("p", SID % 1, task="TASK-1", state="done", cwd=str(self.t / "gone"))
        self.assertEqual(sw.pending_merges("p", "TASK-1"), [(url, "-")])
        prompt = sw.worker_prompt("p", "TASK-2")
        self.assertIn(f"at pr stack {url} --branch <next> --task TASK-2", prompt)
        self.assertNotIn("branch -", prompt)

    def test_an_archived_blocker_outside_the_pack_does_not_block_and_dash_or_none_names_no_blocker(self):
        arch = self.hub / "docs/tasks_manager/_todos_archived"; arch.mkdir(parents=True); (arch / "TASK-9-x.md").write_text("# x\n")
        self.running_pack(parallel=True)
        self.blocked("TASK-1", "TASK-9 Phase 2"); self.blocked("TASK-2", "\u2014"); self.blocked("TASK-3", "none")  # after start-pack: see above
        self.assertEqual(sw._blockers("p", self.hub, "TASK-1"), [])  # the archive of the hub is read, not only the landed events
        self.assertEqual(sw.next_tasks("p"), ["TASK-1", "TASK-2", "TASK-3"])

    def test_pack_and_start_pack_refuse_an_open_blocker_outside_the_pack_a_serial_order_against_an_edge_and_a_cycle(self):
        self.blocked("TASK-2", "TASK-1"); self.blocked("TASK-3", "TASK-7")
        for argv, edge in ((("TASK-3",), "TASK-3 is blocked by TASK-7"), (("TASK-2", "TASK-1", "--serial"), "TASK-2 is blocked by TASK-1")):
            rc, _, err = self.cli("pack", "a", *argv); self.assertEqual(rc, 3, err); self.assertIn(edge, err)
        self.assertEqual(self.cli("pack", "a", "TASK-2", "TASK-1")[0], 0)  # parallel (the default): the order is free
        self.blocked("TASK-4", "TASK-5"); self.blocked("TASK-5", "TASK-4")
        rc, _, err = self.cli("pack", "b", "TASK-4", "TASK-5", "--parallel"); self.assertEqual(rc, 3); self.assertIn("cycle", err)
        self.assertIn("is blocked by", err)
        self.blocked("TASK-6", "TASK-6")
        rc, _, err = self.cli("pack", "c", "TASK-6"); self.assertEqual(rc, 3); self.assertIn("TASK-6 is blocked by TASK-6", err)
        self.blocked("TASK-1", "TASK-5")  # the task file changed after `pack`: start-pack checks again
        rc, _, err = self.cli("start-pack", "a"); self.assertEqual(rc, 3); self.assertIn("TASK-1 is blocked by TASK-5", err)

    def test_an_unreadable_task_file_in_a_serial_pack_is_offered_and_start_worker_refuses_it_by_name(self):
        self.running_pack(("TASK-1", "TASK-2"))
        (self.hub / "docs/tasks_manager/_todos").mkdir(parents=True, exist_ok=True)
        (self.hub / "docs/tasks_manager/_todos/TASK-1-x.md").write_bytes(b"\xff\xfe")
        self.assertEqual(sw.next_tasks("p"), ["TASK-1"])
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn("TASK-1-x.md cannot be read", err)

    def test_a_non_ascii_digit_in_a_blocked_by_cell_neither_raises_nor_blocks(self):
        self.blocked("TASK-2", "RM-\u0661")
        self.running_pack(("TASK-1", "TASK-2"), parallel=True)
        self.assertEqual(sw.next_tasks("p"), ["TASK-1", "TASK-2"])

    def test_an_edge_written_after_start_pack_is_offered_and_refused_with_the_edge_named(self):
        self.running_pack(("TASK-1", "TASK-2"), parallel=True)
        self.blocked("TASK-1", "TASK-7")
        self.assertEqual(sw.next_tasks("p"), ["TASK-1", "TASK-2"])
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn("TASK-1 is blocked by TASK-7", err)
        self.blocked("TASK-1", "TASK-2"); self.blocked("TASK-2", "TASK-1")
        self.assertEqual(sw.next_tasks("p"), ["TASK-1", "TASK-2"])
        rc, _, err = self.cli("start-worker", "TASK-2"); self.assertEqual(rc, 3); self.assertIn("TASK-2 is blocked by TASK-1, and", err)

    def test_the_cycle_message_names_an_edge_on_the_cycle_for_a_serial_self_edge_and_a_task_that_only_waits_on_it(self):
        self.blocked("TASK-1", "TASK-1")
        rc, _, err = self.cli("pack", "a", "TASK-1"); self.assertEqual(rc, 3); self.assertIn("TASK-1 is blocked by TASK-1, and the blockers of the pack form a cycle", err)
        self.blocked("TASK-1", "TASK-2"); self.blocked("TASK-2", "TASK-3"); self.blocked("TASK-3", "TASK-2")
        rc, _, err = self.cli("pack", "a", "TASK-1", "TASK-2", "TASK-3", "--parallel"); self.assertEqual(rc, 3)
        self.assertTrue("TASK-2 is blocked by TASK-3, and" in err or "TASK-3 is blocked by TASK-2, and" in err, err)

    def test_a_healthy_pack_listed_after_an_unhealthy_one_still_gets_the_only_slot(self):
        self.blocked("TASK-1", "TASK-7")
        for name, task in (("a", "TASK-1"), ("b", "TASK-2")):  # written as a running pack, as if the edge came after start-pack
            st.write_pack("p", {"name": name, "tasks": [task], "parallel": True, "state": "running"})
        self.cli("cap", "1")
        self.assertEqual(sw.next_tasks("p"), ["TASK-2"])

    def test_start_pack_refuses_with_a_readiness_line_and_leaves_the_pack_as_it_was(self):
        self.fill = False; self.write_task("TASK-1"); self.cli("pack", "a", "TASK-1", "TASK-2")  # TASK-2 has no task file
        before = st.read_pack("p", "a")
        rc, _, err = self.cli("start-pack", "a")
        self.assertEqual(rc, 3); self.assertIn("pack 'a' is not ready", err); self.assertIn("TASK-2: no task file", err)
        self.assertEqual(st.read_pack("p", "a"), before)

    def test_start_pack_restarts_a_paused_pack_whose_task_was_archived(self):
        self.running_pack(("TASK-1", "TASK-2")); self.cli("pause-pack", "a")
        (self.hub / "docs/tasks_manager/_todos_archived").mkdir(parents=True)
        (self.hub / "docs/tasks_manager/_todos/TASK-1-x.md").rename(self.hub / "docs/tasks_manager/_todos_archived/TASK-1-x.md")
        self.assertEqual(self.cli("start-pack", "a")[0], 0)
        self.fill = False; (self.hub / "docs/tasks_manager/_todos/TASK-2-x.md").unlink()
        rc, _, err = self.cli("start-pack", "a"); self.assertEqual(rc, 3); self.assertIn("TASK-2: no task file", err)

    # `local` links, --add-dir, unreadable files, accept-tip
    def local_start(self, *entries, ignore="data/cache.db\nlab/results\n"):
        self.repos(); (self.hub / ".gitignore").write_text(ignore)
        git(self.wt, "init", "-q", "-b", "main"); (self.wt / ".gitignore").write_text(ignore)
        self.running_pack(("TASK-1",)); self.write_task("TASK-1")
        conf = st.profile_dir("p") / "conf"; conf.mkdir()  # after start-pack: its readiness check wants a `resources` key
        (conf / "profile.json").write_text(json.dumps({"local": list(entries)}))

    def sessions(self, n=0):
        """The calls that start or resume a session (not `stop` or `agents`); waits for n of them (a headless one is async)."""
        for _ in range(100):
            calls = [c["argv"] for c in self.log() if c["argv"][0] in ("-p", "--bg")]
            if len(calls) >= n: break
            time.sleep(0.05)
        return calls

    def test_a_hub_file_entry_is_linked_and_every_start_and_wake_passes_add_dir_for_the_linked_entries_only(self):
        (self.hub / "data").mkdir(); (self.hub / "data/cache.db").write_text("x")
        self.local_start("data/cache.db", "lab/results/", "gone.txt")
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 0, err)
        self.assertEqual((self.wt / "data/cache.db").resolve(), self.hub / "data/cache.db")
        dirs = ["--add-dir", str(self.hub / "data"), str(self.hub / "lab/results")]  # the file's parent, the directory itself; not the skipped entry
        self.assertEqual(self.sessions()[0][-3:], dirs); self.assertIn("Execute task TASK-1", self.sessions()[0][-4])
        row = st.worker_for("p", task="TASK-1")
        self.assertTrue(sw.wake("p", row["session"], "go"))
        self.assertEqual(self.sessions()[1], ["--bg", "--resume", row["session"], "go"])  # a bg resume takes no flag: --add-dir is saved
        st.set_worker("p", row["session"], mode="headless", pid=999999999)
        self.assertGreater(sw.wake("p", row["session"], "go2"), 1)
        self.assertEqual(self.sessions(3)[2][-4:], ["go2", *dirs])
        st.drop_worker("p", row["session"])
        self.assertEqual(self.cli("start-worker", "TASK-1", "--headless")[0], 0)
        self.assertEqual(self.sessions(4)[3][-3:], dirs)

    def test_no_local_entry_leaves_the_worker_argv_alone_and_a_link_loop_is_refused_by_path(self):
        self.local_start("lab/results/"); loop = self.wt / "lab/results"; loop.parent.mkdir()
        os.symlink(self.wt / "lab/b", loop); os.symlink(loop, self.wt / "lab/b")
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn(f"{loop} is a symbolic link loop", err)
        loop.unlink(); (self.wt / "lab/b").unlink()
        (st.profile_dir("p") / "conf/profile.json").write_text("{}")
        self.assertEqual(self.cli("start-worker", "TASK-1")[0], 0)
        self.assertEqual(self.sessions()[-1][-1][:12], "Execute task")  # the prompt is last: no --add-dir

    def test_an_unreadable_task_file_in_a_pack_with_branches_makes_the_pack_late_not_a_crash(self):
        self.repos(); self.task_file("TASK-1", "sib"); self.task_file("TASK-2", "hub"); self.cli("cap", "5")
        self.cli("pack", "a", "TASK-1", "TASK-2", "--parallel", "--branch", "sib=feat/x"); self.cli("start-pack", "a")
        (self.hub / "docs/tasks_manager/_todos/TASK-1-x.md").write_bytes(b"\xff\xfe")
        self.assertEqual(sw.next_tasks("p"), ["TASK-1", "TASK-2"])  # both late: the pack is unhealthy
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn("TASK-1-x.md cannot be read", err)
        st.set_worker("p", SID % 1, task="TASK-1", state="running")  # a started task whose file cannot be read
        self.assertEqual(sw.next_tasks("p"), ["TASK-2"])

    def test_a_map_or_registry_that_is_not_utf8_is_refused_by_name_and_so_is_an_unwritable_worker_map(self):
        self.repos()
        for f in (self.hub / ".local/repos.map", self.hub / ".config/repos.project.md"):
            good = f.read_bytes(); f.write_bytes(b"\xff\xfe")
            with self.assertRaises(sw.Refused) as c: sw._repos(self.hub)
            self.assertIn(f"{f} cannot be read", str(c.exception))
            f.write_bytes(good)
        self.task_file("TASK-1", "sib"); self.cli("pack", "a", "TASK-1", "--branch", "sib=feat/x"); self.cli("start-pack", "a")
        (self.wt / ".local").write_text("x")  # `.local` is a file
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn(str(self.wt / ".local" / "repos.map"), err)
        (self.wt / ".local").unlink(); (self.wt / ".local/repos.map").mkdir(parents=True)  # the map is a directory
        rc, _, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 3); self.assertIn(str(self.wt / ".local" / "repos.map"), err)

    def test_accept_tip_records_the_branch_head_and_refuses_what_it_must(self):
        self.repos(); self.task_file("TASK-1", "sib"); self.cli("pack", "a", "TASK-1", "--branch", "sib=feat/x"); self.cli("start-pack", "a")
        wt = self.t / "sib-a"; git(wt, "commit", "-q", "--allow-empty", "-m", "fixup"); head = git(wt, "rev-parse", "HEAD")
        for argv in (("zz", "sib"), ("a", "hub")):  # an unknown pack, a repo the pack has no branch in
            rc, _, err = self.cli("accept-tip", *argv); self.assertEqual(rc, 3, err)
        (wt / "half.py").write_text("x")
        rc, _, err = self.cli("accept-tip", "a", "sib"); self.assertEqual(rc, 3); self.assertIn("uncommitted changes", err)
        (wt / "half.py").unlink(); st.set_worker("p", SID % 1, task="TASK-1", state="running")
        rc, _, err = self.cli("accept-tip", "a", "sib"); self.assertEqual(rc, 3); self.assertIn("TASK-1 was started and is not landed", err)
        self.assertNotEqual(st.read_pack("p", "a")["tips"]["sib"], head)
        st.drop_worker("p", SID % 1)
        rc, out, _ = self.cli("accept-tip", "a", "sib"); self.assertEqual(rc, 0); self.assertIn(head[:12], out)
        self.assertEqual(st.read_pack("p", "a")["tips"], {"sib": head})

    def test_a_hub_root_file_is_linked_but_never_adds_the_hub_as_a_directory_and_start_worker_says_so(self):
        (self.hub / ".env").write_text("x"); (self.hub / "data").mkdir(); (self.hub / "data/cache.db").write_text("x")
        self.local_start(".env", "data/cache.db", ignore=".env\ndata/cache.db\n")
        rc, out, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 0, err)
        self.assertEqual((self.wt / ".env").resolve(), self.hub / ".env")
        self.assertEqual(self.sessions()[0][-2:], ["--add-dir", str(self.hub / "data")]); self.assertNotIn(str(self.hub), self.sessions()[0][:-1])
        self.assertIn(".env: linked, not writable by the worker: a file at the hub root", out); self.assertNotIn("data/cache.db:", out)

    def test_a_wake_says_when_local_cannot_be_read_and_finds_the_hub_from_the_worktree_when_the_profile_has_no_hub_key(self):
        (self.hub / "data").mkdir(); (self.hub / "data/cache.db").write_text("x")
        self.local_start("data/cache.db"); self.assertEqual(self.cli("start-worker", "TASK-1")[0], 0)
        row = st.worker_for("p", task="TASK-1"); conf = st.profile_dir("p") / "conf/profile.json"
        conf.write_text("{"); err = io.StringIO()
        with redirect_stderr(err): self.assertTrue(sw.wake("p", row["session"], "go"))
        self.assertEqual(err.getvalue(), "")  # a bg wake reads no local entries: the session saved its --add-dir
        self.assertEqual(self.sessions()[-1], ["--bg", "--resume", row["session"], "go"])
        conf.write_text(json.dumps({"local": ["data/cache.db"]}))
        wt2 = self.t / "wt2"; git(self.hub, "worktree", "add", "-q", "-b", "x", str(wt2)); (wt2 / "data").mkdir(); os.symlink(self.hub / "data/cache.db", wt2 / "data/cache.db")
        st.set_worker("p", row["session"], cwd=str(wt2)); st.set_config("p", hub=None)
        self.assertTrue(sw.wake("p", row["session"], "go"))  # the process cwd is not the hub
        self.assertEqual(self.sessions()[-1], ["--bg", "--resume", row["session"], "go"])  # never a flag: it would start a copy

    def test_accept_tip_refuses_while_an_unlanded_task_with_a_stopped_worker_holds_the_repo(self):
        self.repos(); self.task_file("TASK-1", "sib"); self.cli("pack", "a", "TASK-1", "--branch", "sib=feat/x"); self.cli("start-pack", "a")
        wt = self.t / "sib-a"
        for n in (1, 2): git(wt, "commit", "-q", "--allow-empty", "-m", f"c{n}")
        tip = st.read_pack("p", "a")["tips"]["sib"]; st.set_worker("p", SID % 1, task="TASK-1", state="stopped")
        rc, _, err = self.cli("accept-tip", "a", "sib"); self.assertEqual(rc, 3); self.assertIn("TASK-1 was started and is not landed", err)
        self.assertEqual(st.read_pack("p", "a")["tips"]["sib"], tip)
        self.assertIn("at sup close-pack a", err)  # the way out for a task given up: a closed pack accepts
        self.assertEqual(self.cli("close-pack", "a")[0], 0)
        rc, out, err = self.cli("accept-tip", "a", "sib"); self.assertEqual(rc, 0, err); self.assertNotEqual(st.read_pack("p", "a")["tips"]["sib"], tip)

    def test_a_local_entry_under_the_agent_settings_or_git_of_the_hub_adds_no_directory(self):
        (self.hub / ".claude").mkdir(exist_ok=True); (self.hub / ".claude/settings.local.json").write_text("{}")
        self.local_start(".claude/settings.local.json", ignore=".claude/settings.local.json\n")
        rc, out, err = self.cli("start-worker", "TASK-1"); self.assertEqual(rc, 0, err)
        self.assertNotIn("--add-dir", self.sessions()[0])

    def test_a_tip_never_moves_backwards_and_a_pack_repo_with_no_tip_refuses_the_landing(self):
        self.repos(); self.task_file("TASK-1", "sib"); self.cli("pack", "a", "TASK-1", "--branch", "sib=feat/x"); self.cli("start-pack", "a")
        wt = self.t / "sib-a"; pack = st.read_pack("p", "a"); tip0 = pack["tips"]["sib"]
        heads = []
        for n in (1, 2):
            git(wt, "commit", "-q", "--allow-empty", "-m", f"phase {n}"); heads.append(git(wt, "rev-parse", "HEAD"))
        with redirect_stdout(io.StringIO()) as out:
            sw.advance_tips("p", pack, self.hub, f"sib feat/x {tip0}..{heads[1]}")
            self.assertEqual(st.read_pack("p", "a")["tips"], {"sib": heads[1]})
            sw.advance_tips("p", st.read_pack("p", "a"), self.hub, f"sib feat/x {heads[0]}..{heads[0]}")  # older than the stored tip
        self.assertEqual(st.read_pack("p", "a")["tips"], {"sib": heads[1]}); self.assertIn("not an ancestor", out.getvalue())
        self.assertIn("accept-tip a sib", out.getvalue())
        with self.assertRaises(sw.Refused) as c: sw.land_ranges(self.hub, {**pack, "tips": {}}, "TASK-1")
        self.assertIn("no recorded tip", str(c.exception))

    def stale_tip(self):
        """Pack `a` on sib feat/x whose recorded tip was landed, then the branch reset onto dev two commits later; returns dev."""
        self.repos(); self.task_file("TASK-1", "sib"); self.cli("pack", "a", "TASK-1", "--branch", "sib=feat/x"); self.cli("start-pack", "a")
        wt = self.t / "sib-a"; git(wt, "commit", "-q", "--allow-empty", "-m", "landed work"); st.write_pack("p", {**st.read_pack("p", "a"), "tips": {"sib": git(wt, "rev-parse", "HEAD")}})
        for n in (1, 2): git(self.sib, "commit", "-q", "--allow-empty", "-m", f"dev {n}")
        git(wt, "reset", "-q", "--hard", "dev")
        return git(self.sib, "rev-parse", "dev")

    def test_a_branch_reset_onto_dev_lands_from_the_merge_base_and_is_repaired_once_nobody_holds_it(self):
        dev = self.stale_tip(); wt = self.t / "sib-a"; pack = st.read_pack("p", "a")
        self.assertEqual((sw.pack_reset(self.hub, pack), sw.pack_ahead(self.hub, pack)), ({"sib": "feat/x"}, {}))  # not "3 commits above"
        self.assertEqual(sw.land_ranges(self.hub, pack, "TASK-1"), {"sib": ("feat/x", dev, dev)})  # no dev history in the range
        st.set_worker("p", SID % 1, task="TASK-1", state="running")
        self.assertEqual(sw.repair_tips("p", "a"), [])  # TASK-1 holds the repo
        st.drop_worker("p", SID % 1); (wt / "half.py").write_text("x")
        self.assertEqual(sw.repair_tips("p", "a"), [])  # a dirty pack worktree
        (wt / "half.py").unlink(); lines = sw.repair_tips("p", "a")
        self.assertEqual(len(lines), 1); self.assertIn("was reset", lines[0]); self.assertEqual(st.read_pack("p", "a")["tips"], {"sib": dev})
        self.assertEqual(sw.repair_tips("p", "a"), [])  # a tip on the branch is never moved

    def test_a_reset_branch_with_a_commit_of_its_own_is_not_repaired_until_a_landing_records_the_commit(self):
        dev = self.stale_tip(); wt = self.t / "sib-a"
        git(wt, "commit", "-q", "--allow-empty", "-m", "own work"); head = git(wt, "rev-parse", "HEAD"); pack = st.read_pack("p", "a")
        self.assertEqual(sw.pack_reset(self.hub, pack), {}); self.assertIn("sib", sw.pack_ahead(self.hub, pack))  # commits above: accept-tip's case
        self.assertEqual(sw.repair_tips("p", "a"), []); self.assertEqual(st.read_pack("p", "a")["tips"], pack["tips"])  # nobody holds it, still not taken
        self.assertEqual(sw.land_ranges(self.hub, pack, "TASK-1"), {"sib": ("feat/x", dev, head)})
        sw.advance_tips("p", pack, self.hub, f"sib feat/x {dev}..{head}")  # the landing recorded the commit above the reset point
        self.assertEqual(st.read_pack("p", "a")["tips"], {"sib": head})

    def test_no_profile_is_a_usage_error(self):
        with self.assertRaises(SystemExit) as c, redirect_stderr(io.StringIO()):
            self.cli("packs", profile=False)
        self.assertEqual(c.exception.code, 2)

    def test_a_wake_that_starts_a_copy_stops_the_copy_and_fails(self):
        self.live_row(1, state="waiting", waiting_for="lab", cwd=str(self.t / "wt"))
        (self.t / "resume.copy").write_text("")
        self.assertFalse(sw.wake("p", SID % 1, "go"))
        self.assertEqual([c["argv"] for c in self.log()][-1], ["stop", "e8ad3784"])

    def test_a_wake_waits_for_the_stopped_session_to_exit_and_gives_up_without_a_resume(self):
        self.live_row(1, state="waiting", waiting_for="lab", cwd=str(self.t / "wt"))
        (self.t / "stop.fail").write_text("")  # never exits; the stop call fails and the session stays listed with a pid
        self.assertFalse(sw.wake("p", SID % 1, "go"))
        self.assertFalse([c for c in self.log() if "--resume" in c["argv"]])

    def test_a_wake_waits_until_a_slow_stop_exits_and_says_why_when_it_never_does(self):
        self.assertGreaterEqual(sw.GONE_WAIT, 60)  # a real stop took more than 14 s to exit
        sw.POLL_DELAY = 0.2; old = sw.GONE_WAIT; sw.GONE_WAIT = 2.0; self.addCleanup(setattr, sw, "GONE_WAIT", old)
        self.live_row(1, state="waiting", waiting_for="Q1", cwd=str(self.t / "wt"))
        (self.t / "linger").write_text("0.6")  # gone 0.6 s after the stop
        self.assertTrue(sw.wake("p", SID % 1, "go")); self.assertEqual(sw.WAKE_SAID, [])
        (self.t / "linger").write_text("30")
        self.assertFalse(sw.wake("p", SID % 1, "go"))
        self.assertEqual(sw.WAKE_SAID, ["the session did not exit within 2 s of claude stop"])
        (self.t / "linger").unlink(); (self.t / "gone_at").unlink(); (self.t / "resume.copy").write_text("")
        self.assertFalse(sw.wake("p", SID % 1, "go"))
        self.assertEqual(sw.WAKE_SAID, ["resume: claude started a copy e8ad3784 instead (stopped)"])

    def agent(self, sid, name, age=600, pid=77, kind="background"):
        return {"sessionId": sid, "name": name, "pid": pid, "kind": kind, "startedAt": (time.time() - age) * 1000}

    def test_reap_stops_only_untracked_bg_sessions_of_the_profile_past_the_grace(self):
        self.running_pack(("TASK-1", "TASK-2"))
        self.live_row(1, "TASK-1")
        orphan, dup = "eeee1111-0000-4000-8000-000000000001", "eeee2222-0000-4000-8000-000000000002"
        found = [self.agent(SID % 1, "p-TASK-1"),                     # tracked
                 self.agent(dup, "p-TASK-1"),                         # a second session of a tracked task
                 self.agent(orphan, "p-TASK-2"),                      # a lost start
                 self.agent("eeee3333-0000-4000-8000-000000000003", "p-TASK-2", age=10),     # a start in progress
                 self.agent("eeee4444-0000-4000-8000-000000000004", "p-TASK-9"),             # not a task of a pack
                 self.agent("eeee5555-0000-4000-8000-000000000005", "q-TASK-2"),             # another profile
                 self.agent("eeee6666-0000-4000-8000-000000000006", "p-TASK-2", pid=None),   # already stopped
                 self.agent("eeee7777-0000-4000-8000-000000000007", "p-TASK-2", kind="interactive"),
                 self.agent("eeee8888-0000-4000-8000-000000000008", "p-topic-x")]          # an untracked topic
        self.assertEqual(sw.reap("p", found, dry=True),
                         ["would reap p-TASK-1 eeee2222", "would reap p-TASK-2 eeee1111", "would reap p-topic-x eeee8888"])
        self.assertEqual(self.log(), [])
        sw.reap("p", found)
        self.assertEqual([c["argv"] for c in self.log()], [["stop", "eeee2222"], ["stop", "eeee1111"], ["stop", "eeee8888"]])
        self.assertEqual(sw.reap("p", None), [])  # `claude agents` failed: nobody is reaped

    def test_reap_command_and_watcher_pass(self):
        self.running_pack(("TASK-1",))
        rc, out, _ = self.cli("reap", "--dry-run")
        self.assertEqual((rc, out), (0, "no orphan sessions\n"))
        self.assertEqual(sw.orphans("p", [self.agent(SID % 1, "p-TASK-1")])[0]["sessionId"], SID % 1)
        os.environ["AGENTS_SUP_TOPIC"] = "x"
        rc, _, err = self.cli("reap")
        self.assertEqual(rc, 3); self.assertIn("not for a topic session", err)


class Transcript(unittest.TestCase):
    def test_transcript_is_found_by_session_and_the_limit_reset_is_the_next_clock_time_after_the_message(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "projects"; (root / "-home-x-wt").mkdir(parents=True)
        f = root / "-home-x-wt" / (SID % 1 + ".jsonl")
        say = lambda ts, text: json.dumps({"type": "assistant", "uuid": "u-" + ts, "timestamp": ts,
                                           "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}})
        user = json.dumps({"type": "user", "message": {"content": "hi"}})
        self.assertIsNone(sw.transcript(SID % 1, root)); self.assertIsNone(sw.transcript("../x", root))
        f.write_text(say("2026-11-27T11:49:03.120Z", "You've hit your 5-hour limit \u00b7 resets 2:30pm (UTC)") + "\n" + user + "\n")
        self.assertEqual(sw.transcript(SID % 1, root), f)
        self.assertEqual(sw.limit_reset(f), ("u-2026-11-27T11:49:03.120Z", datetime(2026, 11, 27, 14, 30, tzinfo=timezone.utc).timestamp()))
        f.write_text(say("2026-11-27T23:10:00Z", "You've hit your weekly limit \u00b7 resets 1am (UTC)") + "\n")
        self.assertEqual(sw.limit_reset(f)[1], datetime(2026, 11, 28, 1, 0, tzinfo=timezone.utc).timestamp())  # past midnight
        f.write_text(say("2026-11-27T10:00:00Z", "You've hit your limit \u00b7 resets 3pm (Europe/Berlin)") + "\n")
        self.assertEqual(sw.limit_reset(f)[1], datetime(2026, 11, 27, 14, 0, tzinfo=timezone.utc).timestamp())  # 15:00 CET
        f.write_text(say("2026-11-27T10:00:00Z", "You've hit your limit \u00b7 resets 3pm (UTC)") + "\n" + say("2026-11-27T15:05:00Z", "Done."))
        self.assertIsNone(sw.limit_reset(f))  # only the last assistant message counts
        for text, want in (("limit \u00b7 resets Dec 3, 11pm (UTC)", (11, 23, 0)), ("5-hour limit \u00b7 resets 5:20am", (12, 5, 20)),
                           ("weekly limit \u00b7 resets 11pm (UTC)", (11, 23, 0))):  # a day of a date is not an hour
            f.write_text(say("2026-11-11T12:00:00Z", "You've hit your " + text) + "\n")
            self.assertEqual(sw.limit_reset(f)[1], datetime(2026, 11, want[0], want[1], want[2], tzinfo=timezone.utc).timestamp(), text)
        f.write_text(say("2026-11-11T12:00:00Z", "You've hit your limit \u00b7 resets Dec 3") + "\n")
        self.assertEqual(sw.limit_reset(f)[1], datetime(2026, 11, 11, 13, 0, tzinfo=timezone.utc).timestamp())  # no clock: in 1 h


if __name__ == "__main__":
    unittest.main()
