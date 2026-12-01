"""Replay native actor attribution at every execute-task boundary without spending model tokens."""
from pathlib import Path
import sys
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
    def action(name, kind="function_call"):
        return {"type": "response_item", "payload": {"type": kind, "name": name}}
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
    def test_native_boundaries_accept_workers_and_reject_parent_io_on_each_path(self):
        for runtime, read_trace in (("claude", claude), ("codex", codex)):
            for scenario, stages in SCENARIOS.items():
                with self.subTest(runtime=runtime, scenario=scenario):
                    expected = [role for role, _ in stages]
                    read_trace(stages).check(runtime, blocked=not stages, expected_roles=expected)
                    with self.assertRaisesRegex(ValueError, "requesting thread used"):
                        read_trace(stages, parent_io=True).check(runtime, blocked=not stages, expected_roles=expected)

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
