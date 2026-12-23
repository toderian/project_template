"""lib/repo_reach.py: a task must account for every required sibling repo of its area."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/agents-core/lib"))
import repo_reach  # noqa: E402

REGISTRY = """| Repo | Required | Role | Default branch | Integration branch | Work mode | Areas | Notes |
|------|----------|------|----------------|--------------------|-----------|-------|-------|
| hub | yes | Docs | master | master | default-branch | global, app | |
| backend | yes | API | develop | unknown | ask | app | |
| console | yes | UI | develop | unknown | ask | app | a \\| b |
| vendor | yes | Read | main | unknown | read-only | app | |
| extra | no | Optional | main | unknown | ask | app | |
| other | yes | Elsewhere | main | unknown | ask | billing | |
"""


class RepoReach(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        (self.root / ".config").mkdir()
        (self.root / ".local").mkdir()
        (self.root / ".config/repos.project.md").write_text(REGISTRY)
        (self.root / ".local/repos.map").write_text(f"# slug: path\nbackend: /nonexistent\nhub: {self.root}\n")

    def gaps(self, *rows):
        table = "\n".join(["| Field | Value |", "|---|---|", "| Area | app |", *rows])
        return repo_reach.gaps(self.root, table + "\n\n## Title\n\n| Repos | console |\n")

    def test_backend_task_must_mention_the_ui(self):
        self.assertEqual(self.gaps("| Repos | backend |"), ["console"])

    def test_named_or_evidenced_repo_is_accounted_for(self):
        self.assertEqual(self.gaps("| Repos | backend, console |"), [])
        self.assertEqual(self.gaps("| Repos | backend |", "| Unchanged repos | console: read src/messages/en.json, no text changes |"), [])

    def test_a_claim_without_a_path_is_no_evidence(self):
        self.assertEqual(self.gaps("| Repos | backend |", "| Unchanged repos | console: needs no change |"), ["console"])

    def test_hub_only_task_and_unknown_hub_ask_nothing(self):
        self.assertEqual(self.gaps(), [])
        self.assertEqual(self.gaps("| Repos | hub |"), [])
        (self.root / ".local/repos.map").unlink()
        self.assertEqual(self.gaps("| Repos | backend |"), [])

    def test_arm_names_the_missing_repo(self):
        todos = self.root / "docs/tasks_manager/_todos"
        todos.mkdir(parents=True)
        task = todos / "APP-001-F_x.md"
        env = {**os.environ, "AGENTS_RUN_GUARD_DIR": str(self.root / "guard"), "CLAUDE_CODE_SESSION_ID": "sess-reach"}
        at = Path(__file__).resolve().parents[2] / "plugins/agents-core/bin/at"
        for repos, said in (("backend", True), ("backend, console", False)):
            task.write_text(f"| Field | Value |\n|---|---|\n| Task ID | APP-001 |\n| Area | app |\n| Repos | {repos} |\n")
            p = subprocess.run([str(at), "run-guard", "arm", "APP-001"], cwd=self.root, env=env, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual("APP-001 says nothing about console" in p.stdout, said, p.stdout)


if __name__ == "__main__":
    unittest.main()
