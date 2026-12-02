"""Public native usage commands on two synthetic translation tasks in one coordinator."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from test_task_report import AT, ROOT, TM, row, state, task

sys.path.insert(0, str(ROOT / "plugins/agents-core/lib"))
import task_native_usage as native


PARENT = "0199aaaa-0000-7000-8000-000000000001"
A = "0199aaaa-0000-7000-8000-000000000002"
B = "0199aaaa-0000-7000-8000-000000000003"
DAY = "2026-01-05"


def event(kind, second, **payload):
    return {"type": kind, "timestamp": f"{DAY}T00:00:{second:02}Z", "payload": payload}


def tokens(thread, key, second, n):
    return event("token_usage_record", second, thread_id=thread, response_id=key, usage={
        "input_tokens": n, "cached_input_tokens": n - 1, "cache_write_input_tokens": 0, "output_tokens": 2})


def log(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


class NativeUsage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.repo = home / "repo"
        self.repo.mkdir()
        self.env = dict(os.environ, HOME=str(home), CODEX_HOME=str(home / "codex"), GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q")
        self.git("commit", "--allow-empty", "-qm", "base translation")
        base = self.git("rev-parse", "HEAD").strip()
        self.day = home / "codex/sessions/2026/01/05"
        self.day.mkdir(parents=True)
        self.root_rows = [event("session_meta", 0, id=PARENT, source="cli", cwd=str(self.repo), thread_source="user"),
                          tokens(PARENT, "root", 1, 200)]
        self.children = {}
        for taskid, child, offset, n in (("LOC-001", A, 3, 70), ("LOC-002", B, 10, 90)):
            todos = self.repo / TM / "_todos"
            todos.mkdir(exist_ok=True, parents=True)
            (todos / (taskid + "-F_translation.md")).write_text(task(taskid, "in_progress"))
            run = self.run_dir(taskid)
            run.mkdir(parents=True)
            (run / "state.md").write_text(state(taskid, base, row(1, "implementing"), ""))
            name = self.ok("task", "native-usage", "name", taskid, *self.fields()).strip()
            path = "/root/" + name
            call = "call-" + child
            self.root_rows.extend([
                event("response_item", offset, type="function_call", name="spawn_agent", call_id=call,
                      arguments=json.dumps({"message": "PRIVATE BRIEF", "task_name": name})),
                event("event_msg", offset+1, type="item_completed",
                      item={"type": "SubAgentActivity", "kind": "started", "id": call,
                            "agent_thread_id": child, "agent_path": path}),
                event("event_msg", offset+4, type="item_completed",
                      item={"type": "SubAgentActivity", "kind": "completed", "agent_thread_id": child}),
            ])
            sample = tokens(child, "response-" + child, offset+2, n)
            self.children[child] = [
                event("session_meta", offset+1, id=child, cwd=str(self.repo), source={
                    "subagent": {"thread_spawn": {"parent_thread_id": PARENT, "agent_path": path,
                                                  "agent_role": "reviewer"}}}),
                self.root_rows[1], sample, sample, tokens(child, "later", 25, 1000),
                event("response_item", offset+2, content="PRIVATE OUTPUT"),
                event("response_item", offset+1, type="agent_message", author="/root", recipient=path,
                      content=[{"type": "input_text", "text": f"Message Type: NEW_TASK\nTask name: {path}\nSender: /root\nPayload:\nPRIVATE"}]),
            ]
            log(self.path(child), self.children[child])
        self.root_rows.append(tokens(PARENT, "unrelated", 28, 12))
        log(self.path(PARENT), self.root_rows)

    def fields(self):
        return ("--gate", "phase-1", "--role", "implementer", "--attempt", "1")

    def run_dir(self, taskid):
        return self.repo / TM / "_runs" / taskid

    def path(self, thread):
        return self.day / ("rollout-proof-" + thread + ".jsonl")

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Tester", "-c", "user.email=t@example.invalid",
                                        *args], cwd=self.repo, env=self.env, text=True)

    def cli(self, *args):
        return subprocess.run([str(AT), *args], cwd=self.repo, env=self.env, text=True, capture_output=True)

    def ok(self, *args):
        result = self.cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def record(self, taskid, *flags):
        return self.cli("task", "native-usage", "record", taskid, *self.fields(),
                        "--parent", PARENT, "--parent-date", DAY, *flags)

    @contextmanager
    def rollout_offsets(self, path):
        # A duplicate shares the kernel offset and catches buffered read-ahead too.
        inode = path.stat().st_ino
        fdopen = os.fdopen
        duplicates, offsets = [], []

        def track(fd, *args, **kwargs):
            if os.fstat(fd).st_ino == inode:
                duplicates.append(os.dup(fd))
            return fdopen(fd, *args, **kwargs)

        try:
            with patch.object(os, "fdopen", track):
                yield offsets
        finally:
            for fd in duplicates:
                offsets.append(os.lseek(fd, 0, os.SEEK_CUR))
                os.close(fd)

    def test_native_header_checked_before_first_body_byte(self):
        receipt = dict(gate="phase-1", role="implementer", attempt=1, parent=PARENT, parent_date=DAY)
        child_path = self.children[A][0]["payload"]["source"]["subagent"]["thread_spawn"]["agent_path"]
        def child_source(parent, path):
            return {"source": {"subagent": {"thread_spawn": {"parent_thread_id": parent, "agent_path": path}}}}

        for thread, fields in ((PARENT, {"cwd": "/other"}), (PARENT, {"id": B}),
                               (PARENT, {"source": "other"}), (PARENT, {"parent_thread_id": B}),
                               (A, child_source(B, child_path)), (A, child_source(PARENT, "/root/other")),
                               (A, {"parent_thread_id": B})):
            with self.subTest(thread=thread, fields=fields):
                rows = self.root_rows if thread == PARENT else self.children[A]
                path = self.path(thread)
                header = dict(rows[0], payload={**rows[0]["payload"], **fields})
                log(path, [header, *rows[1:]])
                store = native.Rollouts()
                store.home = Path(self.env["CODEX_HOME"])
                with self.rollout_offsets(path) as offsets, self.assertRaises(ValueError):
                    native.observe(self.repo, "LOC-001", receipt, store)
                log(path, rows)
                self.assertEqual(offsets, [len((json.dumps(header) + "\n").encode())])

    def test_scripted_header_checked_before_read_and_cache_reuse(self):
        header = self.root_rows[0]
        header["payload"].update(source="exec", git={"branch": "translation"})
        path = self.path(PARENT)
        log(path, self.root_rows)
        store = native.Rollouts()
        store.home = Path(self.env["CODEX_HOME"])
        dispatch = dict(context="fresh", dispatch_cwd=str(self.repo), codex_thread_id=PARENT,
                        started=event("", 0)["timestamp"], finished=event("", 2)["timestamp"])
        with self.rollout_offsets(path) as offsets:
            self.assertEqual(store.scripted((self.repo, "other"), dispatch), ({}, False))
        self.assertEqual(offsets, [len((json.dumps(header) + "\n").encode())])
        with self.rollout_offsets(path) as offsets:
            for _ in range(2):
                found, _ = store.scripted((self.repo, "translation"), dispatch)
                self.assertEqual(found["root"][0], 200)
            self.assertEqual(store.scripted((self.repo, "other"), dispatch), ({}, False))
        self.assertEqual(offsets, [path.stat().st_size])

    def test_receipt_report_and_shared_root(self):
        for taskid, child, n in (("LOC-001", A, 70), ("LOC-002", B, 90)):
            self.assertEqual(self.record(taskid).returncode, 0)
            self.assertEqual(self.record(taskid, "--child", child).returncode, 0)
            receipts = list((self.run_dir(taskid) / "native-usage").iterdir())
            self.assertEqual(len(receipts), 1)
            self.assertNotIn("PRIVATE", receipts[0].read_text())
            doctor = self.ok("doctor", "--usage", taskid)
            report = (self.repo / self.ok("task", "report", "--usage", taskid).strip()).read_text()
            for output in (doctor, report):
                self.assertIn("requested implementer, observed role reviewer: responses 1, "
                              f"input {n} (cached subset {n-1})", output)
                self.assertNotIn("PRIVATE", output)
                self.assertNotIn("input 212", output)
        shared = self.ok("task", "native-usage", "shared", "LOC-002", "LOC-001", "LOC-002")
        self.assertEqual(shared.count(PARENT), 1)
        self.assertIn("LOC-001, LOC-002, remaining session responses after named task allocations: responses 2, input 212", shared)

    def test_scripted_coordinator_response_charged_once_for_named_tasks(self):
        self.root_rows[0]["payload"]["source"] = "exec"
        self.root_rows[1] = tokens(PARENT, "scripted", 1, 83)
        log(self.path(PARENT), self.root_rows)
        self.assertEqual(self.record("LOC-001").returncode, 0)
        directory = self.run_dir("LOC-002") / "phase-1/dispatches"
        directory.mkdir(parents=True)
        (directory / "assignment.json").write_text(json.dumps({
            "id": "scripted", "role": "implementer", "provider": "codex", "context": "fresh",
            "codex_thread_id": PARENT, "dispatch_cwd": str(self.repo),
            "started": f"{DAY}T00:00:00Z", "finished": f"{DAY}T00:00:02Z"}))
        paths = self.ok("task", "report", "--usage", "LOC-001", "LOC-002").splitlines()
        reports = "\n".join((self.repo / path).read_text() for path in paths)
        self.assertEqual(reports.count("responses 1, input 83"), 1)
        shared = self.ok("task", "native-usage", "shared", "LOC-001", "LOC-002")
        self.assertIn("responses 1, input 12", shared)
        self.assertNotIn("input 95", shared)
        single = self.ok("task", "native-usage", "shared", "LOC-001")
        self.assertIn("responses 2, input 95", single)
        self.assertIn("outside the named tasks are unknown", single)
        self.root_rows.pop()  # All remaining identified coordinator responses now belong to the scripted window.
        log(self.path(PARENT), self.root_rows)
        self.assertIn("responses 0, input 0", self.ok("task", "native-usage", "shared", "LOC-001", "LOC-002"))

    def test_sibling_delivery_invalidates_verified_child(self):
        self.assertEqual(self.record("LOC-001").returncode, 0)
        path = self.children[A][0]["payload"]["source"]["subagent"]["thread_spawn"]["agent_path"]
        self.children[A].append(event("response_item", 5, type="agent_message", author="/root/sibling", recipient=path,
            content=[{"type": "input_text", "text": "Message Type: MESSAGE\nPayload:\nPRIVATE TASK"}]))
        log(self.path(A), self.children[A])
        self.assertNotEqual(self.record("LOC-001").returncode, 0)
        output = self.ok("doctor", "--usage", "LOC-001")
        self.assertIn("provider link or interval unverified", output)
        self.assertNotIn("input 70", output)

    def test_freeform_call_id_stays_in_provider_log(self):
        call = "PRIVATE CALL CONTENT\npossibly sensitive"
        self.root_rows[2]["payload"]["call_id"] = call
        self.root_rows[3]["payload"]["item"]["id"] = call
        log(self.path(PARENT), self.root_rows)
        self.assertEqual(self.record("LOC-001").returncode, 0)
        receipt = next((self.run_dir("LOC-001") / "native-usage").iterdir())
        text = receipt.read_text()
        self.assertNotIn("PRIVATE", text)
        self.assertEqual(json.loads(text)["call_sha256"], hashlib.sha256(call.encode()).hexdigest())
        self.assertIn("responses 1, input 70", self.ok("doctor", "--usage", "LOC-001"))

    def test_malformed_receipt_does_not_hide_verified_sibling(self):
        self.assertEqual(self.record("LOC-001").returncode, 0)
        (self.run_dir("LOC-001") / "native-usage/0.json").write_text('{"PRIVATE":')
        doctor = self.ok("doctor", "--usage", "LOC-001")
        report = (self.repo / self.ok("task", "report", "--usage", "LOC-001").strip()).read_text()
        for output in (doctor, report):
            self.assertIn("provider link or interval unverified", output)
            self.assertIn("responses 1, input 70", output)
            self.assertNotIn("PRIVATE", output)
        output = self.ok("task", "native-usage", "shared", "LOC-001")
        self.assertIn("input 212", output)
        self.assertIn("Additional coordinator links unknown", output)

    def test_incompatible_owned_child_responses_withheld_across_named_tasks(self):
        for taskid, child, second in (("LOC-001", A, 6), ("LOC-002", B, 13)):
            self.children[child][2:4] = [tokens(child, "duplicate", second, 31)]
            log(self.path(child), self.children[child])
            self.assertEqual(self.record(taskid).returncode, 0)
        paths = self.ok("task", "report", "--usage", "LOC-002", "LOC-001").splitlines()
        for path in paths:
            output = (self.repo / path).read_text()
            self.assertIn("observed role reviewer: responses unknown, input unknown", output)
            self.assertIn("Additional response coverage unknown", output)
            self.assertNotIn("input 31", output)
        self.assertIn("responses 1, input 31", self.ok("doctor", "--usage", "LOC-001"))

    def test_incomplete_receipt_cannot_duplicate_verified_assignment(self):
        self.assertEqual(self.record("LOC-001").returncode, 0)
        dest = self.run_dir("LOC-001") / "native-usage"
        rec = json.loads(next(dest.iterdir()).read_text())
        rec.pop("child")
        (dest / "None.json").write_text(json.dumps(rec))
        report = self.ok("doctor", "--usage", "LOC-001")
        self.assertEqual(report.count("observed role reviewer: responses 1"), 1)
        self.assertIn("usage unknown (provider link", report)

    def test_counterfeit_and_missing_links(self):
        self.assertNotEqual(self.record("LOC-002", "--child", A).returncode, 0)
        self.assertNotEqual(self.record("LOC-001", "--child", "friendly_name").returncode, 0)
        self.assertEqual(self.record("LOC-001").returncode, 0)
        rec = next((self.run_dir("LOC-001") / "native-usage").iterdir())
        other = self.run_dir("LOC-002") / "native-usage"
        other.mkdir()
        (other / rec.name).write_bytes(rec.read_bytes())
        self.assertIn("usage unknown (provider link", self.ok("doctor", "--usage", "LOC-002"))
        self.children[A][0]["payload"]["source"]["subagent"]["thread_spawn"]["parent_thread_id"] = B
        log(self.path(A), self.children[A])
        self.assertIn("usage unknown (provider link", self.ok("doctor", "--usage", "LOC-001"))
        self.assertIn("Coordinator usage unknown", self.ok("task", "native-usage", "shared", "LOC-001", "LOC-002"))

    def test_unknown_when_provider_schema_cannot_prove_ownership(self):
        self.assertIn("no verified native receipts", self.ok("doctor", "--usage", "LOC-001"))
        self.root_rows.append(event("response_item", 5, type="function_call", name="followup_task",
                                    arguments=json.dumps({"target": A})))
        log(self.path(PARENT), self.root_rows)
        self.assertNotEqual(self.record("LOC-001").returncode, 0)
        self.root_rows.pop()
        self.root_rows[4]["payload"]["item"]["kind"] = "unknown"
        log(self.path(PARENT), self.root_rows)
        self.assertNotEqual(self.record("LOC-001").returncode, 0)
        self.assertFalse((self.run_dir("LOC-001") / "native-usage").exists())

    def test_one_provider_start_cannot_claim_two_tasks(self):
        # Even two nominally successful calls cannot share a provider child identity.
        self.root_rows[6]["payload"]["item"]["agent_thread_id"] = A
        log(self.path(PARENT), self.root_rows)
        for taskid in ("LOC-001", "LOC-002"):
            self.assertNotEqual(self.record(taskid).returncode, 0)
            self.assertFalse((self.run_dir(taskid) / "native-usage").exists())

    def test_duplicate_lifecycle_delivery_and_missing_token_ids(self):
        self.root_rows.extend([self.root_rows[2], self.root_rows[3], self.root_rows[4]])
        log(self.path(PARENT), self.root_rows)
        self.children[A] = [self.children[A][0], tokens(A, None, 6, 12)]
        log(self.path(A), self.children[A])
        self.assertEqual(self.record("LOC-001").returncode, 0)
        doctor = self.ok("doctor", "--usage", "LOC-001")
        self.assertIn("observed role reviewer: responses unknown, input unknown", doctor)
        self.assertIn("Additional response coverage unknown", doctor)

    def test_conflicting_role_and_missing_usage_fields(self):
        rows = self.children[A]
        rows[0]["payload"]["agent_role"] = "implementer"
        rows[2]["payload"]["usage"]["cached_input_tokens"] = 100
        rows.append(tokens(A, None, 6, 32))
        log(self.path(A), rows)
        self.assertEqual(self.record("LOC-001").returncode, 0)
        doctor = self.ok("doctor", "--usage", "LOC-001")
        self.assertIn("observed role unknown: responses 1, input 70 (cached subset unknown)", doctor)
        self.assertIn("Additional response coverage unknown", doctor)

    def test_rosters_and_provider_files_reject_links(self):
        path = self.path(A)
        moved = path.with_suffix(".elsewhere")
        path.rename(moved)
        path.symlink_to(moved)
        self.assertNotEqual(self.record("LOC-001").returncode, 0)
        path.unlink()
        moved.rename(path)
        outside = self.repo.parent / "outside"
        outside.mkdir()
        (self.run_dir("LOC-001") / "native-usage").symlink_to(outside, target_is_directory=True)
        self.assertNotEqual(self.record("LOC-001").returncode, 0)
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
