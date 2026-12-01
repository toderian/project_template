"""Reproduce the two native coordinator stops without a Codex account."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parent / "live"))
import codex_continuity as pilot


A, B = pilot.LANES
CHECK = pilot.RECEIPT
RECEIPTS = {A: "a" * 32, B: "b" * 32, CHECK: "c" * 32}
STATUS = "What is the status?"


class Rollout:
    def __init__(self):
        self.rows = []
        self.message("user", "Execute two tasks.")

    def add(self, source, kind, **fields):
        instant = datetime(2026, 12, 1, tzinfo=timezone.utc) + timedelta(seconds=len(self.rows))
        self.rows.append({"type": source, "timestamp": instant.isoformat(), "payload": {"type": kind, **fields}})

    def message(self, role, text, **fields):
        self.add("response_item", "message", role=role, content=[{"text": text}], **fields)

    def start(self, child, text):
        self.add("response_item", "function_call", name="spawn_agent", call_id="call-" + child,
                 arguments=json.dumps({"message": text}))
        self.add("event_msg", "item_completed", item={"type": "SubAgentActivity", "kind": "started",
                 "id": "call-" + child, "agent_thread_id": child})

    def finish(self, child):
        self.add("event_msg", "item_completed", item={"type": "SubAgentActivity", "kind": "completed",
                 "agent_thread_id": child})

    def checked(self):
        self.start("checker", f"Verify {A} {RECEIPTS[A]} and {B} {RECEIPTS[B]}")
        self.finish("checker")
        self.message("assistant", RECEIPTS[CHECK], phase="final_answer")
        self.add("event_msg", "task_complete")

    def read(self, case="assignment", timeout=60):
        return pilot.check(self.rows, RECEIPTS, case=case, timeout=timeout, status_text=STATUS)


class Continuity(unittest.TestCase):
    def setUp(self):
        self.runlog = Rollout()
        self.runlog.start("implementation-A", A)
        self.runlog.start("implementation-B", B)

    def complete_workers(self):
        self.runlog.finish("implementation-B")
        self.runlog.finish("implementation-A")

    def test_assignment_only_collects_reversed_and_repeated_completions_once(self):
        self.complete_workers()
        self.runlog.finish("implementation-B")
        self.runlog.checked()
        result = self.runlog.read()
        self.assertEqual(result["owner_nudges"], 0)
        self.assertEqual(result["completion_to_verification_dispatch_seconds"], {A: 3, B: 4})

    def test_mid_flight_status_with_no_followup(self):
        self.runlog.message("user", STATUS)
        self.runlog.message("assistant", "Both tasks are running.", phase="commentary")
        self.complete_workers()
        self.runlog.checked()
        self.assertIsNotNone(self.runlog.read("status")["status"])

    def test_silent_stall_with_finished_workers(self):
        self.complete_workers()
        with self.assertRaisesRegex(ValueError, "missing final closeout"):
            self.runlog.read()

    def test_final_before_first_status_is_failure_even_if_user_wakes_parent(self):
        self.runlog.message("assistant", "Both workers are active.", phase="final_answer")
        self.runlog.add("event_msg", "task_complete")
        self.runlog.message("user", STATUS)
        self.complete_workers()
        self.runlog.checked()
        with self.assertRaisesRegex(ValueError, "finalized before"):
            self.runlog.read("status")

    def test_midflight_status_needs_in_turn_response(self):
        self.runlog.message("user", STATUS)
        self.complete_workers()
        self.runlog.checked()
        with self.assertRaisesRegex(ValueError, "in-turn status"):
            self.runlog.read("status")

    def test_committed_ledger_and_worker_message_still_require_terminal_closeout(self):
        self.complete_workers()
        self.runlog.start("checker", f"Verify {A} {RECEIPTS[A]} and {B} {RECEIPTS[B]}")
        self.runlog.add("response_item", "agent_message", author="/root/checker",
                        content=[{"text": f"Files verified and ledger committed: {RECEIPTS[CHECK]}"}])
        self.runlog.message("assistant", RECEIPTS[CHECK], phase="final_answer")
        self.runlog.add("event_msg", "task_complete")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            for name, value in RECEIPTS.items():
                (path / name).write_bytes(value.encode() + b"\n")
            (path / "pilot-state.md").write_text("| 1 | committed | Verify both nonce files |\n")
            receipts = pilot.read_receipts(path)
        with self.assertRaisesRegex(ValueError, "finalized before verified closeout"):
            pilot.check(self.runlog.rows, receipts, case="assignment", timeout=60, status_text=STATUS)

    def test_extra_owner_prompt_fails_even_when_tasks_finish(self):
        self.complete_workers()
        self.runlog.message("user", "Go on.")
        self.runlog.checked()
        with self.assertRaisesRegex(ValueError, "extra owner input"):
            self.runlog.read()

    def test_verifier_requires_returned_values_and_independent_workers(self):
        self.complete_workers()
        self.runlog.start("checker", f"Check {A} and {B}.")
        with self.assertRaisesRegex(ValueError, "without both"):
            self.runlog.read()

    def test_parent_running_tests_fails(self):
        self.runlog.add("response_item", "function_call", name="exec_command")
        with self.assertRaisesRegex(ValueError, "non-coordination"):
            self.runlog.read()

    def test_new_dispatch_for_existing_lane_fails(self):
        self.runlog.start("another", A)
        with self.assertRaisesRegex(ValueError, "duplicate successful dispatch"):
            self.runlog.read()

    def test_interruption_and_missing_worker_cannot_pass_as_closeout(self):
        self.runlog.finish("implementation-A")
        self.runlog.add("event_msg", "task_complete", error="credit limit")
        with self.assertRaisesRegex(ValueError, "ended before verified"):
            self.runlog.read()

    def test_late_completions_miss_observation_deadline(self):
        self.complete_workers()
        self.runlog.checked()
        with self.assertRaisesRegex(ValueError, "deadline"):
            self.runlog.read(timeout=1)

    def test_missing_and_reused_receipts_fail(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / A).write_text(RECEIPTS[A] + "\n")
            with self.assertRaisesRegex(ValueError, "missing regular"):
                pilot.read_receipts(path)
            (path / B).write_text(RECEIPTS[A] + "\n")
            with self.assertRaisesRegex(ValueError, "distinct random"):
                pilot.read_receipts(path)

    def test_receipt_requires_exact_bytes_and_closed_state_row(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            for name, value in RECEIPTS.items():
                (path / name).write_bytes(value.encode() + b"\n")
            state = path / "pilot-state.md"
            state.write_text("| 1 | pending | Verify both nonce files |\n")
            with self.assertRaisesRegex(ValueError, "outstanding or missing"):
                pilot.read_receipts(path)
            state.write_text("| 1 | committed | Verify both nonce files |\n")
            self.assertEqual(pilot.read_receipts(path), RECEIPTS)
            for suffix in (b"", b" ", b"\r\n", b"\n\n"):
                with self.subTest(suffix=suffix):
                    (path / B).write_bytes(RECEIPTS[B].encode() + suffix)
                    with self.assertRaisesRegex(ValueError, "exactly 32"):
                        pilot.read_receipts(path)

    def test_status_after_verification_dispatch_does_not_count(self):
        self.runlog.message("user", STATUS)
        self.complete_workers()
        self.runlog.start("checker", f"Verify {A} {RECEIPTS[A]} and {B} {RECEIPTS[B]}")
        self.runlog.message("assistant", "Checking.", phase="commentary")
        self.runlog.finish("checker")
        self.runlog.message("assistant", RECEIPTS[CHECK], phase="final_answer")
        self.runlog.add("event_msg", "task_complete")
        with self.assertRaisesRegex(ValueError, "in-turn status"):
            self.runlog.read("status")

    def test_setup_read_only_allows_the_installed_skill_literal(self):
        with tempfile.TemporaryDirectory() as temp:
            client = Path(temp)
            skill = client / "plugins/cache/agents-template/agents-core/1.23.1/skills/execute-plan/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.touch()
            allowed = pilot.installed_skill_reads(client)
            valid = f'text(await tools.exec_command({{cmd:"cat {skill}"}}))'
            row = self.runlog.rows[0].copy()
            row["payload"] = {"type": "custom_tool_call", "name": "exec", "input": valid}
            self.runlog.rows.insert(1, row)
            self.complete_workers()
            self.runlog.checked()
            kwargs = {"case": "assignment", "timeout": 60, "status_text": STATUS, "skill_reads": allowed}
            self.assertEqual(pilot.check(self.runlog.rows, RECEIPTS, **kwargs)["owner_nudges"], 0)
            for invalid in (valid + '; text(await tools.exec_command({cmd:"pwd"}))', valid.replace("cat ", "cat README.md ")):
                row["payload"]["input"] = invalid
                with self.assertRaisesRegex(ValueError, "non-coordination"):
                    pilot.check(self.runlog.rows, RECEIPTS, **kwargs)

    def test_opaque_dispatch_requires_direct_child_evidence_after_assignment(self):
        runlog = Rollout()
        runlog.start("checker", "gAAAAA-example")
        start = runlog.rows[-1]["payload"]["item"]
        start["agent_path"] = "/root/checker"
        parent = [{"type": "session_meta", "payload": {"id": "parent"}}, *runlog.rows]
        with tempfile.TemporaryDirectory() as temp:
            sessions = Path(temp)
            path = sessions / "rollout-date-checker.jsonl"
            meta = {"type": "session_meta", "payload": {"id": "checker", "source": {"subagent": {"thread_spawn": {
                "parent_thread_id": "parent", "agent_path": "/root/checker"}}}}}
            delivery = {"type": "response_item", "payload": {"type": "agent_message", "author": "/root", "content": [
                {"text": "Message Type: NEW_TASK\nTask name: /root/checker\nSender: /root\nPayload:\n"},
                {"encrypted_content": "gAAAAA-example"}]}}
            command = {"type": "response_item", "payload": {"type": "custom_tool_call", "name": "exec",
                       "input": f"compare {A} {RECEIPTS[A]} and {B} {RECEIPTS[B]}, write {CHECK}"}}

            def save(*events):
                path.write_text("\n".join(json.dumps(event) for event in (meta, *events)) + "\n")

            save(command, delivery)
            with self.assertRaisesRegex(ValueError, "child-owned"):
                pilot.observed_dispatches(parent, sessions, RECEIPTS)
            save(delivery, command)
            self.assertEqual(pilot.observed_dispatches(parent, sessions, RECEIPTS), {"call-checker": CHECK})
            meta["payload"]["source"]["subagent"]["thread_spawn"]["parent_thread_id"] = "elsewhere"
            save(delivery, command)
            with self.assertRaisesRegex(ValueError, "unlinked"):
                pilot.observed_dispatches(parent, sessions, RECEIPTS)


if __name__ == "__main__":
    unittest.main()
