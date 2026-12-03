#!/usr/bin/env python3
"""Replay native maintenance observations beside a disposable watcher with fake workers."""
import fcntl
import json
import multiprocessing
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import test_sup_flow as fixture
import review_policy
import sup
import sup_digest
import sup_state as state
import sup_workers
import task_lanes
import task_objective
import task_provider_profile


class FixtureObservation:
    """Observe only Flow.maintenance_queue's fixed fake guide and catalog. Has no start operation."""

    def __init__(self, grant):
        # The owner grant is a separate input. Never recover membership from the last observation.
        saved = json.loads(grant.read_text())
        self.hub = Path(saved["scope"]["checkout"])
        self.scope = saved["scope"]
        self.accepted = saved["accepted"]
        self.base = saved["revision"]
        receipt = grant.parent / "launched.json"
        self.launch = json.loads(receipt.read_text()) if receipt.exists() else {}

    def owner_hold(self, task):
        open_rows = {q["id"]: q for q in state.queue("p") if q["task"] == task}
        questions = {}
        for row in state.owner_waiting("p"):
            if row["task"] != task:
                continue
            # Older escalations may have a separate row pointing to the same open worker question.
            linked = open_rows.get(row.get("q"))
            question = linked if linked and linked["source"] == "worker" else row
            qid = question["id"]
            text = "".join(ch if ch.isprintable() else " " for ch in question["question"])
            questions[qid] = " ".join(text.split()) or "Owner question " + qid
        if questions:
            return ("held", " | ".join(questions.values()),
                    " | ".join("owner answer " + qid for qid in questions))

    def observe(self, identity):
        """Read only the two known content fixtures. No command from a task file is executed."""
        task = identity["task"]
        if any(identity[k] != v for k, v in self.scope.items()):
            return "unknown", "externally owned", "unknown"

        path = Path("docs/tasks_manager/_todos", task + "-F_x.md")
        mode, accepted = review_policy.file_content(self.hub, str(path), self.base)
        if mode != "100644" or not accepted:
            return "unknown", "accepted task declaration missing", "unknown"
        task_path = self.hub / path
        spec = accepted.decode().splitlines()
        parsed = sup._brief().parse_task(task, task_path, lines=spec)
        doc = parsed.meta.get("Maintenance scope") == "documentation"
        target = "docs/guides/quick-start.md" if doc else "locales/fr.json"
        if (parsed.meta.get("Maintenance scope") not in ("translation", "documentation")
                or len(parsed.phases) != 1 or task_lanes.fence(parsed, 1) != [target]
                or [line for line in spec if "Checks:" in line] != [f"- Checks: `test -s {target}`"]
                or not task_provider_profile.eligible_content(doc, *review_policy.file_content(self.hub, target, self.base))):
            return "unknown", "fixture admission refused", "unknown"

        worker = state.worker_for("p", task=task)
        if state.landed("p", task, self.hub):
            archived = sup.archived_file(self.hub, task, "main")
            evidence = review_policy.file_content(self.hub, archived, "main") if archived else (None, None)
            landing = fixture.git(self.hub, "log", "main", "--format=%H", f"--grep=^Archive: refs/archive/task/{task}$").splitlines()
            # Check the merged blob at the fixture's unique landing, even after another task edits it.
            if (len(landing) != 1 or not task_provider_profile.eligible_content(
                    doc, *review_policy.file_content(self.hub, target, landing[0]))
                    or b"- [ ]" not in accepted or evidence != ("100644", accepted.replace(b"- [ ]", b"- [x]"))):
                return "unknown", "closeout evidence incomplete", "unknown"
            if hold := self.owner_hold(task):
                return hold
            if (not any(w["task"] == task for w in state.live_workers("p"))
                    and not any(q["task"] == task for q in state.queue("p"))):
                return "closed", "archived and landed", "none"
            return "unknown", "closeout evidence incomplete", "unknown"

        if self.launch.get("identity") == identity and (
                not worker or worker["session"] not in (self.launch["reservation"], self.launch["session"])):
            return "unknown", "unacknowledged reservation " + self.launch["reservation"], "unknown"
        if not task_path.is_file() or task_path.read_bytes() != accepted:
            return "unknown", "accepted task declaration changed or missing", "unknown"
        if (not task_provider_profile.eligible_content(doc, *review_policy.file_content(self.hub, target, None))
                or sup.readiness(parsed, task_path)):
            return "unknown", "fixture admission refused", "unknown"
        if hold := self.owner_hold(task):
            return hold
        if worker:
            if worker["state"] == "starting":
                return "unknown", "unacknowledged reservation " + worker["session"], "unknown"
            waiting = worker.get("waiting_for")
            if worker["state"] == "waiting" and waiting and state.need_open("p", task, waiting):
                return "held", "awaiting resource " + waiting, "grant " + waiting + " (no verified wake)"
            if worker["state"] == "running":
                return "running", worker["session"], "worker return " + worker["session"]
            if worker["state"] == "done" and sup_digest.closed_out(self.hub, task):
                return "held", "worker returned, landing pending", "landing " + task + " (no verified wake)"
            return "unknown", "unreconciled worker " + worker["session"], "unknown"
        if task_objective.is_exhausted(self.hub, task, "phase-1"):
            return "held", "phase-1 repair budget exhausted", "owner authorizes repair extension"
        blockers = sup_workers._blockers("p", self.hub, task)
        if blockers:
            return "held", "depends on " + ", ".join(blockers), "landing " + ", ".join(blockers) + " (no verified wake)"
        if refusal := sup_workers._refusal("p", task):
            return "held", refusal, "slot release (no verified wake)" if "cap" in refusal else "unknown"
        return "ready", "admitted fixture work", "no verified wake"

    def record(self, checkpoint, clock):
        with state.locked("p"):
            rows = []
            for identity in self.accepted:
                status, reason, wake = self.observe(identity)
                rows.append(dict(**identity, state=status, reason=reason, wake=wake))
            snapshot = dict(schema_version=1, **self.scope, observed_at=clock.isoformat(),
                            valid_until=(clock + timedelta(minutes=5)).isoformat(),
                            accepted=self.accepted, rows=rows)
            state.write_json(checkpoint, snapshot)


