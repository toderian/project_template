"""Synthetic transcript projections based on Claude Code 2.1.334's persisted boundary format."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/agents-core/lib"))
from task_usage_compaction import ClaudeCompactions


class ClaudeCompactionMeasurements(unittest.TestCase):
    def setUp(self):
        self.tracker = ClaudeCompactions()
        self.event = {"id": "receipt", "role": "reviewer", "claude_session_id": "session", "dispatch_cwd": "/repo"}

    def row(self, when, kind, uuid, parent=None, **extra):
        row = dict(type=kind, uuid=uuid, parentUuid=parent, sessionId="session", cwd="/repo", isSidechain=False)
        row.update(extra)
        self.tracker.observe(self.event, row, when, 1, 100)

    def boundary(self, when=2, uuid="b", **metadata):
        self.row(when, "system", uuid, subtype="compact_boundary", compactMetadata=metadata)

    def reply(self, when, parent, mid="r", rid="q", tokens=19, **extra):
        self.row(when, "assistant", "a" + mid, parent, message={"role": "assistant", "id": mid},
                 requestId=rid, **extra)
        self.tracker.confirm("receipt", (mid, rid), tokens)

    def test_auto_and_manual_boundaries_with_attachments_and_duplicate(self):
        for _ in range(2):
            self.boundary(trigger="auto", preTokens=72, postTokens=30)
        self.row(3, "user", "summary", "b")
        self.row(4, "attachment", "hook", "summary")
        self.reply(5, "hook", tokens=60)
        self.boundary(10, "manual", trigger="manual", preTokens=67)
        self.assertEqual(self.tracker.lines(), [
            "Claude compaction (reviewer, auto): boundary-reported context 72 tokens before, 30 tokens after; "
            "next request input 60 tokens.",
            "Claude compaction (reviewer, manual): boundary-reported context 67 tokens before, unknown tokens after; "
            "next request input unknown tokens."])

    def test_first_unlinked_response_cannot_be_replaced_by_a_later_measurable_one(self):
        self.boundary(trigger="manual", preTokens=0, postTokens=True)
        self.reply(3, "unrelated")
        self.reply(4, "b", "later", "later-query")
        self.assertIn("0 tokens before, unknown tokens after; next request input unknown", self.tracker.lines()[0])

    def test_foreign_sidechain_window_and_missing_provenance(self):
        self.row(2, "system", "elsewhere", sessionId="foreign", subtype="compact_boundary",
                 compactMetadata={"trigger": "manual", "preTokens": 999})
        self.boundary(0, "earlier", preTokens=800)
        self.boundary(trigger="auto", preTokens=40, postTokens=2)
        self.reply(3, "b", "side", "x", 999, isSidechain=True)
        self.reply(4, "b", "unknown", "y", 888, sessionId=None)
        self.reply(5, "b", tokens=777)
        self.assertEqual(len(self.tracker.lines()), 1)
        self.assertIn("40 tokens before, 2 tokens after; next request input unknown", self.tracker.lines()[0])

    def test_ambiguous_marker_or_response_does_not_get_an_owner(self):
        self.boundary(trigger="auto", preTokens=40)
        self.boundary(trigger="auto", preTokens=41)
        self.assertEqual(self.tracker.lines(), ["Claude compaction measurements unknown for 1 ambiguous boundary ID(s)."])
        self.event["id"] = "overlap"
        self.boundary(trigger="auto", preTokens=40)
        self.assertEqual(self.tracker.lines(), ["Claude compaction measurements unknown for 1 ambiguous boundary ID(s)."])

    def test_unconfirmed_or_tied_distinct_requests_leave_next_unknown(self):
        self.boundary(trigger="manual")
        self.row(4, "assistant", "a", "b", message={"role": "assistant", "id": "a"}, requestId="q")
        self.assertIn("next request input unknown", self.tracker.lines()[0])
        self.tracker.confirm("receipt", ("a", "q"), 21)
        self.reply(4, "b", "other", "other-request")
        self.assertIn("next request input unknown", self.tracker.lines()[0])

    def test_colliding_foreign_ancestor_is_excluded_in_either_order(self):
        for ordering in ((False, True), (True, False)):
            self.tracker = ClaudeCompactions()
            self.boundary(trigger="auto", preTokens=72)
            for foreign in ordering:
                self.row(3, "user", "summary", "b", isSidechain=foreign)
            self.reply(5, "summary", tokens=35)
            self.assertIn("next request input unknown", self.tracker.lines()[0])

    def test_no_boundary_does_not_report_zero(self):
        self.assertEqual(self.tracker.lines(), ["Claude compaction measurements unknown (no verified boundary)."])

    def test_api_error_blocks_next_measurement_and_later_resume_does_not_taint_boundary(self):
        self.boundary(trigger="auto", preTokens=72)
        self.row(3, "assistant", "error", "b", isApiErrorMessage=True,
                 message={"model": "<synthetic>", "role": "assistant"})
        self.reply(4, "error", tokens=47)
        self.boundary(101, "b", trigger="auto", preTokens=99)
        self.assertIn("72 tokens before, unknown tokens after; next request input unknown", self.tracker.lines()[0])


if __name__ == "__main__":
    unittest.main()
