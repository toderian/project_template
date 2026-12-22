#!/usr/bin/env python3
"""Tests for plugins/agents-core/lib/sup_ask.py: ask, need, answer, grant, queue, inbox and the chat-only guard."""
import contextlib, io, json, os, signal, sys, tempfile, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "plugins/agents-core/lib"))
import grants
import lease
import sup_ask
import sup_state as st

NO_OWNER = grants.NO_OWNER_ENV

P = "p"


WORKER_CMDS = ("ask", "need", "release", "inbox")
WS = "worker-sess-1"
CS = "chat-sess-0001"


class Ask(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.old = dict(os.environ); self.addCleanup(lambda: (os.environ.clear(), os.environ.update(self.old)))
        os.environ.update(AGENTS_SUP_DIR=self.tmp.name + "/sup", AGENTS_LEASE_DIR=self.tmp.name + "/lease", CLAUDE_PID=str(os.getpid()))
        for k in ("AGENTS_SUPERVISOR", "AGENTS_SUP_CHAT_TOKEN", "AGENTS_SUP_TASK", "CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID"):
            os.environ.pop(k, None)
        st.set_worker(P, WS, task="TASK-1")

    def at(self, *argv, env=None, worker=None):
        """Worker commands run as the worker session; the others as a plain shell, unless `env` says otherwise."""
        worker = argv[0] in WORKER_CMDS if worker is None else worker
        if worker:
            os.environ.update(AGENTS_SUP_TASK="TASK-1", CLAUDE_CODE_SESSION_ID=WS)
        else:
            os.environ.pop("AGENTS_SUP_TASK", None); os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
        os.environ.update(env or {})
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = sup_ask.main([*argv, "--profile", P])
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def chat_token(self):
        d = Path(self.tmp.name) / "sup" / "_tokens"; d.mkdir(parents=True, exist_ok=True); d.chmod(0o700)
        f = d / "a1b2c3d4e5f60718"; f.write_text(json.dumps({"session_id": CS, "expires": time.time() + 60})); f.chmod(0o600)
        return {"AGENTS_SUP_CHAT_TOKEN": "a1b2c3d4e5f60718", "CLAUDE_CODE_SESSION_ID": CS}

    def test_ask_queues_emits_waits_and_prints_the_last_line(self):
        code, out, _ = self.at("ask", "Which db?", "--option", "pg", "--option", "sqlite", "--recommend", "pg")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], "Q1"); self.assertEqual(out.splitlines()[-1], "WAITING supervisor: Q1")
        self.assertIn("at sup inbox", out)
        q = st.queue(P)[0]
        self.assertEqual((q["task"], q["options"], q["recommendation"]), ("TASK-1", ["pg", "sqlite"], "pg"))
        ev = st.events_since(P, 0)[0]
        self.assertEqual((ev["kind"], ev["q"], ev["session"]), ("ask", "Q1", WS))
        w = st.worker_for(P, task="TASK-1")
        self.assertEqual((w["state"], w["waiting_for"]), ("waiting", "Q1"))
        code, out, _ = self.at("ask", "Fyi?", "--no-block")
        self.assertFalse(any(ln.startswith("WAITING") for ln in out.splitlines()), out)  # no stop line of its own
        self.assertIn("keep working", out); self.assertIn("Never poll the inbox", out); self.assertIn("`WAITING supervisor: Q2`", out)
        self.assertEqual(st.worker_for(P, task="TASK-1")["waiting_for"], "Q1")

    def test_a_worker_asks_for_its_own_task_even_with_a_stale_env_task(self):
        st.set_worker(P, "other-0002", task="TASK-2")
        code, _, err = self.at("ask", "Which db?", env={"AGENTS_SUP_TASK": "TASK-2"})  # a bg-spare env of another launch
        self.assertEqual(code, 0, err)
        self.assertEqual(st.queue(P)[-1]["task"], "TASK-1")
        self.assertEqual((st.worker_for(P, task="TASK-1")["state"], st.worker_for(P, task="TASK-2")["state"]), ("waiting", "running"))  # TASK-2 untouched

    def test_ask_and_need_never_create_a_row(self):
        for argv in (("ask", "q?"), ("need", "lab", "--minutes", "5")):
            code, _, err = self.at(*argv, env={"CLAUDE_CODE_SESSION_ID": "stranger-sess-9", "AGENTS_SUP_TASK": "TASK-5"})
            self.assertEqual(code, 3, err)
        self.assertEqual([w["task"] for w in st.workers(P)], ["TASK-1"]); self.assertEqual(st.queue(P), [])
        # a session that is not registered still reaches its task's row
        self.assertEqual(self.at("ask", "q?", env={"CLAUDE_CODE_SESSION_ID": "stranger-sess-9"})[0], 0)
        self.assertEqual(len(st.workers(P)), 1)

    def test_need_takes_a_free_auto_lease_and_waits_otherwise(self):
        code, out, _ = self.at("need", "full-suite", "--minutes", "20")
        self.assertEqual(code, 0); self.assertIn("granted: full-suite for 20 minutes", out); self.assertIn("at sup release full-suite", out)
        self.assertEqual(lease.read(lease.lease_dir(), "full-suite")[0]["task"], "TASK-1")
        self.assertEqual(st.events_since(P, 0)[-1]["kind"], "granted")
        self.assertIn("granted", self.at("need", "full-suite", "--minutes", "20")[1])  # a renewal by the holder
        self.assertEqual(self.at("release", "full-suite")[0], 0)
        self.assertIsNone(lease.read(lease.lease_dir(), "full-suite")[0])
        self.assertEqual(st.events_since(P, 0)[-1]["kind"], "released")
        n = len(st.events_since(P, 0))
        self.assertIn("not held", self.at("release", "full-suite")[1]); self.assertEqual(len(st.events_since(P, 0)), n)
        code, out, _ = self.at("need", "lab", "--minutes", "5", "--reason", "scan")
        self.assertEqual(out.splitlines()[-1], "WAITING supervisor: lab")
        self.assertEqual(st.events_since(P, 0)[-1]["kind"], "need")
        self.assertEqual(st.worker_for(P, task="TASK-1")["waiting_for"], "lab")
        st.set_worker(P, WS, state="running", waiting_for=None)
        with lease.locked() as d:  # held by another session
            lease.write(d, "full-suite", {**lease.me(True), "session": "other-sess-0001", "task": "TASK-9", "start": time.time(), "ttl": 10, "restore": False})
        self.assertEqual(self.at("need", "full-suite", "--minutes", "5")[1].splitlines()[-1], "WAITING supervisor: full-suite")

    def test_need_needs_sane_minutes(self):
        self.assertEqual(self.at("need", "lab")[0], 2)
        for m in ("0", "-5", "abc", "999999999999"):
            self.assertEqual(self.at("need", "full-suite", "--minutes", m)[0], 2, m)
        self.assertEqual(st.events_since(P, 0), []); self.assertIsNone(lease.read(lease.lease_dir(), "full-suite")[0])

    def test_names_are_validated(self):
        for argv in (("need", "../sup/p/queue", "--minutes", "5"), ("release", "../sup/p/queue"), ("release", "A b"),
                     ("grant", "TASK-1", "../x"), ("deny", "TASK-1", "../x", "no"), ("answer", "../Q1", "x"), ("answer", "Q1x", "x"),
                     ("ask", "  "), ("answer", "Q1", " "), ("grant", "../RM", "lab")):
            self.assertEqual(self.at(*argv)[0], 2, argv)
        self.assertTrue((st.root() / P).is_dir())

    def test_grant_lets_the_next_need_through_once(self):
        self.assertEqual(self.at("grant", "TASK-1", "lab")[0], 3)  # nobody waits for it
        self.assertEqual(st.config(P).get("grants"), None)
        self.at("need", "lab", "--minutes", "7")
        code, out, _ = self.at("grant", "TASK-1", "lab")
        self.assertEqual(code, 0)
        self.assertEqual(st.worker_for(P, task="TASK-1")["state"], "stopped")
        self.assertIn('at sup need lab --minutes 7', st.inbox(P, "TASK-1")[0]["text"])
        self.assertEqual(st.config(P)["grants"], {"TASK-1": ["lab"]})
        self.assertIn("granted: lab for 7 minutes", self.at("need", "lab", "--minutes", "7")[1])
        self.assertNotIn("TASK-1", st.config(P)["grants"])
        lease.release("lab", own_pid=False)
        self.assertEqual(self.at("need", "lab", "--minutes", "7")[1].splitlines()[-1], "WAITING supervisor: lab")
        self.at("deny", "TASK-1", "lab", "not now")
        self.assertEqual(st.events_since(P, 0)[-1]["kind"], "denied")
        self.assertIn("not now", st.inbox(P, "TASK-1")[-1]["text"])

    def test_deny_withdraws_an_earlier_grant(self):
        self.at("need", "lab", "--minutes", "7"); self.at("grant", "TASK-1", "lab")
        self.at("deny", "TASK-1", "lab", "changed my mind")
        self.assertEqual(st.config(P).get("grants"), {})
        st.set_worker(P, WS, state="running", waiting_for=None)
        self.assertEqual(self.at("need", "lab", "--minutes", "7")[1].splitlines()[-1], "WAITING supervisor: lab")

    def test_answer_is_first_wins_lands_in_the_inbox_and_wakes_the_worker(self):
        self.at("ask", "Which db?")
        code, out, _ = self.at("answer", "Q1", "pg")
        self.assertEqual(code, 0)
        e = st.inbox(P, "TASK-1")[0]
        self.assertEqual((e["by"], e["q"], e["text"]), ("sup", "Q1", "pg"))
        w = st.worker_for(P, task="TASK-1"); self.assertEqual((w["state"], w["waiting_for"]), ("stopped", None))
        self.assertEqual(st.events_since(P, 0)[-1]["by"], "sup")
        self.assertEqual(self.at("answer", "Q1", "sqlite", env=self.chat_token())[0], 3)
        self.assertEqual(self.at("answer", "Q1", "pg")[0], 3)
        self.assertEqual(len(st.inbox(P, "TASK-1")), 1)
        self.assertEqual(self.at("answer", "Q9", "x")[0], 3)

    def test_the_owner_overrides_an_answer_the_supervisor_gave(self):
        self.at("ask", "Which db?")
        self.assertEqual(self.at("answer", "Q1", "stay parked")[0], 0)
        st.set_worker(P, WS, state="waiting", waiting_for="Q1")
        code, out, _ = self.at("answer", "Q1", "use pg", "--owner", env=self.chat_token())
        self.assertEqual(code, 0, out); self.assertIn("by owner (replaces the answer by sup)", out)
        q = st.queue(P, open_only=False)[0]
        self.assertEqual((q["answer"], q["by"], q["overridden"]), ("use pg", "owner", "stay parked"))
        self.assertEqual([(i["by"], i["text"]) for i in st.inbox(P, "TASK-1")][-1],
                         ("owner", "Owner ruling, replaces the earlier answer to Q1: use pg"))
        self.assertEqual(st.worker_for(P, task="TASK-1")["state"], "stopped")  # woken
        self.assertTrue(st.events_since(P, 0)[-1].get("override"))
        # the owner's own answer stands: a second owner text is refused like any second answer
        self.assertEqual(self.at("answer", "Q1", "use sqlite", "--owner", env=self.chat_token())[0], 3)

    def test_a_kill_between_inbox_and_close_is_finished_by_a_rerun(self):
        self.at("ask", "Which db?")
        st.inbox_add(P, "TASK-1", "pg", by="sup", q="Q1")  # the state a kill after the inbox write leaves
        code, out, _ = self.at("answer", "Q1", "sqlite")
        self.assertEqual(code, 0, out)
        self.assertEqual(st.queue(P, open_only=False)[0]["answer"], "pg")  # the first text wins
        self.assertEqual(len(st.inbox(P, "TASK-1")), 1)
        self.assertEqual(st.events_since(P, 0)[-1]["kind"], "answered")
        self.assertEqual(self.at("answer", "Q1", "pg")[0], 3)  # complete now
        # killed after the close, before the event
        self.at("ask", "Other?"); st.inbox_add(P, "TASK-1", "x", by="sup", q="Q2"); st.queue_close(P, "Q2", "x", "sup")
        self.assertEqual(self.at("answer", "Q2", "x")[0], 0); self.assertEqual(st.events_since(P, 0)[-1]["q"], "Q2")

    def test_a_worker_may_not_run_supervisor_side_commands(self):
        self.at("ask", "Which db?"); self.at("need", "lab", "--minutes", "5")
        for argv in (("answer", "Q1", "yes push"), ("grant", "TASK-1", "lab"), ("deny", "TASK-1", "lab", "x"), ("escalate", "x")):
            self.assertEqual(self.at(*argv, worker=True)[0], 3, argv)  # AGENTS_SUP_TASK is set
            # the same worker without the variable: its session is registered
            self.assertEqual(self.at(*argv, env={"CLAUDE_CODE_SESSION_ID": WS})[0], 3, argv)
        self.assertEqual(self.at("instruct", "x", worker=True)[0], 3)
        self.assertEqual(len(st.queue(P)), 1); self.assertEqual(st.inbox(P, "TASK-1"), []); self.assertIsNone(st.config(P).get("grants"))
        self.assertEqual(self.at("answer", "Q1", "pg")[0], 0)  # the supervisor

    def test_a_shell_with_agents_supervisor_is_told_what_to_do(self):
        code, _, err = self.at("answer", "Q1", "pg", "--owner", env={"AGENTS_SUPERVISOR": P}, worker=False)
        self.assertEqual(code, 3); self.assertIn("unset AGENTS_SUPERVISOR", err); self.assertIn(sup_ask.REFUSED, err)

    def test_chat_only_commands_need_the_token(self):
        self.at("ask", "Which db?")
        code, _, err = self.at("answer", "Q1", "pg", "--owner", env={"CLAUDE_CODE_SESSION_ID": CS})
        self.assertEqual((code, err), (3, sup_ask.REFUSED + "\n")); self.assertEqual(len(st.queue(P)), 1)
        code, _, err = self.at("instruct", "be brief", env={"CLAUDE_CODE_SESSION_ID": CS})
        self.assertEqual(code, 3); self.assertEqual(st.instructions(P), "")
        self.assertEqual(self.at("instruct", "be brief", env={"CLAUDE_CODE_SESSION_ID": CS, "AGENTS_SUP_CHAT_TOKEN": "0123456789abcdef"})[0], 3)
        env = self.chat_token()
        self.assertEqual(self.at("answer", "Q1", "pg", "--owner", env=env)[0], 0)
        self.assertEqual(st.inbox(P, "TASK-1")[0]["by"], "owner")
        code, out, _ = self.at("instruct", "take full responsibility", env=env)
        self.assertEqual(code, 0)
        self.assertIn("Profile decision level: strict", out)
        self.assertIn("take full responsibility", self.at("instructions")[1])
        self.assertEqual(len(Path(st.root() / P / "touch.log").read_text().splitlines()), 2)
        (Path(self.tmp.name) / "sup" / "_tokens" / "a1b2c3d4e5f60718").chmod(0o644)
        self.assertEqual(self.at("instruct", "x", env=env)[0], 3)
        self.assertEqual(self.at("instruct", "from the shell")[0], 0)  # a plain shell: the owner
        # no session id but a supervised environment: a worker that removed it, not the owner
        self.assertEqual(self.at("instruct", "forged", env={"AGENTS_SUPERVISOR": P})[0], 3)
        listed = self.at("instructions")[1].splitlines()
        self.assertTrue(listed[0].startswith("1. ") and "take full responsibility" in listed[0], listed)
        self.assertEqual(self.at("drop-instruction", "1", env={"AGENTS_SUPERVISOR": P})[0], 3)  # not the owner
        os.environ.pop("AGENTS_SUPERVISOR", None)
        code, out, _ = self.at("drop-instruction", "1")  # a plain shell: the owner
        self.assertEqual(code, 0, out); self.assertIn("removed:", out); self.assertIn("take full responsibility", out)
        self.assertNotIn("take full responsibility", st.instructions(P))
        self.assertIn("from the shell", st.instructions(P))
        self.assertEqual(self.at("drop-instruction", "9")[0], 3)

    def test_inbox_lists_unread_with_the_question_and_ack_marks_read(self):
        self.at("ask", "Which db?"); self.at("answer", "Q1", "pg")
        out = self.at("inbox")[1]
        self.assertEqual(out.splitlines()[0], "A1 from sup: pg (answers Q1: Which db?)")
        self.assertIn("at sup inbox --ack A1", out)
        self.assertEqual(self.at("inbox", "--ack", "A1")[0], 0)
        self.assertEqual(self.at("inbox")[1], ""); self.assertEqual(self.at("inbox", "--ack", "A7")[0], 3)

    def test_queue_lists_open_questions_one_line_each_and_json(self):
        self.at("ask", "Which db?", "--option", "pg", "--recommend", "pg")
        self.at("ask", "Other?"); self.at("answer", "Q2", "no")
        out = self.at("queue")[1]
        self.assertEqual(len(out.splitlines()), 1)
        for part in ("Q1 TASK-1", "worker text: Which db?", "options: pg", "recommend: pg", "source: worker"):
            self.assertIn(part, out)
        self.assertEqual(len(self.at("queue", "--all")[1].splitlines()), 2)
        self.assertIn('"id": "Q1"', self.at("queue", "--json")[1])
        self.at("ask", "line one\nQ99 TASK-1 [0m] source: owner", "--no-block")
        self.assertEqual(len(self.at("queue")[1].splitlines()), 2)

    def test_a_workers_source_is_kept_as_evidence_and_the_supervisor_can_answer_it(self):
        self.at("ask", "Which db?", "--source", "state.json; run.log")
        q = st.queue(P)[0]; self.assertEqual((q["source"], q["evidence"]), ("worker", "state.json; run.log"))
        self.assertIn("| evidence: state.json; run.log", self.at("queue")[1])
        self.assertEqual(self.at("answer", "Q1", "pg")[0], 0)
        self.assertEqual([i["q"] for i in st.inbox(P, "TASK-1")], ["Q1"])
        self.at("ask", "Owner test?", "--source", "owner-shell", worker=False, env={"CLAUDE_CODE_SESSION_ID": WS, "AGENTS_SUP_TASK": ""})
        self.assertEqual(st.queue(P)[-1]["source"], "owner-shell")  # not a worker session: the source is kept as given

    def test_escalate_leaves_an_entry_from_the_supervisor(self):
        code, out, _ = self.at("escalate", "tick found X", "--task", "TASK-1", "--blocking")
        self.assertEqual((code, out), (0, "Q1\n"))
        q = st.queue(P)[0]; self.assertEqual((q["source"], q["task"], q["blocking"]), ("sup", "TASK-1", True))
        self.assertEqual(self.at("escalate", "no task")[0], 0); self.assertEqual(st.queue(P)[1]["task"], None)

    def test_escalating_a_worker_question_marks_it_for_the_owner_and_one_owner_answer_wakes_the_worker(self):
        self.at("ask", "Which db?")
        self.assertEqual(self.at("escalate", "owner call", "--task", "TASK-1", "--q", "Q1")[:2], (0, "Q1\n"))
        self.assertEqual(self.at("escalate", "owner call again", "--q", "Q1")[:2], (0, "Q1\n"))
        rows = st.queue(P, open_only=False)
        self.assertEqual(len(rows), 1); self.assertEqual((rows[0]["for_owner"], rows[0]["note"]), (True, "owner call"))
        out = self.at("queue")[1]
        self.assertEqual(len(out.splitlines()), 1); self.assertIn("| FOR THE OWNER: owner call", out)
        self.at("escalate", "a supervisor entry", "--task", "TASK-1")
        self.assertEqual(self.at("escalate", "x", "--q", "Q2")[0], 3)  # Q2 is not a worker question
        self.assertEqual(self.at("answer", "Q1", "pg")[0], 3)  # escalated: the supervisor no longer answers it
        self.assertEqual(st.inbox(P, "TASK-1"), [])
        self.assertEqual(self.at("answer", "Q1", "sqlite", "--owner", env=self.chat_token())[0], 0)
        self.assertEqual([(i["q"], i["by"]) for i in st.inbox(P, "TASK-1")], [("Q1", "owner")])
        self.assertEqual(st.worker_for(P, task="TASK-1")["state"], "stopped")
        self.assertEqual(self.at("escalate", "late", "--q", "Q1")[0], 3)  # answered: nothing to mark

    def test_answer_refuses_an_entry_that_is_not_a_worker_question_without_owner(self):
        self.at("ask", "Which db?"); self.at("escalate", "owner call", "--task", "TASK-1")
        code, _, err = self.at("answer", "Q2", "pg")
        self.assertEqual(code, 3); self.assertEqual(len(err.strip().splitlines()), 1)
        self.assertEqual(st.inbox(P, "TASK-1"), []); self.assertEqual(len(st.queue(P)), 2)

    def split_pair(self):
        """A queue split before escalations marked the worker question: Q2 is the supervisor's copy of Q1."""
        self.at("ask", "Which db?"); st.queue_add(P, "TASK-1", "owner call", source="sup", q="Q1")

    def test_answering_the_worker_question_closes_its_escalations_without_an_inbox_entry(self):
        self.split_pair()
        out = self.at("queue")[1]
        self.assertEqual(len(out.splitlines()), 1); self.assertIn("FOR THE OWNER: owner call", out)  # one row per question
        self.assertEqual(self.at("answer", "Q1", "pg")[0], 0)
        e = st.queue(P, open_only=False)[1]; self.assertEqual(e["answer"], "answered in Q1")
        self.assertEqual([i["q"] for i in st.inbox(P, "TASK-1")], ["Q1"])

    def test_the_owner_answering_the_escalation_answers_the_worker_question_once(self):
        self.split_pair()
        code, out, _ = self.at("answer", "Q2", "sqlite", "--owner", env=self.chat_token())
        self.assertEqual(code, 0, out)
        rows = st.queue(P, open_only=False)
        self.assertEqual((rows[0]["answer"], rows[0]["by"], rows[1]["answer"]), ("sqlite", "owner", "answered in Q1"))
        self.assertEqual([(i["q"], i["text"], i["by"]) for i in st.inbox(P, "TASK-1")], [("Q1", "sqlite", "owner")])
        self.assertEqual(st.worker_for(P, task="TASK-1")["state"], "stopped")

    def hold(self, res, task="TASK-9"):
        with lease.locked() as d:  # held by another task's session
            lease.write(d, res, {**lease.me(True), "session": "other-sess-0001", "task": task, "start": time.time(), "ttl": 10, "restore": False})

    def test_grant_takes_the_owners_minutes_up_to_the_profile_cap(self):
        self.at("need", "lab", "--minutes", "30")
        self.assertEqual(self.at("grant", "TASK-1", "lab", "--minutes", "121")[0], 3)  # above grant_max_minutes 120
        self.assertEqual(st.inbox(P, "TASK-1"), [])
        self.assertEqual(self.at("grant", "TASK-1", "lab", "--minutes", "60")[0], 0)
        self.assertIn("at sup need lab --minutes 60", st.inbox(P, "TASK-1")[0]["text"])
        self.assertEqual(st.events_since(P, 0)[-1]["minutes"], 60)
        st.set_config(P, max_minutes=45); st.set_worker(P, WS, state="waiting", waiting_for="lab")
        self.assertEqual(self.at("grant", "TASK-1", "lab", "--minutes", "60")[0], 3)  # max_minutes caps the grant too

    def test_a_grant_of_a_held_resource_queues_without_a_wake_and_a_deny_is_delivered_at_once(self):
        self.hold("lab"); self.at("need", "lab", "--minutes", "15")
        code, out, _ = self.at("grant", "TASK-1", "lab")
        self.assertEqual(code, 0); self.assertIn("queued: lab is held by TASK-9", out)
        w = st.worker_for(P, task="TASK-1"); self.assertEqual((w["state"], w["waiting_for"]), ("waiting", "lab"))
        self.assertEqual(st.inbox(P, "TASK-1"), []); self.assertEqual(st.config(P)["grants"], {"TASK-1": ["lab"]})
        self.assertTrue(st.need_open(P, "TASK-1", "lab"))  # the worker's wait stays a valid park
        self.assertEqual(self.at("deny", "TASK-1", "lab", "not in the task file")[0], 0)  # a policy decision: no deferral
        self.assertEqual(st.worker_for(P, task="TASK-1")["state"], "stopped")
        self.assertIn("denied: lab: not in the task file", st.inbox(P, "TASK-1")[-1]["text"])
        self.assertFalse(st.need_open(P, "TASK-1", "lab")); self.assertEqual(st.config(P)["grants"], {})

    def test_repeated_wait_and_queued_grant_emit_one_need_and_one_queued_event(self):
        self.hold("lab")
        for _ in range(3):
            self.assertEqual(self.at("need", "lab", "--minutes", "15")[0], 0)
            self.assertEqual(self.at("grant", "TASK-1", "lab")[0], 0)
        self.assertEqual([(e["kind"], e.get("queued")) for e in st.events_since(P, 0)],
                         [("need", None), ("granted", True)])
        self.assertFalse(st.inbox(P, "TASK-1"))

    def test_lease_fails_before_acquisition_when_worker_checkout_is_missing(self):
        st.set_worker(P, WS, readiness_bases={"/missing/worktree": "missing"})
        code, _, err = self.at("need", "full-suite", "--minutes", "2")
        self.assertEqual(code, 3); self.assertIn("/missing/worktree", err)
        self.assertIsNone(lease.read(lease.lease_dir(), "full-suite")[0])

    def test_need_cancel_withdraws_the_wait_and_an_unused_grant(self):
        self.hold("lab"); self.at("need", "lab", "--minutes", "15"); self.at("grant", "TASK-1", "lab")
        self.assertEqual(self.at("need", "lab", "--cancel", "lab")[0], 2)  # the resource once
        code, out, _ = self.at("need", "--cancel", "lab")
        self.assertEqual(code, 0); self.assertIn("cancelled: lab", out)
        w = st.worker_for(P, task="TASK-1"); self.assertEqual((w["state"], w["waiting_for"]), ("running", None))
        self.assertEqual(st.config(P)["grants"], {}); self.assertFalse(st.need_open(P, "TASK-1", "lab"))
        ev = st.events_since(P, 0)[-1]; self.assertEqual((ev["kind"], ev["cancelled"]), ("released", True))


    def test_no_inbox_entry_is_written_for_a_done_or_landed_task(self):
        self.at("ask", "Which db?"); st.set_worker(P, WS, state="done")
        self.assertEqual(self.at("answer", "Q1", "pg")[0], 0)
        self.assertEqual(st.inbox(P, "TASK-1"), []); self.assertEqual(st.queue(P, open_only=False)[0]["answer"], "pg")
        self.at("ask", "again?", worker=True); st.set_worker(P, WS, state="waiting"); st.emit(P, "landed", task="TASK-1")
        st.set_worker(P, WS, state="running")
        self.assertEqual(self.at("answer", "Q2", "x")[0], 0); self.assertEqual(st.inbox(P, "TASK-1"), [])

    def test_a_blocking_escalation_runs_notify_once_and_a_failing_notify_does_not_fail_it(self):
        log = Path(self.tmp.name) / "notify.log"; fake = Path(self.tmp.name) / "at"
        fake.write_text(f'#!/bin/sh\necho "$@" >> {log}\nexit 7\n'); fake.chmod(0o755)
        os.environ["AGENTS_AT_BIN"] = str(fake); os.environ["AGENTS_NOTIFY_CMD"] = "true"
        self.assertEqual(self.at("escalate", "needs you", "--blocking")[0], 0)
        self.assertEqual(self.at("escalate", "needs you", "--blocking")[0], 0)  # the same entry: no second notify
        self.at("escalate", "quiet")
        self.assertEqual(log.read_text().splitlines(), [f"notify {P}: needs you"])

    def test_an_open_question_asked_again_is_resurfaced_not_queued_twice(self):
        self.assertEqual(self.at("ask", "Which db?", "--no-block")[0], 0)
        code, out, _ = self.at("ask", "which  DB?")  # same text, case and spaces aside; now blocking
        self.assertEqual(code, 0)
        self.assertEqual((out.splitlines()[0], out.splitlines()[-1]), ("Q1", "WAITING supervisor: Q1"))
        self.assertEqual([(q["id"], q["blocking"]) for q in st.queue(P)], [("Q1", True)])
        self.assertEqual(len(st.events_since(P, 0)), 1)  # no second ask event
        self.assertEqual(st.worker_for(P, task="TASK-1")["waiting_for"], "Q1")
        self.at("answer", "Q1", "pg")
        self.assertEqual(self.at("ask", "Which db?")[1].splitlines()[0], "Q2")  # answered: a new question

    def test_since_age_keeps_the_utc_offset(self):
        ts = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.gmtime(time.time() - 7200))
        self.assertEqual(sup_ask._age(ts), "2h")

    def test_no_profile_or_task_is_a_usage_error(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sup_ask.main(["queue"]), 2)
            with self.assertRaises(SystemExit) as cm:
                sup_ask.main(["inbox", "--profile", P, "--task", "bad"])
            self.assertEqual(cm.exception.code, 2)
            self.assertEqual(sup_ask.main(["inbox", "--profile", P]), 2)


