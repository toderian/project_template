#!/usr/bin/env python3
"""Tests for plugins/agents-core/lib/git_rules.py (reader) and grants.set_rule (writer), under a temporary store."""
import importlib.util, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "plugins/agents-core/lib"
sys.path.insert(0, str(LIB))
import git_rules
import grants

ME = "github.com/o/n"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        old = os.environ.get("XDG_STATE_HOME")
        os.environ["XDG_STATE_HOME"] = str(self.tmp / "state")
        self.addCleanup(lambda: os.environ.pop("XDG_STATE_HOME") if old is None else os.environ.update(XDG_STATE_HOME=old))

    def rules(self, data):
        f = git_rules.path()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(data if isinstance(data, str) else json.dumps(data))

    def verdict(self, ident, action, target):
        return git_rules.check(ident, action, target)[0]

    def mark_hub(self, ident):
        d = grants.store_root() / "k"
        d.mkdir(parents=True)
        (d / "hub.json").write_text(json.dumps({"hub": True, "repo": ident}))


class Reader(Base):
    def test_defaults_without_file(self):
        self.assertEqual([self.verdict(ME, "push", b) for b in ("main", "master", "develop", "topic")], ["ask"] * 3 + ["allow"])
        self.assertEqual(self.verdict(ME, "merge", "main"), "ask")

    def test_exact_over_glob_over_star_and_file_order(self):
        self.rules({ME: {"push": {"release/*": "deny", "release/1.0": "allow", "rel*": "ask", "*": "allow"}},
                    "*": {"push": {"topic": "deny"}}})
        self.assertEqual(self.verdict(ME, "push", "release/1.0"), "allow")  # exact first
        self.assertEqual(self.verdict(ME, "push", "release/2.0"), "deny")   # first glob in file order
        self.assertEqual(self.verdict(ME, "push", "topic"), "allow")        # own "*" glob beats the "*" repo
        self.assertEqual(self.verdict("github.com/x/y", "push", "topic"), "deny")  # other repo: the "*" entry
        self.assertEqual(self.verdict("github.com/x/y", "push", "main"), "ask")    # then the default

    def test_no_identity_reads_star_only(self):
        self.rules({ME: {"push": {"*": "allow"}}, "*": {"push": {"main": "deny"}}})
        self.assertEqual(self.verdict(None, "push", "main"), "deny")
        self.assertEqual(self.verdict(None, "push", "topic"), "allow")  # the default, never the repo entry
        self.mark_hub(ME)
        self.assertEqual(self.verdict(None, "push", "main"), "deny")

    def test_hub_default_and_override(self):
        self.mark_hub(ME)
        self.assertEqual(self.verdict(ME, "push", "main"), "allow")
        self.assertEqual(self.verdict(ME, "merge", "main"), "ask")
        self.rules({ME: {"push": {"main": "deny"}}})
        self.assertEqual(self.verdict(ME, "push", "main"), "deny")
        self.assertEqual(self.verdict(ME, "push", "develop"), "allow")

    def test_force_push_is_deny(self):
        self.rules({"*": {"push": {"*": "allow"}}})
        self.assertEqual(self.verdict(ME, "force_push", "topic"), "deny")

    def test_broken_file_reads_deny_everywhere(self):
        self.mark_hub(ME)
        for bad in ("{not json", json.dumps({ME: {"push": {"x": "yes"}}}), json.dumps({ME: {"fetch": {}}}), "[]"):
            self.rules(bad)
            self.assertEqual([self.verdict(i, "push", "topic") for i in (ME, None)], ["deny", "deny"])
            self.assertIn("BROKEN", git_rules.describe(ME)[0])

    def test_unreadable_file_reads_deny(self):
        git_rules.path().parent.mkdir(parents=True)
        git_rules.path().symlink_to(self.tmp / "missing")  # dangling: broken, not "no file"
        self.assertEqual(self.verdict(ME, "push", "topic"), "deny")
        self.assertIn("BROKEN", git_rules.describe(ME)[0])

    def test_not_a_plain_branch_reads_deny(self):
        self.rules({"*": {"push": {"*": "allow"}}})
        for target in ("", "refs/heads/main", "HEAD:main"):
            self.assertEqual(self.verdict(ME, "push", target), "deny", target)

    def test_cli(self):
        env = {**os.environ, "XDG_STATE_HOME": os.environ["XDG_STATE_HOME"]}
        run = lambda *a: subprocess.run([sys.executable, str(LIB / "git_rules.py"), "check", *a], env=env, capture_output=True, text=True)
        self.assertEqual(run("-", "push", "main").stdout, "ask\tdefault push main\n")


