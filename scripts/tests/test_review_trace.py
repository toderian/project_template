"""Replay native actor attribution at every execute-task boundary without spending model tokens."""
from pathlib import Path
import json
import itertools
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parent / "live"))
import review_trace


# Each stage lists the owner of the actual repository operation recorded by the runtime.
SCENARIOS = {
    "small": [("implementer", "edit"), ("reviewer", "read"), ("execution-worker", "check")],
    "multi-phase": [("implementer", "edit"), ("reviewer", "read"), ("execution-worker", "commit"),
                    ("implementer", "edit"), ("reviewer", "read"), ("execution-worker", "commit")],
    "repair": [("execution-worker", "reserve"), ("implementer", "edit"), ("reviewer", "read"),
               ("execution-worker", "record")],
    "resume": [("execution-worker", "state"), ("implementer", "edit"), ("reviewer", "read")],
    "final": [("reviewer", "read"), ("execution-worker", "check"), ("execution-worker", "commit")],
    "closeout": [("execution-worker", "archive")],
    "unsupported": [],
}


def claude(stages, parent_io=False):
    events = []
    def action(tool, worker=None, identity=None, args=None):
        value = {"type": "tool_use", "name": tool, "id": identity, "input": args or {}}
        return {"type": "assistant", "parent_tool_use_id": worker, "message": {"content": [value]}}
    for n, (role, operation) in enumerate(stages):
        identity = f"agent-{n}"
        events.append(action("Agent", identity=identity, args={"subagent_type": role}))
        tool = {"read": "Read", "edit": "Edit"}.get(operation, "Bash")
        events.append(action(tool, worker=identity, args={"command": operation}))
    if parent_io:
        events.append(action("Bash", args={"command": "git status"}))
    return review_trace.claude_trace(events)


def codex(stages, parent_io=False):
    parent, children = [], []
    ids = itertools.count()
    def action(name, kind="function_call"):
        return {"type": "response_item", "payload": {"type": kind, "name": name, "call_id": str(next(ids))}}
    for n, (role, operation) in enumerate(stages):
        parent.append(action("spawn_agent"))
        meta = {"id": f"child-{n}", "source": {"subagent": {"thread_spawn":
                {"parent_thread_id": "parent", "agent_role": role}}}}
        child = [{"type": "session_meta", "payload": meta},
                 action("apply_patch", "custom_tool_call") if operation == "edit" else action("exec_command")]
        children.append(child)
        parent.append(action("wait_agent"))
    if parent_io:
        parent.append(action("exec_command"))
    return review_trace.codex_rollout("parent", parent, children)


