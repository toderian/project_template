"""`at check` (plugins/agents-core/lib/check.py): the commands and the added-code flags a code checkout passes before a push."""
import json, os, pathlib, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
AT = str(ROOT / "plugins/agents-core/bin/at")
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = pathlib.Path(self.tmp.name) / "code"
        self.repo.mkdir()
        self.env = {**os.environ, **GIT_ENV}
        self.git("init", "-q", "-b", "main")
        self.write("app/__init__.py", "")
        self.write("app/main.py", "from app import core\n\nif __name__ == '__main__':\n    core.run()\n")
        self.write("app/core.py", "def run():\n    return 1\n")
        self.commit("base")
        self.git("checkout", "-q", "-b", "feat/x")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], env=self.env, capture_output=True, text=True, check=True).stdout

    def write(self, path, text):
        p = self.repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def commit(self, message="change"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def config(self, **data):
        self.write(".agents/checks.json", json.dumps(data))

    def check(self, *args):
        return subprocess.run([AT, "check", *args], cwd=self.repo, env=self.env, capture_output=True, text=True)

    def flags(self, *args):
        result = json.loads(self.check("--json", *args).stdout)
        return sorted((f["flag"], f["path"]) for f in result["flags"] if not f["accepted"])

    def stamp(self):
        return self.repo / ".git" / "agents" / "checked" / self.git("rev-parse", "HEAD").strip()


class Commands(Base):
    def test_passing_commands_write_a_stamp_for_head(self):
        self.config(commands=[{"name": "lint", "run": "true"}, {"name": "test", "run": "test -f app/core.py"}])
        self.commit()
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)
        self.assertEqual(json.loads(self.stamp().read_text())["commands"], ["lint", "test"])

    def test_failing_command_stops_the_run_and_writes_no_stamp(self):
        self.config(commands=[{"name": "lint", "run": "echo bad line; exit 3"}, {"name": "later", "run": "touch ran-later"}])
        self.commit()
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn("command lint: FAILED (exit 3)", r.stdout)
        self.assertIn("bad line", r.stdout)
        self.assertFalse((self.repo / "ran-later").exists())
        self.assertFalse(self.stamp().exists())

    def test_command_timeout_fails(self):
        self.config(commands=[{"name": "slow", "run": "sleep 5", "timeout_minutes": 0.01}])
        self.commit()
        r = self.check()
        self.assertEqual(r.returncode, 1)
        self.assertIn("TIMED OUT", r.stdout)

    def test_skip_commands_passes_without_a_stamp(self):
        self.config(commands=[{"name": "lint", "run": "false"}])
        self.commit()
        r = self.check("--skip-commands")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("no stamp", r.stdout)
        self.assertFalse(self.stamp().exists())

    def test_uncommitted_tracked_change_is_refused(self):
        self.write("app/core.py", "def run():\n    return 2\n")
        r = self.check()
        self.assertEqual(r.returncode, 2)
        self.assertIn("commit first", r.stderr)

    def test_bad_list_is_a_setup_error(self):
        for data in ({"commands": [{"name": "a b", "run": "true"}]}, {"commands": [{"name": "x"}]},
                     {"accept": [{"flag": "unused-module", "path": "*", "reason": "ok"}]},
                     {"accept": [{"flag": "nope", "reason": "a long enough reason"}]}, {"limits": {"test_ratio": 0}},
                     {"task_id_pattern": "("}):
            self.config(**data)
            self.commit("list")
            r = self.check()
            self.assertEqual(r.returncode, 2, data)
            self.assertIn(".agents/checks.json", r.stderr)

    def test_no_base_branch_is_a_setup_error(self):
        self.git("branch", "-D", "main")
        r = self.check()
        self.assertEqual(r.returncode, 2)
        self.assertIn("--base", r.stderr)
        self.assertEqual(self.check("--base", "HEAD~0").returncode, 0)