class Writer(Base):
    def test_set_unset_and_refusals(self):
        grants.set_rule(ME, "push", "develop", "allow")
        grants.set_rule(ME.upper(), "merge", "main", "deny")
        self.assertEqual(json.loads(git_rules.path().read_text()), {ME: {"push": {"develop": "allow"}, "merge": {"main": "deny"}}})
        grants.set_rule(ME, "push", "develop", None)
        self.assertEqual(self.verdict(ME, "push", "develop"), "ask")
        for bad in (("push", "a b", "allow"), ("force_push", "x", "allow"), ("push", "x", "maybe"), ("push", "nope", None)):
            with self.assertRaises(grants.GrantError):
                grants.set_rule(ME, *bad)
        self.rules("{broken")
        with self.assertRaises(grants.GrantError):
            grants.set_rule(ME, "push", "x", "allow")
        self.assertEqual(git_rules.path().read_text(), "{broken")

    def test_slug_resolved_at_write_time(self):
        hub, code = self.tmp / "hub", self.tmp / "code"
        for d in (hub, code):
            subprocess.run(["git", "init", "-q", str(d)], check=True)
        subprocess.run(["git", "-C", str(code), "remote", "add", "origin", "git@github.com:Acme/Code.git"], check=True)
        (hub / ".local").mkdir()
        (hub / ".local" / "repos.map").write_text(f"code: {code}\n")
        spec = importlib.util.spec_from_file_location("at_mod", LIB / "at.py")
        at = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(at)
        cwd = os.getcwd()
        os.chdir(hub)
        self.addCleanup(os.chdir, cwd)
        self.assertEqual(at._rule_identity("code")[0], "github.com/acme/code")
        subprocess.run(["git", "-C", str(code), "remote", "set-url", "--push", "origin", "git@github.com:Acme/Pushed.git"], check=True)
        self.assertEqual(at._rule_identity("code")[0], "github.com/acme/pushed")  # the push URL, not the fetch URL
        self.assertEqual(at._rule_identity("github.com/o/n")[0], ME)
        with self.assertRaises(grants.GrantError):
            at._rule_identity("nosuch")


class AtCli(Base):
    """The `at` wiring (grant rule, grant show, doctor), run as the owner would, under the temporary store."""
    def at(self, *args):
        env = {**os.environ, "XDG_STATE_HOME": os.environ["XDG_STATE_HOME"]}
        return subprocess.run([str(ROOT / "plugins/agents-core/bin/at"), *args], cwd=self.repo, env=env, capture_output=True, text=True)

    def setUp(self):
        super().setUp()
        self.repo = self.tmp / "repo"
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        subprocess.run(["git", "-C", str(self.repo), "remote", "add", "origin", "git@github.com:Acme/Repo.git"], check=True)

    def test_rule_set_show_unset_doctor(self):
        r = self.at("grant", "rule", ".", "push", "develop", "allow")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("github.com/acme/repo push develop allow (repo github.com/acme/repo from . -> ", r.stdout)
        self.assertIn('rule github.com/acme/repo: {"push": {"develop": "allow"}}', self.at("grant", "show").stdout)
        self.assertEqual(self.at("grant", "rule", "unset", ".", "push", "develop").returncode, 0)
        self.assertNotIn("rule github", self.at("grant", "show").stdout)
        for bad in (("rule", ".", "push", "develop"), ("rule", "unset", ".", "push", "develop", "allow"), ("rule", ".", "push", "x", "maybe")):
            self.assertNotEqual(self.at("grant", *bad).returncode, 0, bad)
        git_rules.path().write_text("{broken")
        d = self.at("doctor")
        self.assertEqual(d.returncode, 1)
        self.assertRegex(d.stdout, r"ERROR git rules BROKEN")
        self.assertIn("BROKEN", self.at("grant", "show").stdout)


if __name__ == "__main__":
    unittest.main()
