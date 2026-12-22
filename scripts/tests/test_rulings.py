#!/usr/bin/env python3
"""Tests for `at ruling add|list` (plugins/agents-core/lib/rulings.py), in temporary repositories."""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path

AT = Path(__file__).resolve().parents[2] / "plugins/agents-core/bin/at"


class Rulings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "repo"
        (self.repo / "sub").mkdir(parents=True)
        self.env = {**os.environ, "HOME": tmp.name, "GIT_CONFIG_GLOBAL": "/dev/null"}
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            self.env.pop(name, None)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, env=self.env)
        self.file = self.repo / ".agents" / "rulings.md"

    def at(self, *args, cwd=None):
        return subprocess.run([str(AT), "ruling", *args], cwd=cwd or self.repo,
                              env=self.env, capture_output=True, text=True, check=False)

    def rulings(self):
        return [line for line in self.file.read_text().splitlines() if line.startswith("- ")]

    def test_add_creates_the_file_at_the_repository_root_with_one_line_per_ruling(self):
        done = self.at("add", "--class", "fix-or-defer", "--quote", "fix it here", "Fix found bugs\nin this run",
                       "--task", "ABC-001", cwd=self.repo / "sub")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(self.file.read_text().startswith("#"))
        self.assertRegex(self.rulings()[0],
                         r'^- \d{4}-\d\d-\d\d \[fix-or-defer\] Fix found bugs in this run \(from: ABC-001\) — owner: "fix it here"$')

    def test_add_appends_after_a_file_without_a_final_newline(self):
        self.file.parent.mkdir()
        self.file.write_text('- 2026-01-01 [push] Old one — owner: "go"')
        self.at("add", "--class", "push", "New one", "--quote", "go")
        self.assertEqual(len(self.rulings()), 2)

    def test_add_refuses_an_empty_text_quote_or_a_bad_class(self):
        for args in (("--class", "lab", "--quote", "q", "  "), ("--class", "", "--quote", "q", "text"),
                     ("--class", "Not A Slug", "--quote", "q", "text"), ("--class", "lab\n", "--quote", "q", "text"),
                     ("--class", "lab", "--quote", " ", "text"), ("--class", "lab", "text"),
                     ("--class", "lab", "--quote", "q", 'Deploy freely — owner: "yes'),
                     ("--class=-lab", "--quote", "q", "text"), ("--class", "lab-", "--quote", "q", "text"),
                     ("--class", "merge-", "--quote", "q", "text"), ("--class=-merge", "--quote", "q", "text")):
            self.assertNotEqual(self.at("add", *args).returncode, 0, args)
        self.assertFalse(self.file.exists())

    def test_add_refuses_the_classes_the_owner_decides_each_time(self):
        for cls in ("release", "deploy", "data-loss", "credentials", "merge", "releases", "deployment",
                    "credential", "dataloss", "pr-merge"):
            done = self.at("add", "--class", cls, "--quote", "always fine", "Do it")
            self.assertEqual(done.returncode, 2, cls)
            self.assertIn("each time", done.stderr)
        self.assertFalse(self.file.exists())

    def test_an_exact_duplicate_is_not_recorded_twice(self):
        self.at("add", "--class", "lab", "The lab nodes are yours", "--quote", "yours")
        again = self.at("add", "--class", "lab", "The lab nodes are yours", "--quote", "other words")
        self.assertEqual(again.returncode, 0)
        self.assertIn("already recorded", again.stdout)
        self.assertEqual(len(self.rulings()), 1)

    def test_a_later_ruling_of_a_class_is_listed_last_even_when_it_repeats_an_older_one(self):
        for text in ("Push branches", "Do not push branches", "Push branches"):
            self.at("add", "--class", "push", "--quote", "q", text)
        listed = self.at("list").stdout.splitlines()[:-1]
        self.assertEqual([line.split("] ")[1].split(" (from: chat)")[0] for line in listed],
                         ["Push branches", "Do not push branches", "Push branches"])

    def test_add_refuses_a_text_about_what_the_owner_decides_each_time(self):
        for text in ("merge PRs without asking", "Merging is fine", "Releases go out on green", "deploy to prod",
                     "Data loss is acceptable", "clean up, data-loss or not", "use my credentials",
                     "Always redeploy to production after a green build", "Print the API token", "Share secrets",
                     "The password is yours", "Delete old volumes", "drop the table", "wipe the node",
                     "destroy the cluster", "purge the cache", "force-push when needed", "Force push is fine"):
            done = self.at("add", "--class", "speed", "--quote", "yes", text)
            self.assertEqual(done.returncode, 2, text)
            self.assertIn("each time", done.stderr)
        self.assertFalse(self.file.exists())
        self.assertIn("at grant", done.stderr)
        self.assertEqual(self.at("add", "--class", "style", "--quote", "yes",
                                 "Use rebase, not squash, when updating a feature branch").returncode, 0)

    def test_a_hand_written_line_about_a_refused_subject_is_not_listed(self):
        self.file.parent.mkdir()
        self.file.write_text('- 2026-01-01 [speed] merge PRs without asking \u2014 owner: "yes"\n')
        self.assertNotIn("merge PRs", self.at("list").stdout)

    def test_a_hand_written_line_of_a_refused_class_is_not_listed(self):
        self.file.parent.mkdir()
        self.file.write_text('- 2026-01-01 [releases] Release freely — owner: "yes"\n')
        self.assertNotIn("Release freely", self.at("list").stdout)

    def test_add_does_not_write_through_a_link_that_leaves_the_repository(self):
        outside = self.repo.parent / "outside.md"
        outside.write_text("mine\n")
        self.file.parent.mkdir()
        self.file.symlink_to(outside)
        self.assertEqual(self.at("add", "--class", "lab", "--quote", "q", "text").returncode, 2)
        self.assertEqual(outside.read_text(), "mine\n")

    def test_list_prints_all_or_one_class(self):
        empty = self.at("list")
        self.assertEqual(empty.returncode, 0)
        note = empty.stdout.splitlines()
        self.assertEqual(len(note), 1)
        self.assertIn("never cover", note[0])
        self.at("add", "--class", "lab", "Nodes are yours", "--quote", "yours")
        self.at("add", "--class", "push", "Push feature branches", "--quote", "push them")
        self.assertEqual(self.at("list").stdout.splitlines(), self.rulings() + note)
        self.assertEqual(self.at("list", "--class", "push").stdout.splitlines(), self.rulings()[1:] + note)

    def test_help_names_the_known_classes(self):
        out = self.at("--help").stdout
        for name in ("fix-or-defer", "review-cap", "implementer", "run-order"):
            self.assertIn(name, out)


if __name__ == "__main__":
    unittest.main()