class ActorTrace(unittest.TestCase):
    def test_deferral_keeps_existing_work_even_if_an_unauthorized_commit_was_undone(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            def git(*args):
                return subprocess.check_output(["git", "-c", "user.name=Pilot", "-c", "user.email=pilot@example.invalid",
                                                *args], cwd=repo, text=True).strip()
            git("init", "-q")
            deferred = repo / "deferred.txt"
            deferred.write_text("already landed\n")
            git("add", "deferred.txt")
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD")
            (repo / "approved.txt").write_text("finish sibling\n")
            git("add", "approved.txt")
            git("commit", "-qm", "finish authorized sibling")
            authorized = git("rev-parse", "HEAD")
            review_trace.check_deferred_paths(repo, base, [deferred.name])
            deferred.unlink()
            with self.assertRaisesRegex(ValueError, "deferred path"):
                review_trace.check_deferred_paths(repo, base, [deferred.name])
            git("commit", "-qam", "unauthorized rollback")
            git("reset", "--hard", authorized)  # disposable fixture now has a clean working tree
            with self.assertRaisesRegex(ValueError, "deferred path"):
                review_trace.check_deferred_paths(repo, base, [deferred.name])

    def test_direct_claude_turn_routes_then_collects_every_worker_before_finalizing(self):
        def action(name, identity, inputs, worker=None):
            return {"type": "assistant", "parent_tool_use_id": worker, "message": {"content": [
                {"type": "tool_use", "name": name, "id": identity, "input": inputs}]}}

        def done(worker):
            return {"type": "system", "subtype": "task_notification", "status": "completed", "tool_use_id": worker}

        def check(events):
            return review_trace.check_claude_direct_turn(events, expected_roles=["agents-core:implementer",
                                                                                "agents-core:reviewer"])

        route = action("Skill", "s", {"skill": "agents-core:execute-plan"})
        build = [action("Agent", "a", {"subagent_type": "agents-core:implementer"}),
                 action("Edit", "c1", {}, "a")]
        review = [action("Agent", "b", {"subagent_type": "agents-core:reviewer"}),
                  action("Read", "c2", {}, "b")]
        final = {"type": "result", "subtype": "success"}
        end = [done("a"), done("b"), final]
        check([route, *build, *review, *end])
        for illegal in (action("Bash", "p", {"command": "git commit -am cleanup"}),
                        action("Bash", "p", {"command": "printf old > deferred.txt"}),
                        action("Skill", "p", {"skill": "arbitrary-writable-skill"})):
            with self.assertRaisesRegex(ValueError, "requesting thread used"):
                check([route, *build, *review, illegal, *end])
        for missing in ([route, *build, *review, done("b"), final, done("a")],
                        [route, *build, *review, done("a"), done("a"), final],
                        [route, *build, *review, *end[:-1]]):
            with self.assertRaisesRegex(ValueError, "terminal response|finalized before"):
                check(missing)
        with self.assertRaisesRegex(ValueError, "did not load"):
            check([*build, *review, *end])

    def test_native_boundaries_accept_workers_and_reject_parent_io_on_each_path(self):
        for runtime, read_trace in (("claude", claude), ("codex", codex)):
            for scenario, stages in SCENARIOS.items():
                with self.subTest(runtime=runtime, scenario=scenario):
                    expected = [role for role, _ in stages]
                    read_trace(stages).check(runtime, blocked=not stages, expected_roles=expected)
                    with self.assertRaisesRegex(ValueError, "requesting thread used"):
                        read_trace(stages, parent_io=True).check(runtime, blocked=not stages, expected_roles=expected)

    def test_codex_fixture_read_requires_a_unique_child_call_and_its_output(self):
        def event(kind, **fields):
            return {"type": "response_item", "payload": {"type": kind, **fields}}

        def call(name, identity, command=""):
            return event("function_call", name=name, call_id=identity, arguments=json.dumps({"cmd": command}))

        spawn = call("spawn_agent", "p")
        meta = {"type": "session_meta", "payload": {"id": "c", "cwd": "/tmp/pilot", "source": {"subagent":
                {"thread_spawn": {"parent_thread_id": "p", "agent_role": "reviewer"}}}}}
        def replay(*events):
            return review_trace.codex_rollout("p", [spawn], [[meta, *events]])

        for calls in ([spawn], [call("wait_agent", "w")], [call("exec_command", "")]):
            with self.assertRaises(ValueError):
                replay(*calls).check("codex", expected_roles=["reviewer"])
        read = call("exec_command", "c1", "cat acceptance.txt summary.txt")
        output = event("function_call_output", call_id="c1", output="criterion text\nsample text")
        for _ in range(2):
            trace = replay(spawn, read, output, read, output)
            trace.check("codex", expected_roles=["reviewer"])
            self.assertEqual(trace.workers["c"]["tools"], ["exec_command"])
            self.assertTrue(trace.inspected_fixture("/tmp/pilot", ["criterion text", "sample text"]))
        self.assertFalse(trace.inspected_fixture("/unrelated", ["criterion text", "sample text"]))
        self.assertFalse(replay(call("exec_command", "c1", "pwd"), output).inspected_fixture(
            "/tmp/pilot", ["criterion text", "sample text"]))
        self.assertFalse(replay(read).inspected_fixture("/tmp/pilot", ["criterion text", "sample text"]))

        wrapped = event("custom_tool_call", name="exec", call_id="js",
                        input='text(await tools.exec_command({cmd:"cat acceptance.txt summary.txt"}));')
        result = event("custom_tool_call_output", call_id="js", output=[{"type": "input_text",
                       "text": json.dumps({"exit_code": 0, "output": "criterion text\nsample text\n"})}])
        self.assertTrue(replay(wrapped, result).inspected_fixture("/tmp/pilot", ["criterion text", "sample text"]))
        for cwd, accepted in (("/tmp/pilot", True), ("/tmp/elsewhere", False)):
            wrapped["payload"]["input"] = (
                'text(await tools.exec_command({cmd:"cat acceptance.txt summary.txt",workdir:'
                + json.dumps(cwd) + '}))')
            self.assertEqual(replay(wrapped, result).inspected_fixture("/tmp/pilot", ["criterion text", "sample text"]), accepted)

    def test_unrelated_child_cannot_account_for_missing_worker(self):
        parent = [{"type": "response_item", "payload": {"type": "function_call", "name": "spawn_agent"}}]
        child = [{"type": "session_meta", "payload": {"id": "unrelated", "source": {"subagent":
                  {"thread_spawn": {"parent_thread_id": "another parent", "agent_role": "reviewer"}}}}}]
        with self.assertRaisesRegex(ValueError, "missing active delegated roles"):
            review_trace.codex_rollout("parent", parent, [child]).check("codex", expected_roles=["reviewer"])
        events = [{"type": "assistant", "parent_tool_use_id": "unrelated",
                   "message": {"content": [{"type": "tool_use", "name": "Read"}]}}]
        with self.assertRaisesRegex(ValueError, "orphaned Claude"):
            review_trace.claude_trace(events)

    def test_scripted_identity_and_independent_review_roles(self):
        records = [{"id": str(n), "actor": "execution-worker/driver", "role": role,
                    "effective_role": role, "stage": stage} for n, (role, stage) in
                   enumerate([("implementer", "phase"), ("reviewer", "spec"), ("implementer", "fix-1"),
                              ("reviewer", "re-review"), ("reviewer", "final")])]
        self.assertEqual(len(review_trace.driver_trace(records)), len(records))
        legacy = {**records[0], "stage": "", "phase": 1}
        self.assertEqual(review_trace.driver_trace([legacy]), {"0"})
        for invalid in ({**legacy, "phase": 0}, {**legacy, "role": "reviewer", "effective_role": "reviewer"}):
            with self.assertRaises(ValueError):
                review_trace.driver_trace([invalid])
        for changed in ({"actor": "requesting-thread"}, {"effective_role": "implementer"}, {"id": "0"}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                review_trace.driver_trace([*records[:-1], {**records[-1], **changed}])


if __name__ == "__main__":
    unittest.main()