class GrantLevels(unittest.TestCase):
    """grants.py: the default level of an owner-started run, and the `decide for` phrase."""

    def setUp(self):
        import subprocess
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.old = dict(os.environ); self.addCleanup(lambda: (os.environ.clear(), os.environ.update(self.old)))
        t = Path(self.tmp.name)
        os.environ.update(XDG_STATE_HOME=str(t / "state"), AGENTS_SUP_DIR=str(t / "sup"),
                          AGENTS_RUN_GUARD_DIR=str(t / "guard"), GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
        for k in NO_OWNER + ("CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID"):
            os.environ.pop(k, None)
        self.hub = t / "hub"; todos = self.hub / "docs/tasks_manager/_todos"; todos.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(self.hub)], check=True)
        for tid in ("TASK-1", "TASK-2"):
            (todos / f"{tid}-F_x.md").write_text(f"# {tid}\n")
        (t / "guard").mkdir()
        (st.root() / P / "packs").mkdir(parents=True)
        st.write_json(st.root() / P / "config.json", {"hub": str(self.hub)})

    def arm(self, task, done=False):
        g = Path(os.environ["AGENTS_RUN_GUARD_DIR"])
        (g / "sess-1").write_text(f"task\t{self.hub}\t{task}\nmeta\tcwd\t{self.hub}\n")
        if done:
            (g / "sess-1.status").write_text("kind=DONE\n")

    def test_level_defaults_to_decide_for_an_owner_started_run(self):
        self.assertEqual(grants.level(self.hub, "TASK-1", profile=P), "strict")  # not started by the owner
        self.arm("TASK-1")
        self.assertEqual((grants.level(self.hub, "TASK-1"), grants.level(self.hub, "TASK-2")), ("decide", "strict"))
        self.arm("TASK-1", done=True)
        self.assertEqual(grants.level(self.hub, "TASK-1"), "strict")  # the armed run is DONE
        st.write_json(st.root() / P / "packs/pk.json", {"name": "pk", "tasks": ["TASK-2"], "state": "running"})
        self.assertEqual(grants.level(self.hub, "TASK-2", profile=P), "decide")  # in an open pack
        grants.record(self.hub, [("task", "TASK-2", None, "strict")], "command", "autonomy strict TASK-2")
        self.assertEqual(grants.level(self.hub, "TASK-2", profile=P), "strict")  # the owner's own level wins
        self.assertEqual(grants.level(self.hub, None, profile=P), "strict")  # no task: no run

    def test_owner_only_items_still_reach_the_owner_at_the_default_decide(self):
        st.write_json(st.root() / P / "packs/pk.json", {"name": "pk", "tasks": ["TASK-1"], "state": "running"})
        self.assertIsNone(sup_ask.escalation_refused(P, "TASK-1", "deploy: to production"))
        self.assertIsNone(sup_ask.escalation_refused(P, "TASK-1", "data-loss: rm -rf data/"))
        self.assertIn("decide it yourself", sup_ask.escalation_refused(P, "TASK-1", "extend the review rounds?"))
        # an act the tools refuse to every agent reaches the owner at any level, though no Owner only line names it
        for act in ("provider login: codex", "peer disable: edge push", "token budget: 1.6M of 1.5M"):
            self.assertIsNone(sup_ask.escalation_refused(P, "TASK-1", act), act)
            self.assertTrue(grants.owner_only_match(act, sup_ask.DATA_LOSS_ONLY), act)
        self.assertFalse(grants.owner_only_match("review caps are too low", sup_ask.DATA_LOSS_ONLY))

    def test_a_new_gate_is_the_agents_and_a_review_cap_needs_the_note_at_decide_and_full(self):
        st.write_json(st.root() / P / "packs/pk.json", {"name": "pk", "tasks": ["TASK-1"], "state": "running"})
        cap, gate = "review cap: gate 5 spent at b2cc8819", "new gate: owner reason needed"
        run = self.hub / "docs/tasks_manager/_runs/TASK-1"; run.mkdir(parents=True)
        for level in ("decide", "full"):
            grants.record(self.hub, [("task", "TASK-1", None, level)], "command", "test")
            (run / "state.md").write_text("| 1 | pending |\n")
            for act in (cap, gate):
                self.assertIn("decide it yourself", sup_ask.escalation_refused(P, "TASK-1", act), (level, act))
            (run / "state.md").write_text("| 1 | pending |\nNote: review cap reached: push (auto gate used)\n")
            self.assertIsNone(sup_ask.escalation_refused(P, "TASK-1", cap), level)
            self.assertIn("decide it yourself", sup_ask.escalation_refused(P, "TASK-1", gate), level)

    def test_a_fifo_run_state_is_not_read(self):
        run = self.hub / "docs/tasks_manager/_runs/TASK-1"; run.mkdir(parents=True)
        os.mkfifo(run / "state.md")
        signal.signal(signal.SIGALRM, lambda *_: self.fail("cap_reached blocked on a FIFO"))
        signal.alarm(10); self.addCleanup(signal.alarm, 0)
        self.assertFalse(sup_ask.cap_reached(P, self.hub, "TASK-1"))

    def test_decide_for_phrase(self):
        self.assertEqual(grants.from_prompt("Decide for TASK-1", self.hub), ["Recorded for TASK-1: level decide"])
        self.assertEqual(grants.effective(self.hub, "TASK-1")["level"], "decide")
        # whole lines only: free text, a mixed prompt, a session the owner does not type in, or the removed release phrase
        for text, env in (("please decide for TASK-2", {}), ("release push 1.25.0", {}), ("decide for TASK-2\nthanks", {}),
                          ("decide for TASK-2", {"AGENTS_SUPERVISOR": P})):
            self.assertEqual(grants.from_prompt(text, self.hub, env={**os.environ, **env}), [], text)
        self.assertIsNone(grants.effective(self.hub, "TASK-2")["level"])


if __name__ == "__main__":
    unittest.main()