class Flags(Base):
    def test_clean_branch_passes_without_a_list(self):
        self.write("app/extra.py", "def more():\n    return 2\n")
        self.write("app/core.py", "from app.extra import more\n\ndef run():\n    return more()\n")
        self.write("tests/test_extra.py", "from app.extra import more\n")
        self.commit()
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("no .agents/checks.json", r.stdout)

    def test_module_only_tests_import_is_flagged(self):
        self.write("app/formats.py", "X = 1\n")
        self.write("tests/test_formats.py", "from app.formats import X\n")
        self.commit()
        self.assertEqual(self.flags(), [("unused-module", "app/formats.py")])
        self.assertEqual(self.check().returncode, 1)

    def test_new_modules_that_only_import_each_other_are_flagged(self):
        self.write("app/a.py", "from app import b\n")
        self.write("app/b.py", "from . import a\n")
        self.commit()
        self.assertEqual(self.flags(), [("unused-module", "app/a.py"), ("unused-module", "app/b.py")])

    def test_entry_points_relative_imports_and_packages_count_as_used(self):
        self.write("app/cli.py", "if __name__ == \"__main__\":\n    print(1)\n")
        self.write("app/sub/__init__.py", "")
        self.write("app/sub/leaf.py", "Y = 2\n")
        self.write("app/rel.py", "Z = 3\n")
        self.write("app/core.py", "from .rel import Z\nfrom app.sub.leaf import Y\n\ndef run():\n    return Y + Z\n")
        self.commit()
        self.assertEqual(self.flags(), [])

    def test_js_module_only_a_test_imports_is_flagged(self):
        self.write("src/index.ts", "import { used } from './used';\nexport const x = used;\n")
        self.commit("js base")
        self.git("branch", "-f", "main")
        self.write("src/used2.ts", "export const used2 = 1;\n")
        self.write("src/index.ts", "import { used } from './used';\nimport { used2 } from '@/src/used2';\nexport const x = used;\n")
        self.write("src/twin.ts", "export const twin = 1;\n")
        self.write("src/twin.test.ts", "import { twin } from './twin';\n")
        self.write("next.config.mjs", "export default {};\n")
        self.write("app/page.tsx", "export default function Page() { return null; }\n")
        self.commit()
        self.assertEqual(self.flags(), [("unused-module", "src/twin.ts")])

    def test_round_and_task_named_tests_and_large_fixtures(self):
        self.config(task_id_pattern=r"rm[-_]?\d+", limits={"fixture_lines": 50})
        self.write("tests/test_core_codex2.py", "def test_a():\n    pass\n")
        self.write("tests/test_review_round3.py", "def test_a():\n    pass\n")
        self.write("tests/test_rm311_core.py", "def test_a():\n    pass\n")
        self.write("tests/test_preview.py", "def test_a():\n    pass\n")
        self.write("tests/fixtures/vectors.json", "\n".join("{}" for _ in range(80)) + "\n")
        self.write("tests/fixtures/small.json", "{}\n")
        self.commit()
        self.assertEqual(self.flags(), [("large-fixture", "tests/fixtures/vectors.json"),
                                        ("round-named-test", "tests/test_core_codex2.py"),
                                        ("round-named-test", "tests/test_review_round3.py"),
                                        ("task-named-test", "tests/test_rm311_core.py")])

    def test_tests_far_larger_than_the_code_are_flagged(self):
        self.write("app/core.py", "def run():\n    return 2\n")
        self.write("tests/test_core.py", "\n".join(f"def test_{i}():\n    pass" for i in range(200)) + "\n")
        self.commit()
        self.assertEqual(self.flags(), [("test-ratio", "")])
        self.config(limits={"test_ratio": 1000})
        self.commit()
        self.assertEqual(self.flags(), [])

    def test_accept_needs_a_reason_and_passes_the_flag(self):
        self.write("app/plugin_x.py", "X = 1\n")
        self.config(accept=[{"flag": "unused-module", "path": "app/plugin_*.py", "reason": "loaded by name from the node config"}])
        self.commit()
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("accepted unused-module app/plugin_x.py: loaded by name", r.stdout)
        self.assertIn("this branch changes .agents/checks.json", r.stdout)
        self.assertEqual(json.loads(self.stamp().read_text())["accepted"][0]["path"], "app/plugin_x.py")

    def test_ignore_leaves_paths_out(self):
        self.write("vendor/lib.py", "X = 1\n")
        self.config(ignore=["vendor/*"])
        self.commit()
        self.assertEqual(self.flags(), [])

    def test_only_the_branch_is_measured(self):
        self.git("checkout", "-q", "main")
        self.write("app/old_dead.py", "X = 1\n")
        self.commit("dead code already on main")
        self.git("checkout", "-q", "feat/x")
        self.git("merge", "-q", "--no-edit", "main")
        self.assertEqual(self.flags(), [])


