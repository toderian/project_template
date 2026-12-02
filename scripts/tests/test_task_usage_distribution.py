"""Offline tests for request input distributions."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/agents-core/lib"))
from task_usage_distribution import request_input_distribution


class RequestInputDistribution(unittest.TestCase):
    def test_nearest_rank_for_even_and_odd_sizes(self):
        for size, median, high in [(2, 1, 2), (20, 10, 19), (21, 11, 20)]:
            with self.subTest(size=size):
                result = request_input_distribution("Codex", "reviewer", range(size, 0, -1))
                self.assertIn(f"p50 {median}, p95 {high}", result)
                self.assertIn(f"{size}/{size} identified responses", result)

    def test_single_zero_input_and_partial_coverage(self):
        result = request_input_distribution("Claude", "reviewer", [None, 0, -8, 2.5, True])
        self.assertIn("Observed request input tokens (Claude, reviewer): p50 0, p95 0", result)
        self.assertIn("1/5 identified responses", result)

    def test_no_observed_inputs_yields_unknown(self):
        for values in ([], [None, None]):
            with self.subTest(values=values):
                result = request_input_distribution("Codex", "implementer", values)
                self.assertIn("p50 unknown, p95 unknown", result)
                self.assertIn(f"0/{len(values)} identified responses", result)


if __name__ == "__main__":
    unittest.main()
