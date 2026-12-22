#!/usr/bin/env python3
"""`at sup` end to end through lib/at.py: init, pack, a worker's question and answer, the watcher waking and landing it.

Real code throughout; only `claude` is a fake script (AGENTS_CLAUDE_BIN) and the hub is a throwaway git repo
without a task ledger. The commands run in a non-git directory, so the hub comes from the profile's config.
"""
import json, os, stat, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "plugins/agents-core/lib"
sys.path.insert(0, str(LIB))
import sup_guard
import sup_state as st

TASK_FILE = """| Field | Value |
|---|---|
| Task ID | TST-009 |

## Ready task

Resources: none

### Phases

#### Phase 1: Build

Files: `src/a.py`
- Checks: `python3 -m unittest`
- [ ] do it

### Acceptance criteria

- [ ] works

### Unattended run

Checked: 2026-11-26, READY
Authorised: restart the dev server
Owner only: push
Defaults: if X, do Y
"""
FAKE_CLAUDE = """#!/usr/bin/env python3
import json, os, sys
d, a = os.environ["FAKE_DIR"], sys.argv[1:]
def env_of(a):  # like claude 2.1.33x: a bg session never sees the launching env, only --settings env
    if "--bg" not in a: return dict(os.environ)
    return json.loads(a[a.index("--settings") + 1]).get("env", {}) if "--settings" in a else {}
with open(d + "/claude.log", "a") as f:
    f.write(json.dumps({"argv": a, "cwd": os.getcwd(), "env": {k: v for k, v in env_of(a).items() if k.startswith("AGENTS_")}}) + "\\n")
if "--resume" in a:
    print("woke session " + a[a.index("--resume") + 1][:8] + " with its saved options")
    if os.path.exists(d + "/stopped"): os.remove(d + "/stopped")
elif a[:1] == ["stop"]:
    open(d + "/stopped", "w").write(a[1])
elif a[:1] == ["--bg"]:
    name = a[a.index("--name") + 1]
    import uuid; sid = str(uuid.uuid4())  # like the real CLI: --bg picks the id and ignores --session-id
    open(d + "/name", "w").write(name); open(d + "/sid", "w").write(sid)
    print("backgrounded \\u00b7 " + sid[:8] + " \\u00b7 " + name)
elif a[:1] == ["agents"]:
    sid = open(d + "/sid").read() if os.path.exists(d + "/sid") else ""
    gone = os.path.exists(d + "/stopped")
    print(json.dumps([{"sessionId": sid, "name": "x", "pid": None if gone else 77}] if sid else []))
elif "-p" in a:
    print(json.dumps({"result": "TICK done: 1 handled, 0 left for the owner", "total_cost_usd": 0.01}))
"""
TASK = "TST-009"


def git(path, *a):
    return subprocess.run(["git", "-C", str(path), *a], capture_output=True, text=True, check=True).stdout.strip()


