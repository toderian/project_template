"""`at worktrees` (plugins/agents-core/lib/worktrees.py): which worktrees are finished, and what prune removes."""
import os, pathlib, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
AT = str(ROOT / "plugins/agents-core/bin/at")
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


class Worktrees(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.env = {**os.environ, **GIT_ENV}
        self.git("init", "-q", "-b", "main")
        (self.repo / "a.txt").write_text("a\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        for name in ("merged", "open", "dirty"):
            self.git("worktree", "add", "-q", "-b", name, str(self.root / name))
        for name in ("open", "dirty"):
            (self.root / name / f"{name}.txt").write_text("x\n")
            self.git("add", "-A", cwd=self.root / name)
            self.git("commit", "-q", "-m", name, cwd=self.root / name)
        self.git("merge", "-q", "--no-edit", "dirty")
        (self.root / "dirty" / "scratch.txt").write_text("left\n")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", "-C", str(cwd or self.repo), *args], env=self.env, capture_output=True, text=True, check=True).stdout

    def at(self, *args, cwd=None):
        return subprocess.run([AT, "worktrees", *args], cwd=cwd or self.repo, env=self.env, capture_output=True, text=True)

    def test_list_names_the_finished_worktree_and_removes_nothing(self):
        out = self.at().stdout
        self.assertRegex(out, r"finished\s+\S+/merged\s+merged: merged into main")
        self.assertRegex(out, r"keep\s+\S+/open\s+open: not merged")
        self.assertRegex(out, r"keep\s+\S+/dirty\s+dirty: changed or untracked files")
        self.assertRegex(out, r"keep\s+\S+/repo\s+main: main worktree")
        self.assertTrue((self.root / "merged").is_dir())

    def test_prune_without_yes_only_lists(self):
        r = self.at("prune")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("would remove", r.stdout)
        self.assertIn("1 to remove (run `at worktrees prune --yes`), 3 kept", r.stdout)
        self.assertTrue((self.root / "merged").is_dir())

    def test_prune_yes_removes_only_the_clean_merged_worktree(self):
        r = self.at("prune", "--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 removed, 3 kept", r.stdout)
        self.assertFalse((self.root / "merged").exists())
        self.assertTrue((self.root / "open").is_dir() and (self.root / "dirty" / "scratch.txt").is_file())
        self.assertNotIn("merged", self.git("branch", "--format=%(refname:short)").split())
        self.assertIn("open", self.git("branch", "--format=%(refname:short)").split())

    def test_the_worktree_it_runs_in_is_kept(self):
        r = self.at("prune", "--yes", cwd=self.root / "merged")
        self.assertIn("this worktree", r.stdout)
        self.assertTrue((self.root / "merged").is_dir())

    def test_usage(self):
        self.assertEqual(self.at("--yes").returncode, 2)


if __name__ == "__main__":
    unittest.main()