def record_fixture(grant, checkpoint, clock):
    FixtureObservation(grant).record(checkpoint, clock)


class MaintenanceReturn(unittest.TestCase):
    def setUp(self):
        self.flow = fixture.Flow()
        self.flow.setUp()
        self.addCleanup(self.flow.doCleanups)
        self.accepted = self.flow.maintenance_queue()
        self.hub = self.flow.hub
        self.grant = self.flow.tmp / "owner-grant.json"
        self.checkpoint = self.flow.tmp / "maintenance.json"
        self.clock = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
        self.save_grant()

    def save_grant(self):
        scope = dict(profile="p", owner="editor", checkout=str(self.hub))
        state.write_json(self.grant, dict(scope=scope, accepted=self.accepted,
                                          revision=fixture.git(self.hub, "rev-parse", "HEAD")))

    def record(self):
        record_fixture(self.grant, self.checkpoint, self.clock)
        self.clock += timedelta(seconds=1)
        return json.loads(self.checkpoint.read_text())["rows"]

    def watch(self):
        return self.flow.at("watch", "once", "--no-tick").stdout.splitlines()

    def finish(self, task):
        row = state.worker_for("p", task=task)
        self.flow.close_out(task, Path(row["cwd"]))
        self.flow.worker_done(row)

    def test_return_full_cap_and_closed_set(self):
        a, b, c, d, e = (r["task"] for r in self.accepted)
        rows = self.record()
        self.assertEqual([r["state"] for r in rows], ["held", "held", "ready", "held", "unknown"])
        self.assertEqual(rows[0]["wake"], "owner answer Q1")
        # A's owner-only footer cannot account for this independently ready catalog.
        self.assertEqual([r["task"] for r in rows if r["state"] == "ready"], [c])
        self.assertIn(b, rows[3]["reason"])
        self.assertEqual((rows[4]["task"], rows[4]["owner"]), (e, "other-editor"))
        # The waiting wording worker owns the only slot. Every remaining owned row has a concrete hold.
        self.flow.at("cap", "1")
        held = self.record()
        self.assertEqual([r["state"] for r in held[:-1]], ["held"] * 4)
        self.assertIn("cap", held[2]["reason"])
        self.flow.at("cap", "2")
        self.assertEqual(self.watch(), ["started " + c, "landed " + b])
        self.assertEqual([r["state"] for r in self.record()], ["held", "closed", "running", "held", "unknown"])
        self.finish(c)
        self.assertEqual(self.watch(), ["started " + d, "landed " + c])
        self.finish(d)
        self.watch()
        self.flow.at("answer", "Q1", "Guide", "--owner")
        self.finish(a)
        self.watch()
        self.assertEqual([r["state"] for r in self.record()], ["closed"] * 4 + ["unknown"])
        self.assertEqual(state.workers("other"), [])

    def test_landed_archive_must_cover_the_original_checklist(self):
        task = self.accepted[1]["task"]
        self.flow.at("land", task)
        self.assertEqual(self.record()[1]["state"], "closed")
        archive = self.hub / sup.archived_file(self.hub, task, "main")
        original = archive.read_text()
        variants = {
            "missing checklist": "# Archived\n",
            "different criterion": original.replace("- [x] works", "- [x] other criterion"),
            "different scope": original.replace("Maintenance scope | documentation", "Maintenance scope | translation"),
        }
        for label, changed in variants.items():
            with self.subTest(archive=label):
                self.assertNotEqual(changed, original)
                archive.write_text(changed)
                fixture.git(self.hub, "commit", "-qam", "Fixture with missing accepted checklist evidence")
                self.assertEqual(self.record()[1]["state"], "unknown")
        archive.write_text(original)
        fixture.git(self.hub, "commit", "-qam", "Restore accepted checklist")
        self.assertEqual(self.record()[1]["state"], "closed")

    def public_status(self):
        record_fixture(self.grant, self.checkpoint, datetime.now(timezone.utc) - timedelta(seconds=1))
        return json.loads(self.flow.at("status", "--maintenance-snapshot", str(self.checkpoint), "--json").stdout)

    def test_empty_landed_catalog_cannot_complete_accepted_set(self):
        catalog = self.accepted[2]
        self.watch()
        target = "locales/fr.json"
        worker = state.worker_for("p", task=catalog["task"])
        (Path(worker["cwd"]) / target).write_bytes(b"")
        self.finish(catalog["task"])
        self.watch()
        self.assertEqual(review_policy.file_content(self.hub, target, "main"), ("100644", b""))
        grant = json.loads(self.grant.read_text())
        state.write_json(self.grant, dict(grant, accepted=[catalog]))
        for repaired_later in (False, True):
            with self.subTest(repaired_later=repaired_later):
                if repaired_later:
                    (self.hub / target).write_text('{"save":"Enregistrer"}\n')
                    fixture.git(self.hub, "commit", "-qam", "Later unrelated catalog correction")
                result = self.public_status()
                self.assertEqual((result["state"], result["rows"][0]["state"]), ("unknown", "unknown"))

    def test_standalone_and_multiple_linked_owner_questions(self):
        a, b, c, d, _ = self.accepted
        self.flow.at("land", b["task"])
        text = "Approve wording?\nUse Save\tor Keep."
        for _ in range(2):
            self.assertEqual(self.flow.at("escalate", text, "--task", c["task"], "--blocking").stdout.strip(), "Q2")
        with self.subTest(standalone=True):
            rows = self.public_status()["rows"]
            self.assertEqual((rows[2]["state"], rows[2]["reason"], rows[2]["wake"]),
                             ("held", "Approve wording? Use Save or Keep.", "owner answer Q2"))
            self.assertEqual(rows[3]["state"], "ready")
        second = "Choose\x07guide heading"
        worker = state.worker_for("p", task=a["task"])
        self.flow.at("ask", second, env={"AGENTS_SUP_TASK": a["task"], "CLAUDE_CODE_SESSION_ID": worker["session"]})
        self.flow.at("escalate", second, "--task", a["task"], "--q", "Q3", "--blocking")
        # A legacy escalation points to the same worker question and accepts the same answer.
        with state.locked("p"):
            state.queue_add("p", a["task"], "Escalation of guide heading", source="sup", q="Q3")
        result = self.public_status()
        self.assertEqual([r["state"] for r in result["rows"]], ["held", "closed", "held", "ready", "unknown"])
        self.assertEqual(result["state"], "active")
        held = result["rows"][0]
        self.assertEqual(held["wake"].split(" | "), ["owner answer Q1", "owner answer Q3"])
        self.assertEqual(held["reason"].split(" | "), ["Choose published wording", "Choose guide heading"])
        self.assertEqual(result["rows"][3]["task"], d["task"])
        # A question without printable text still has a specific answer ID.
        qid = self.flow.at("escalate", "\x07", "--task", c["task"], "--blocking").stdout.strip()
        result = self.public_status()
        self.assertEqual(result["state"], "active")
        held = result["rows"][2]
        self.assertEqual(held["reason"].split(" | "), ["Approve wording? Use Save or Keep.", "Owner question " + qid])
        self.assertEqual(held["wake"].split(" | "), ["owner answer Q2", "owner answer " + qid])

    def test_changed_command_and_owner_collision_stay_out_of_eligibility(self):
        a, b, c, d, e = self.accepted
        self.flow.at("land", b["task"])
        file = self.hub / f"docs/tasks_manager/_todos/{c['task']}-F_x.md"
        file.write_text(file.read_text().replace("test -s", "arbitrary-command"))
        drift = self.record()
        self.assertEqual(drift[2]["reason"], "accepted task declaration changed or missing")
        fixture.git(self.hub, "add", str(file))
        fixture.git(self.hub, "commit", "-qm", "Fixture request with an unsupported check")
        # A visible external catalog has the same ID as the accepted translation.
        self.accepted.append(dict(e, task=c["task"]))
        self.accepted.append(dict(c, owner="other-editor"))
        self.save_grant()
        calls = self.flow.claude_calls()
        rows = self.record()
        self.assertEqual(self.flow.claude_calls(), calls)
        self.assertEqual((rows[2]["state"], rows[2]["reason"]), ("unknown", "fixture admission refused"))
        self.assertEqual([r["task"] for r in rows if r["state"] == "ready"], [d["task"]])
        self.assertEqual([r["reason"] for r in rows[4:]], ["externally owned"] * 3)
        self.assertNotIn("LOC-006", [r["task"] for r in rows])
        self.assertEqual([q["id"] for q in state.queue("p")], ["Q1"])

    def test_resource_wait_and_exhausted_repair_have_distinct_evidence(self):
        _, _, c, d, _ = (r["task"] for r in self.accepted)
        self.watch()
        worker = state.worker_for("p", task=c)
        self.flow.at("need", "catalog-proof", "--minutes", "5",
                     env={"AGENTS_SUP_TASK": c, "CLAUDE_CODE_SESSION_ID": worker["session"]})
        task_objective.reserve(self.hub, d, "phase-1", 1, "fix-1")
        task_objective.exhaust(self.hub, d, "phase-1", 1)
        rows = self.record()
        self.assertEqual((rows[2]["state"], rows[2]["reason"]), ("held", "awaiting resource catalog-proof"))
        self.assertEqual(rows[2]["wake"], "grant catalog-proof (no verified wake)")
        self.assertEqual(rows[3]["reason"], "phase-1 repair budget exhausted")
        self.assertEqual(rows[3]["wake"], "owner authorizes repair extension")

    def test_repeated_return_while_watcher_awaits_acknowledgement(self):
        _, b, c, _, _ = (r["task"] for r in self.accepted)
        fake = self.flow.tmp / "claude"
        marker = self.flow.tmp / "launched.json"
        gate = self.flow.tmp / "ack.lock"
        # Pause the fake after creating its session but before acknowledging its identity to the watcher.
        where = '    print("backgrounded'
        script = fake.read_text()
        self.assertEqual(script.count(where), 1)
        fake.write_text(script.replace(where,
            '    import fcntl\n'
            '    rows = json.load(open(d + "/sup/p/workers.json"))\n'
            '    row, = [r for r in rows if r["state"] == "starting"]\n'
            '    grant = json.load(open(d + "/owner-grant.json"))\n'
            '    receipt = dict(identity=dict(grant["scope"], task=row["task"]), reservation=row["session"], session=sid)\n'
            '    with open(d + "/launch.tmp", "w") as out: json.dump(receipt, out)\n'
            '    os.replace(d + "/launch.tmp", d + "/launched.json")\n'
            '    with open(d + "/ack.lock") as gate: fcntl.flock(gate, fcntl.LOCK_SH)\n' + where))
        with ThreadPoolExecutor(max_workers=1) as pool, gate.open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            watching = pool.submit(self.watch)
            deadline = time.monotonic() + 10
            while not marker.exists() and not watching.done() and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(marker.exists())
            starting = state.worker_for("p", task=c)
            reserved = starting["session"]
            pending = self.record()[2]
            self.assertEqual((pending["state"], pending["wake"]), ("unknown", "unknown"))
            self.assertIn(reserved, pending["reason"])
            # A second full watcher pass sees the intact reservation while the first still awaits its ACK.
            self.flow.worker_done(state.worker_for("p", task=b))
            self.assertEqual(self.watch(), ["landed " + b])
            self.assertFalse(watching.done())
            self.assertEqual(state.worker_for("p", task=c)["session"], reserved)
            # Replay loss of the transient starting row. A missing row cannot settle the launch receipt.
            with state.locked("p"):
                state.drop_worker("p", reserved)
            # Resume the passive coordinator in a fresh interpreter, using only the original grant and disk.
            restarted = multiprocessing.get_context("spawn").Process(
                target=record_fixture, args=(self.grant, self.checkpoint, self.clock))
            restarted.start()
            restarted.join(10)
            try:
                self.assertEqual(restarted.exitcode, 0)
            finally:
                if restarted.is_alive():
                    restarted.terminate()
                    restarted.join()
            resumed = json.loads(self.checkpoint.read_text())
            self.assertEqual(resumed["rows"][2], pending)
            self.assertEqual(resumed["observed_at"], self.clock.isoformat())
            # Return to the intact reservation to exercise the separately observed successful acknowledgement.
            with state.locked("p"):
                state.set_worker("p", **starting)
            fcntl.flock(lock, fcntl.LOCK_UN)
            self.assertEqual(watching.result(), ["started " + c])
        actual = json.loads(marker.read_text())["session"]
        self.assertEqual(self.record()[2]["reason"], actual)
        self.assertEqual([w["session"] for w in state.workers("p") if w["task"] == c], [actual])
        self.assertEqual([e["session"] for e in state.events_since("p", 0)
                          if e.get("task") == c and e["kind"] == "started"], [actual])
        self.watch()
        starts = [call["task"] for call in self.flow.claude_calls() if call["argv"][0] == "--bg"]
        self.assertEqual(starts.count(c), 1)
        self.assertFalse(any("-p" in call["argv"] for call in self.flow.claude_calls()))


if __name__ == "__main__":
    unittest.main()