class Flow(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(); self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name).resolve()
        self.hub, self.work = self.tmp / "hub", self.tmp / "elsewhere"
        self.hub.mkdir(); self.work.mkdir()
        git(self.hub, "init", "-q", "-b", "main"); git(self.hub, "config", "user.name", "T"); git(self.hub, "config", "user.email", "t@example.invalid")
        (self.hub / "README.md").write_text("base\n")
        todo = self.hub / "docs/tasks_manager/_todos"; todo.mkdir(parents=True)
        (todo / f"{TASK}-F_x.md").write_text(TASK_FILE)
        git(self.hub, "add", "-A"); git(self.hub, "commit", "-q", "-m", "base")
        for name, body in (("claude", FAKE_CLAUDE), ("at", f'#!/bin/sh\nexec "{sys.executable}" "{LIB / "at.py"}" "$@"\n')):
            (self.tmp / name).write_text(body); (self.tmp / name).chmod(stat.S_IRWXU)
        (self.tmp / "profile.json").write_text(json.dumps({"repos": [], "resources": [], "cap": 2, "land": "auto", "operators": []}))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("AGENTS_", "CLAUDE_CODE_", "CODEX_", "FAKE_")) and k != "AT_TASK_ROLE"}
        self.env.update(AGENTS_SUP_DIR=str(self.tmp / "sup"), AGENTS_LEASE_DIR=str(self.tmp / "leases"), AGENTS_CLAUDE_BIN=str(self.tmp / "claude"),
                        AGENTS_AT_BIN=str(self.tmp / "at"), FAKE_DIR=str(self.tmp),
                        XDG_STATE_HOME=str(self.tmp / "xdg-state"))  # the grant store: never the real one
        os.environ.update(AGENTS_SUP_DIR=self.env["AGENTS_SUP_DIR"], AGENTS_LEASE_DIR=self.env["AGENTS_LEASE_DIR"])
        self.addCleanup(lambda: [os.environ.pop(k, None) for k in ("AGENTS_SUP_DIR", "AGENTS_LEASE_DIR")])

    def at(self, *argv, env=None, ok=True, profile="p"):
        p = subprocess.run([sys.executable, str(LIB / "at.py"), "sup", *argv, "--profile", profile], cwd=self.work, capture_output=True,
                           text=True, env={**self.env, **(env or {})}, timeout=60)
        if ok:
            self.assertEqual(p.returncode, 0, f"at sup {' '.join(argv)}: {p.stdout}{p.stderr}")
        return p

    def claude_calls(self):
        return [json.loads(x) for x in (self.tmp / "claude.log").read_text().splitlines()]

    def test_init_to_landed(self):
        self.at("init", "--hub", str(self.hub), "--from", str(self.tmp / "profile.json"))
        self.assertEqual(st.config("p")["hub"], str(self.hub))
        self.assertEqual(git(self.hub, "status", "--porcelain"), "")  # the generated .claude files are excluded
        self.at("pack", "a", TASK); self.at("start-pack", "a")

        self.assertEqual(self.at("watch", "once", "--no-tick").stdout.split(), ["started", TASK])
        worker = st.worker_for("p", task=TASK)
        wt = self.tmp / "hub-tst-009"
        SESSION = worker["session"]
        self.assertEqual((worker["state"], worker["cwd"]), ("running", str(wt)))
        first = next(c for c in self.claude_calls() if c["argv"][0] == "--bg")
        self.assertNotIn("--session-id", first["argv"])  # claude --bg ignores it and picks its own id
        self.assertEqual((self.tmp / "sid").read_text(), SESSION)
        self.assertEqual(first["env"]["AGENTS_SUP_TASK"], TASK); self.assertEqual(first["env"]["AGENTS_SUPERVISOR"], "p")
        self.assertEqual(Path(first["cwd"]).resolve(), wt)

        worker_env = {"AGENTS_SUPERVISOR": "p", "AGENTS_SUP_TASK": TASK, "CLAUDE_CODE_SESSION_ID": SESSION}
        out = self.at("ask", "Which db?", "--option", "pg", "--option", "sqlite", "--recommend", "pg", env=worker_env).stdout
        self.assertTrue(out.startswith("Q1\n") and out.endswith("WAITING supervisor: Q1\n"), out)
        status = self.at("status").stdout
        self.assertIn("OPEN QUESTIONS (1)", status); self.assertIn("Q1 TST-009 BLOCKING: Which db?", status)
        self.assertEqual(self.at("watch", "once", "--no-tick").stdout.split(), [])  # nothing to wake yet

        self.at("answer", "Q1", "sqlite")
        self.assertEqual(st.worker_for("p", task=TASK)["state"], "stopped")
        self.assertEqual(self.at("watch", "once", "--no-tick").stdout.split(), ["restarted", TASK])
        verbs = [c["argv"][0] for c in self.claude_calls() if c["argv"][0] in ("stop", "--bg")]
        self.assertEqual(verbs[-2:], ["stop", "--bg"]); self.assertIn("--resume", self.claude_calls()[-1]["argv"])
        self.assertEqual(st.worker_for("p", task=TASK)["state"], "running")
        self.assertIn("sqlite", self.at("inbox", env=worker_env).stdout)

        # the worker closes the task out on its branch; the Stop hook (sup_event) marks the row done
        (wt / "docs/tasks_manager/_todos_archived").mkdir(parents=True)
        git(wt, "mv", f"docs/tasks_manager/_todos/{TASK}-F_x.md", f"docs/tasks_manager/_todos_archived/{TASK}-F_x.md")
        done = wt / f"docs/tasks_manager/_todos_archived/{TASK}-F_x.md"; done.write_text(done.read_text().replace("- [ ]", "- [x]"))
        (wt / "src").mkdir(); (wt / "src/a.py").write_text("x = 1\n")
        git(wt, "add", "-A"); git(wt, "commit", "-q", "-m", f"{TASK} work"); git(wt, "commit", "-q", "--allow-empty", "-m", f"{TASK} closeout")
        with st.locked("p"):
            st.set_worker("p", SESSION, state="done")
        before = int(git(self.hub, "rev-list", "--count", "main"))
        landing = self.at("watch", "once").stdout.split()  # this pass may tick: the fake `claude -p` ends with TICK done
        self.assertEqual(landing[:2], ["landed", TASK]); self.assertEqual(landing[2:], ["tick"])
        self.assertEqual(int(git(self.hub, "rev-list", "--count", "main")), before + 1)
        self.assertTrue((self.hub / "src/a.py").exists()); self.assertFalse(wt.exists())
        self.assertIn("landed", [e["kind"] for e in st.events_since("p", 0)])
        self.assertEqual(st.cursor("p"), st.events_since("p", 0)[-1]["id"])  # the tick handled everything
        tick = [c for c in self.claude_calls() if "-p" in c["argv"]][0]
        self.assertEqual(tick["argv"][tick["argv"].index("--agent") + 1], "p-supervisor")
        self.assertEqual(Path(tick["cwd"]).resolve(), (st.profile_dir("p") / "conf").resolve())  # never the hub

        self.assertEqual(self.at("done", "a").stdout.strip(), "done: a")
        self.assertEqual(json.loads(self.at("measure", "--json").stdout)["tasks_landed"], 1)

    def close_out(self, task, wt):
        (wt / "docs/tasks_manager/_todos_archived").mkdir(parents=True, exist_ok=True)
        git(wt, "mv", f"docs/tasks_manager/_todos/{task}-F_x.md", f"docs/tasks_manager/_todos_archived/{task}-F_x.md")
        f = wt / f"docs/tasks_manager/_todos_archived/{task}-F_x.md"; f.write_text(f.read_text().replace("- [ ]", "- [x]")); git(wt, "add", "-A")
        git(wt, "commit", "-q", "-m", f"{task} closeout")

    def maintenance_queue(self):
        """Return the owner's accepted identities; pack contents and ledger rows are a superset."""
        from test_sup_workers import FAKE_CLAUDE as multi_session_cli
        (self.tmp / "claude").write_text(multi_session_cli)
        guide, catalog = "docs/guides/quick-start.md", "locales/fr.json"
        todo = "docs/tasks_manager/_todos"
        other = self.tmp / "other-hub"
        git(self.hub, "clone", "-q", "--local", str(self.hub), str(other))
        accepted = []
        self.env.update(CLAUDE_CONFIG_DIR=str(self.tmp / "claude-config"),
                        XDG_STATE_HOME=str(self.tmp / "xdg-state"), CODEX_HOME=str(self.tmp / "codex-state"),
                        AGENTS_NOTIFY_CMD="true", TZ="UTC")
        for profile, owner, hub, tasks in (
            ("p", "editor", self.hub, ["DOC-001", "DOC-002", "LOC-003", "DOC-004", "LOC-006"]),
            ("other", "other-editor", other, ["DOC-005", "LOC-003"]),
        ):
            git(hub, "config", "user.name", "Editor")
            git(hub, "config", "user.email", "editor@example.invalid")
            (hub / todo / f"{TASK}-F_x.md").unlink()
            for name, content in ((guide, "# Quick guide\n"), (catalog, '{"save":"Enregistrer"}\n')):
                (hub / name).parent.mkdir(parents=True, exist_ok=True)
                (hub / name).write_text(content)
            for task in tasks:
                translation = task.startswith("LOC")
                path = catalog if translation else guide
                kind = "translation" if translation else "documentation"
                rows = f"| Maintenance scope | {kind} |\n| Repos | . |\n"
                if task == "DOC-004":
                    rows += "| Blocked by | DOC-002 |\n"
                spec = TASK_FILE.replace(TASK, task).replace("\n\n## Ready", "\n" + rows + "\n## Ready")
                spec = spec.replace("src/a.py", path).replace("python3 -m unittest", f"test -s {path}")
                spec = spec.replace("restart the dev server", "edit the specified guide or catalog")
                spec = spec.replace("Owner only: push", "Owner only: published wording")
                (hub / todo / f"{task}-F_x.md").write_text(spec)
                if task == "LOC-006" or (profile == "other" and task == "LOC-003"):
                    continue
                accepted.append(dict(profile=profile, owner=owner, checkout=str(hub), task=task))
            git(hub, "add", "-A")
            git(hub, "commit", "-qm", "Prepare guide and catalog tasks")
            self.at("init", "--hub", str(hub), "--from", str(self.tmp / "profile.json"), profile=profile)
            # The accepted set models an owner who answers the questions: say so, or the tasks of an open pack read
            # `decide` and a plain owner question is refused.
            subprocess.run([sys.executable, str(LIB / "at.py"), "grant", "level", "strict", "profile", profile], cwd=hub,
                           env=self.env, check=True, capture_output=True, timeout=60)

        for pack, tasks in (("wording", ["DOC-001"]), ("guide", ["DOC-002", "DOC-004"]),
                            ("catalog", ["LOC-003"])):
            self.at("pack", pack, *tasks)
            self.at("start-pack", pack)
        self.at("pack", "unaccepted", "LOC-006")
        self.at("pack", "external", "DOC-005", "LOC-003", profile="other")
        self.at("start-pack", "external", profile="other")

        self.at("start-worker", "DOC-001")
        a = st.worker_for("p", task="DOC-001")
        self.at("ask", "Choose published wording", "--option", "Guide", "--option", "Manual",
                env={"AGENTS_SUP_TASK": a["task"], "CLAUDE_CODE_SESSION_ID": a["session"]})
        self.at("escalate", "Choose published wording", "--task", a["task"], "--q", "Q1", "--blocking")
        self.at("start-worker", "DOC-002")
        b = st.worker_for("p", task="DOC-002")
        self.assertEqual(len(st.live_workers("p")), 2)
        wt = Path(b["cwd"])
        (wt / guide).write_text("# Quick guide\n\nSave the catalog.\n")
        self.close_out(b["task"], wt)
        self.worker_done(b)
        return accepted

    def worker_done(self, worker):
        subprocess.run([sys.executable, str(LIB / "sup_event.py"), "done", "--session", worker["session"]],
                       cwd=self.work, env={**self.env, "AGENTS_SUPERVISOR": "p"}, check=True,
                       capture_output=True, timeout=10)

    def maintenance_watch(self, pass_number):
        # Freeze the watcher's wall clock at 30-second intervals. Keep subprocess timeouts real.
        driver = """import sys, time
sys.path.insert(0, sys.argv.pop(1))
import at, sup_state
epoch = int(sys.argv.pop(1))
time.time = lambda: epoch
sup_state.now = lambda: time.strftime("%Y-%m-%dT%H:%M:%S%z", time.gmtime(epoch))
sys.exit(at.main(sys.argv[1:]))
"""
        result = subprocess.run([sys.executable, "-c", driver, str(LIB), str(1796256000 + 30 * pass_number),
                                 "sup", "watch", "once", "--no-tick", "--profile", "p"], cwd=self.work,
                                env=self.env, capture_output=True, text=True, timeout=30, check=True)
        return result.stdout.splitlines()

    def test_maintenance_return_and_next_watcher_pass(self):
        accepted = self.maintenance_queue()
        a, b, c, d, e = (row["task"] for row in accepted)
        self.assertEqual((a, b, c, d, e), ("DOC-001", "DOC-002", "LOC-003", "DOC-004", "DOC-005"))
        self.assertEqual(st.read_pack("other", "external")["tasks"], [e, c])
        self.assertEqual(st.read_pack("p", "unaccepted")["tasks"], ["LOC-006"])

        self.assertEqual(len(st.live_workers("p")), 1)
        self.assertFalse(st.landed("p", b, self.hub))
        guide_blob = ["git", "-C", str(self.hub), "show", "refs/heads/main:docs/guides/quick-start.md"]
        self.assertEqual(subprocess.check_output(guide_blob), b"# Quick guide\n")
        self.assertEqual(self.maintenance_watch(1), [f"started {c}", f"landed {b}"])
        self.assertEqual(subprocess.check_output(guide_blob), b"# Quick guide\n\nSave the catalog.\n")
        self.assertTrue(st.landed("p", b, self.hub))
        self.assertEqual(len(st.live_workers("p")), 2)
        self.assertIsNone(st.worker_for("p", task=d))
        self.assertEqual(self.maintenance_watch(2), [])  # D is unblocked but both slots are occupied
        worker = st.worker_for("p", task=c)
        self.close_out(c, Path(worker["cwd"]))
        self.worker_done(worker)
        self.assertEqual(self.maintenance_watch(3), [f"started {d}", f"landed {c}"])
        self.assertEqual(self.maintenance_watch(4), [])
        calls = self.claude_calls()
        starts = [call["task"] for call in calls if call["argv"][0] == "--bg"]
        self.assertEqual(starts, [a, b, c, d])
        self.assertFalse(any("-p" in call["argv"] for call in calls))
        self.assertEqual([(q["id"], q["task"], q["for_owner"]) for q in st.queue("p")], [("Q1", a, True)])
        self.assertEqual(st.workers("other"), [])

    def test_maintenance_dependency_waits_one_pass_with_a_free_slot(self):
        accepted = self.maintenance_queue()
        b, c, d = (row["task"] for row in accepted[1:4])
        self.at("cap", "3")  # spare capacity isolates starts-before-landing from the cap case
        self.assertEqual(self.maintenance_watch(1), [f"started {c}", f"landed {b}"])
        self.assertEqual(len(st.live_workers("p")), 2)
        self.assertTrue(st.landed("p", b, self.hub))
        self.assertIsNone(st.worker_for("p", task=d))
        self.assertEqual(self.maintenance_watch(2), [f"started {d}"])
        self.assertEqual([q["id"] for q in st.queue("p")], ["Q1"])

    def test_maintenance_native_worker_return(self):
        accepted = self.maintenance_queue()
        b, c = accepted[1]["task"], accepted[2]["task"]
        # The owner launcher can describe its chosen transport without executing it.
        description = json.loads(self.at("chat", "--print-command").stdout)
        self.assertEqual(description["argv"][0], self.env["AGENTS_CLAUDE_BIN"])
        self.assertEqual(description["env"]["AGENTS_SUPERVISOR"], "p")
        # Replay the installed Codex role hook while the supervisor remains idle.
        hooks = json.loads((LIB.parent / "hooks/hooks.codex.json").read_text())["hooks"]["SubagentStop"]
        role_hook, = [h["command"] for entry in hooks if entry["matcher"] in ("*", "implementer")
                      for h in entry["hooks"]]
        wt = Path(st.worker_for("p", task=b)["cwd"])
        report = f"docs/tasks_manager/_runs/{b}/report.md"
        (wt / report).parent.mkdir(parents=True)
        reply = f"## Status: DONE\n## Summary: Updated guide.\nReport: {report}"
        payload = dict(hook_event_name="SubagentStop", cwd=str(wt), agent_type="implementer",
                       last_assistant_message=reply)
        count = len(self.claude_calls())
        hook = subprocess.run(["bash", "-c", role_hook], input=json.dumps(payload), cwd=wt, text=True,
                              capture_output=True, check=True, timeout=10,
                              env={**self.env, "PLUGIN_ROOT": str(LIB.parent)})
        self.assertEqual((hook.stdout.strip(), (wt / report).read_text()), ("{}", reply))
        self.assertEqual(len(self.claude_calls()), count)
        self.assertIsNone(st.worker_for("p", task=c))

        # One valid owner-only footer can end a parent turn with its other armed tasks open.
        session = "fixture-editor"
        env = {**self.env, "CODEX_SESSION_ID": session, "PLUGIN_ROOT": str(LIB.parent),
               "AGENTS_RUN_GUARD_DIR": str(self.tmp / "guard")}
        owned = [r["task"] for r in accepted if r["owner"] == "editor"]
        subprocess.run([sys.executable, str(LIB / "at.py"), "run-guard", "arm", *owned],
                       cwd=self.hub, env=env, capture_output=True, check=True, timeout=10)
        hooks = json.loads((LIB.parent / "hooks/hooks.codex.json").read_text())["hooks"]["Stop"]
        command, = [h["command"] for entry in hooks for h in entry["hooks"] if "run-guard.sh" in h["command"]]
        stop = dict(hook_event_name="Stop", session_id=session, cwd=str(self.hub),
                    last_assistant_message="DOC-001 needs wording.\nRun: BLOCKED owner-only: published wording | reply: ok")
        result = subprocess.run(["bash", "-c", command], input=json.dumps(stop), cwd=self.hub, env=env,
                                text=True, capture_output=True, check=True, timeout=15)
        self.assertEqual(result.stdout.strip(), "{}")
        self.assertIn("kind=BLOCKED", (self.tmp / "guard" / f"{session}.status").read_text().splitlines())
        self.assertIsNone(st.worker_for("p", task=c))
        self.assertEqual(len(self.claude_calls()), count)

    def test_a_pack_with_a_sibling_repo_runs_two_tasks_in_order_and_done_names_the_branch(self):
        T1, T2 = "TST-009", "TST-010"
        sib = self.tmp / "sib"; sib.mkdir()
        git(sib, "init", "-q", "-b", "dev"); git(sib, "config", "user.name", "T"); git(sib, "config", "user.email", "t@example.invalid")
        git(sib, "commit", "-q", "--allow-empty", "-m", "sib base")
        (self.hub / ".config").mkdir(); (self.hub / ".local").mkdir(); (self.hub / ".gitignore").write_text(".local/\n")
        (self.hub / ".config/repos.project.md").write_text("| Repo | Required | Role | Default branch | Integration branch | Work mode |\n|---|---|---|---|---|---|\n"
                                                           "| hub | yes | x | main | main | d |\n| sib | no | x | dev | dev | d |\n")
        (self.hub / ".local/repos.map").write_text(f"hub: {self.hub}\nsib: {sib}\n")
        todo = self.hub / "docs/tasks_manager/_todos"
        for t in (T1, T2):
            (todo / f"{t}-F_x.md").write_text(TASK_FILE.replace(TASK, t).replace("| Task ID |", "| Repos | `sib` |\n| Task ID |"))
        git(self.hub, "add", "-A"); git(self.hub, "commit", "-q", "-m", "tasks and registry")
        self.at("init", "--hub", str(self.hub), "--from", str(self.tmp / "profile.json"))
        self.at("pack", "a", T1, T2, "--branch", "sib=feat/x"); self.at("start-pack", "a")
        pw, tip0 = self.tmp / "sib-a", git(sib, "rev-parse", "dev")
        self.assertEqual(st.read_pack("p", "a")["tips"], {"sib": tip0})
        tips, hub_commits = [tip0], int(git(self.hub, "rev-list", "--count", "main"))
        for n, t in enumerate((T1, T2), 1):
            self.assertEqual(self.at("watch", "once", "--no-tick").stdout.split(), ["started", t])
            wt = self.tmp / f"hub-{t.lower()}"
            self.assertIn(f"sib: {pw}", (wt / ".local/repos.map").read_text())
            self.assertEqual(git(pw, "rev-list", "--count", f"{tip0}..HEAD"), str(n - 1))  # the second task starts on the first one's commit
            (pw / f"p{n}.py").write_text("x\n"); git(pw, "add", "-A"); git(pw, "commit", "-q", "-m", f"{t} phase 1")
            self.close_out(t, wt)
            with st.locked("p"):
                st.set_worker("p", st.worker_for("p", task=t)["session"], state="done")
            if n == 2:  # a dirty pack worktree refuses the landing; an ignored file under .local is kept
                (wt / ".local/notes.txt").write_text("n\n"); (pw / "half.py").write_text("x")
                p = self.at("land", t, ok=False); self.assertEqual(p.returncode, 3); self.assertIn("uncommitted changes", p.stderr)
                (pw / "half.py").unlink()
            self.assertEqual(self.at("watch", "once", "--no-tick").stdout.split(), ["landed", t])
            tips.append(git(pw, "rev-parse", "HEAD"))
            self.assertIn(f"sib feat/x {tips[-2]}..{tips[-1]}", git(self.hub, "log", "-1", "--format=%B"))
            self.assertEqual(st.read_pack("p", "a")["tips"], {"sib": tips[-1]})
        self.assertEqual(int(git(self.hub, "rev-list", "--count", "main")), hub_commits + 2)
        self.assertEqual((self.tmp / "sup/_host/kept" / T2 / ".local/notes.txt").read_text(), "n\n")
        self.assertFalse((self.tmp / "sup/_host/kept" / T2 / ".local/repos.map").exists())
        done = self.at("done", "a").stdout
        self.assertIn("sib: feat/x, 2 commit(s) over dev, ready for PR", done); self.assertTrue(done.endswith("done: a\n"))
        (pw / "late.py").write_text("x"); git(pw, "add", "-A"); git(pw, "commit", "-q", "-m", "late")
        late = self.at("done", "a", ok=False); self.assertEqual(late.returncode, 3); self.assertIn("1 commit(s) above the landed tip", late.stdout); self.assertIn("at sup accept-tip a sib", late.stdout)

    def test_every_chat_only_command_is_refused_in_a_claude_session_without_a_token(self):
        self.at("init", "--hub", str(self.hub), "--from", str(self.tmp / "profile.json"))
        args = {"instruct": ["x"], "drop-instruction": ["1"], "start-pack": ["b"], "pause-pack": ["b"], "close-pack": ["b"],
                "order": ["b", TASK], "cap": ["2"], "accept-tip": ["b", "sib"], "watch start": [], "watch stop": [], "init": ["--force"],
                "delegate": ["t", "x"], "stop-topic": ["t"]}
        self.assertEqual(sorted(args), sorted(set(sup_guard.CHAT_COMMANDS) - {"pack"}))  # pack: any session but a worker
        session = {"CLAUDE_CODE_SESSION_ID": "worker-0001"}
        for cmd, rest in args.items():
            p = self.at(*cmd.split(), *rest, env=session, ok=False)
            self.assertEqual((cmd, p.returncode), (cmd, 3), p.stderr); self.assertIn("only the owner's chat", p.stderr)
        st.set_worker("p", "worker-0001", task=TASK, state="running", mode="bg")  # a worker that `start-worker` registered
        self.at("ask", "Q?", env={**session, "AGENTS_SUP_TASK": TASK})  # the worker side stays open
        p = self.at("answer", "Q1", "x", "--owner", env=session, ok=False); self.assertEqual(p.returncode, 3)
        p = self.at("answer", "Q1", "x", env=session, ok=False); self.assertEqual(p.returncode, 3)  # a registered worker may not answer
        self.assertEqual(self.at("answer", "Q1", "x").returncode, 0)  # the supervisor's tick (no worker row) may

    def test_a_topic_session_may_run_no_owner_supervisor_or_worker_command(self):
        self.at("init", "--hub", str(self.hub), "--from", str(self.tmp / "profile.json"))
        st.set_worker("p", "worker-0001", task=TASK, state="running", mode="bg")
        self.at("ask", "Q?", env={"CLAUDE_CODE_SESSION_ID": "worker-0001", "AGENTS_SUP_TASK": TASK})
        before = (self.tmp / "sup/p/queue.json").read_text()
        topic = {"AGENTS_SUP_TOPIC": "t"}  # even without a session id, where a plain shell would pass as the owner
        for argv in (["land", TASK], ["grant", TASK, "lab"], ["deny", TASK, "lab", "no"], ["answer", "Q1", "x"], ["pack", "b", TASK],
                     ["ask", "Q?", "--task", TASK], ["init", "--force"], ["watch", "start"], ["watch", "status"],
                     ["topics"], ["delegate", "t", "x"]):  # status stays open: read-only, as for a worker
            p = self.at(*argv, env=topic, ok=False)
            self.assertEqual((argv, p.returncode), (argv, 3), p.stdout + p.stderr)
            self.assertNotIn("Traceback", p.stderr)
        self.assertEqual((self.tmp / "sup/p/queue.json").read_text(), before)
        self.assertIsNone(st.read_pack("p", "b"))

    def test_every_guard_rule_for_at_sup_names_a_command_that_exists(self):
        import argparse, sup
        top = argparse.ArgumentParser(); sup.add_parser(top.add_subparsers())
        sup_parser = next(a for a in top._actions if isinstance(a, argparse._SubParsersAction)).choices["sup"]
        cmds = next(a for a in sup_parser._actions if isinstance(a, argparse._SubParsersAction)).choices
        for rule in sup_guard.DEFAULT_MAIN:
            if rule["argv"][:2] == ["at", "sup"]:
                self.assertIn(rule["argv"][2], cmds, rule)
                for flag in rule["flags"]:
                    self.assertIn(flag, cmds[rule["argv"][2]]._option_string_actions if rule["argv"][2] != "watch" else
                                  next(a for a in cmds["watch"]._actions if isinstance(a, argparse._SubParsersAction)).choices[
                                      rule["argv"][3]]._option_string_actions, rule)
        for gone in ("init", "tick", "chat", "ask", "need", "release"):
            self.assertFalse([r for r in sup_guard.DEFAULT_MAIN if r["argv"][:3] == ["at", "sup", gone]], gone)
        self.assertFalse([r for r in sup_guard.DEFAULT_MAIN if r["argv"][:4] == ["at", "sup", "watch", "once"]])


if __name__ == "__main__":
    unittest.main()
