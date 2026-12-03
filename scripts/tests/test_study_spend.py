"""Offline monetary guard checks. All positive prices and charges here are synthetic."""
import json
import multiprocessing
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
LIVE = ROOT / "scripts/tests/live"
PILOT = LIVE / "review-convergence-pilot.py"
sys.path[:0] = [str(LIVE), str(ROOT / "plugins/agents-core/lib")]
from study_spend import SpendRefused, StudySpend, nanodollars


def crash_during_fake_call(directory, key, start):
    start.wait(5)
    try:
        StudySpend(directory, "0.25").reserve(key, "0.25")
    except SpendRefused:
        return
    (directory.parent / (key + ".called")).touch()
    os._exit(23)


class StudyBudget(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.directory = self.root / "shared"
        self.budget = StudySpend(self.directory, "0.25")

    def test_competing_translations_and_restart(self):
        start = multiprocessing.Event()
        jobs = [multiprocessing.Process(target=crash_during_fake_call, args=(self.directory, job, start))
                for job in ("fr", "it")]
        for job in jobs:
            job.start()
        start.set()
        for job in jobs:
            job.join(10)
        self.assertEqual(sorted(job.exitcode for job in jobs), [0, 23])
        called, = self.root.glob("*.called")
        self.assertEqual(self.budget.balance(), (250_000_000, 0))
        for key in (called.stem, "third"):
            with self.assertRaises(SpendRefused):
                self.budget.reserve(key, "0.25")
        self.budget.settle(called.stem, "0.125000001")
        self.budget.settle(called.stem, "0.125000001")
        self.assertEqual(self.budget.balance(), (0, 125_000_001))
        with self.assertRaisesRegex(SpendRefused, "already reserved or settled"):
            self.budget.reserve(called.stem, "0.01")
        with self.assertRaises(SpendRefused):
            self.budget.settle(called.stem, "0.125")
        with self.assertRaises(SpendRefused):
            self.budget.reserve("high", "0.125")
        self.budget.reserve("exact", "0.124999999")
        self.assertEqual(self.budget.balance(), (124_999_999, 125_000_001))
        with self.assertRaises(SpendRefused):
            StudySpend(self.directory, "999").reserve("new", "0.01")

    def test_unknown_charges_and_overruns(self):
        self.budget.reserve("fr", "0.01")
        with self.assertRaises(SpendRefused):
            self.budget.settle("fr", None)
        self.assertEqual(self.budget.balance(), (10_000_000, 0))
        self.budget.settle("fr", "0.011")
        self.assertEqual(self.budget.balance(), (0, 11_000_000))
        with self.assertRaisesRegex(SpendRefused, "exceeded"):
            self.budget.reserve("it", "0.01")

    def test_malformed_inputs_and_deleted_ledger_fail_closed(self):
        with self.assertRaisesRegex(SpendRefused, "ceiling is zero"):
            StudySpend(self.directory, "0").reserve("paid", "0.01")
        for price in ("0.0000000001", "nan", "inf", "1e-4", "-1", 0.1, True):
            with self.subTest(price=price), self.assertRaises(SpendRefused):
                nanodollars(price)
        with self.assertRaises(SpendRefused):
            self.budget.reserve("no-bound", None)
        self.assertFalse(self.directory.exists())
        self.budget.reserve("once", "0.10")
        self.assertEqual(self.directory.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.budget.path.stat().st_mode & 0o777, 0o600)
        self.budget.path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.budget.reserve("again", "0.10")

    def cli(self, *args):
        return subprocess.run([sys.executable, str(PILOT), "--hub", str(self.root / "hub"),
                               "--code", str(self.root / "code"), "--solo", str(self.root / "solo"),
                               "--code-slug", "docs", *args], cwd=self.root, text=True, capture_output=True,
                              env={**os.environ, "HOME": str(self.root), "PATH": str(self.root) + ":" + os.defpath,
                                   "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}, timeout=120)

    def test_paid_cli_switches_refuse_before_clone_or_launch(self):
        for switch in (["--execute"], ["--native"], ["--execute", "--native"]):
            for cap, message in (("0", "ceiling is zero"), ("0.75", "no verified upper bound")):
                with self.subTest(switch=switch, ceiling=cap):
                    result = self.cli("--spend-ceiling-usd", cap, *switch)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(message, result.stderr)
                    self.assertEqual(list(self.root.iterdir()), [])

    def test_zero_ceiling_allows_shadow_replay(self):
        for runtime in ("codex", "claude"):
            stub = self.root / runtime
            stub.write_text("#!/bin/sh\ntouch \"$HOME/model-called\"\nexit 1\n")
            stub.chmod(0o700)
        for name in ("hub", "solo", "code"):
            repo = self.root / name
            repo.mkdir()
            (repo / "README.md").write_text("Translation glossary\n")
            if name == "hub":
                (repo / ".config").mkdir()
                (repo / ".config/repos.project.md").write_text(
                    "| Repo | Required | Role | Default branch | Integration branch | Work mode |\n"
                    "|---|---|---|---|---|---|\n| docs | yes | documentation | main | main | worktree |\n")
            for cmd in (["init", "-qb", "main"], ["add", "."], ["commit", "-qm", "base"]):
                subprocess.run(["git", "-c", "user.name=Tester", "-c", "user.email=t@example.invalid", *cmd],
                               cwd=repo, check=True)
        result = self.cli("--spend-ceiling-usd", "0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["shadow_model_dispatches"], 0)
        self.assertFalse((self.root / "model-called").exists())


if __name__ == "__main__":
    unittest.main()