class Doctor(Base):
    def test_doctor_names_a_code_repo_without_a_check_list(self):
        import sys
        sys.path.insert(0, str(ROOT / "plugins/agents-core/lib"))
        import check
        hub = pathlib.Path(self.tmp.name) / "hub"
        (hub / ".local").mkdir(parents=True)
        self.assertEqual(check.doctor_findings(hub), [])
        (hub / ".local/repos.map").write_text(f"# map\ncode: {self.repo}\ngone: {hub}/nowhere\n")
        self.assertEqual([(lvl, text.split(":")[0]) for lvl, text in check.doctor_findings(hub)],
                         [("WARN", "code repo code has no .agents/checks.json")])
        self.config(commands=[])
        self.assertEqual([(lvl, text.split(":")[0]) for lvl, text in check.doctor_findings(hub)],
                         [("OK", "code repo code has .agents/checks.json"), ("WARN", "code repo code has no pre-push check hook")])
        self.assertEqual(self.check("--install-hook").returncode, 0)
        self.assertEqual(check.doctor_findings(hub), [("OK", "code repo code has .agents/checks.json")])


class PrePushHook(Base):
    def setUp(self):
        super().setUp()
        self.remote = pathlib.Path(self.tmp.name) / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(self.remote)], env=self.env, check=True)
        self.git("remote", "add", "origin", str(self.remote))
        self.hook = self.repo / ".git" / "hooks" / "pre-push"

    def push(self, *refs):
        return subprocess.run(["git", "-C", str(self.repo), "push", "-q", "origin", *(refs or ["feat/x"])],
                              env=self.env, capture_output=True, text=True)

    def test_the_hook_asks_for_the_stamp_of_the_pushed_commit(self):
        r = self.check("--install-hook")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("installed", r.stdout)
        self.assertIn("no .agents/checks.json here yet", r.stdout)
        self.assertEqual(self.push().returncode, 0)  # no check list: nothing asked
        self.config(commands=[{"name": "lint", "run": "true"}])
        self.commit()
        r = self.push()
        self.assertEqual(r.returncode, 1)
        self.assertIn("has no passing check", r.stderr)
        self.assertEqual(self.check().returncode, 0)
        self.assertEqual(self.push().returncode, 0, "a stamped commit is pushed")
        self.write("app/core.py", "def run():\n    return 2\n")
        self.commit()
        self.assertEqual(self.push().returncode, 1, "a new commit needs a new check")
        self.assertEqual(self.push(":feat/x").returncode, 0, "a delete asks for nothing")
        self.git("config", "agents.checkRequired", "false")
        self.assertEqual(self.push().returncode, 0, "the owner's switch turns the hook off")

    def test_install_is_repeatable_and_leaves_another_hook_alone(self):
        self.check("--install-hook")
        self.assertIn("updated", self.check("--install-hook").stdout)
        self.assertIn("removed", self.check("--uninstall-hook").stdout)
        self.assertFalse(self.hook.exists())
        self.hook.write_text("#!/bin/sh\nexit 0\n")
        for flag in ("--install-hook", "--uninstall-hook"):
            r = self.check(flag)
            self.assertEqual(r.returncode, 2)
            self.assertIn("another pre-push hook", r.stderr)
        self.assertEqual(self.hook.read_text(), "#!/bin/sh\nexit 0\n")
        self.assertIn("agents-template pre-push check", self.check("--print-hook").stdout)

    def test_a_linked_worktree_shares_the_hook_and_the_stamps(self):
        self.check("--install-hook")
        self.config(commands=[])
        self.commit()
        tree = pathlib.Path(self.tmp.name) / "tree"
        self.git("worktree", "add", "-q", "-b", "feat/y", str(tree))
        push = lambda: subprocess.run(["git", "-C", str(tree), "push", "-q", "origin", "feat/y"], env=self.env, capture_output=True, text=True)
        self.assertEqual(push().returncode, 1)
        self.assertEqual(subprocess.run([AT, "check"], cwd=tree, env=self.env, capture_output=True, text=True).returncode, 0)
        self.assertEqual(push().returncode, 0)


if __name__ == "__main__":
    unittest.main()
