"""lib/model_policy.py: role resolution, the repo override, `at doctor` lines, and the build's card check."""
import json, pathlib, shutil, subprocess, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
CORE = ROOT / "plugins/agents-core"
sys.path.insert(0, str(CORE / "lib")); sys.path.insert(0, str(ROOT / "scripts"))
import model_policy as mp  # noqa: E402
import build  # noqa: E402


class Resolve(unittest.TestCase):
    def test_lab_defaults_variants_providers_and_refusals(self):
        r = lambda *a: (lambda x: (x["provider"], x["model"], x["effort"]))(mp.resolve(*a))
        self.assertEqual(r("implementer"), ("claude", "sonnet", "medium"))
        self.assertEqual(r("implementer", None, "budget"), ("claude", "haiku", "medium"))
        self.assertEqual(r("implementer", None, "cross"), ("codex", "gpt-6.1-terra", "medium"))
        self.assertEqual(r("reviewer", "codex"), ("codex", "gpt-6.2-sol", "medium"))  # providers.codex: strong tier
        self.assertEqual(r("final-reviewer"), ("claude", "opus", "high"))
        self.assertEqual(r("background"), ("glm", "glm-5.3", None))
        self.assertEqual(r("planner", "glm"), ("glm", "glm-5.3", "high"))  # no glm top tier: nearest cheaper one
        with self.assertRaisesRegex(mp.PolicyError, "runs only on claude"):
            mp.resolve("offensive-security", "codex")
        with self.assertRaisesRegex(mp.PolicyError, "unknown role"):
            mp.resolve("nope")
        with self.assertRaisesRegex(mp.PolicyError, "no variant 'x'"):
            mp.resolve("reviewer", None, "x")
        self.assertIsNone(mp.codex_cyber())

    def test_frontier_tier_runs_only_when_named(self):
        model = lambda *a, **k: mp.resolve(*a, **k)["model"]
        policy = mp.load()
        self.assertEqual({r for r in policy["roles"] if mp.resolve(r, policy=policy)["tier"] == "frontier"}, set())  # no role names it
        self.assertEqual(model("planner", tier="frontier"), "fable")
        self.assertEqual(model("implementer", tier="frontier"), "fable")
        self.assertEqual(mp.resolve("planner", "codex", tier="frontier")["tier"], "top")  # no codex frontier: the next tier down
        only_frontier = {"tiers": {"claude": {"frontier": "fable"}}, "roles": {"x": {"provider": "claude", "tier": "strong"}}}
        self.assertEqual(model("x", policy=only_frontier), "opus")  # the upward search stops below frontier: the claude fallback
        self.assertIn("frontier tier (only when the owner asks", "\n".join(mp.show(policy)))
        with self.assertRaisesRegex(mp.PolicyError, "unknown tier"):
            mp.resolve("planner", tier="best")

    def test_repo_override_merges_and_an_invalid_one_raises(self):
        repo = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, repo)
        (repo / ".agents").mkdir()
        (repo / ".agents/model-policy.json").write_text(json.dumps(
            {"tiers": {"claude": {"standard": "claude-x"}}, "roles": {"reviewer": {"effort": "high"}}, "codex_cyber": "daybreak_blue"}))
        self.assertEqual(mp.resolve("reviewer", repo=repo)["model"], "claude-x")
        self.assertEqual(mp.resolve("reviewer", repo=repo)["effort"], "high")
        self.assertEqual(mp.resolve("reviewer", "codex", repo=repo)["model"], "gpt-6.2-sol")  # the rest of the plugin file stays
        self.assertEqual(mp.codex_cyber(repo), "daybreak_blue")
        (repo / ".agents/model-policy.json").write_text("{")
        with self.assertRaisesRegex(mp.PolicyError, "not valid JSON"):
            mp.load(repo)
        self.assertEqual(mp.doctor_findings(repo, env={"HOME": str(repo)})[0][0], "ERROR")

    def test_missing_plugin_file_falls_back_to_opus_for_claude_only(self):
        policy = mp.load(None, pathlib.Path("/nonexistent/model-policy.json"))
        self.assertEqual(mp.resolve("anything", "claude", policy=policy)["model"], "opus")
        self.assertIsNone(mp.resolve("anything", "codex", policy=policy)["model"])


class Doctor(unittest.TestCase):
    def setUp(self):
        self.home = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.home)
        self.repo = self.home / "repo"; (self.repo / ".claude").mkdir(parents=True)

    def warns(self, **env):
        return [m for level, m in mp.doctor_findings(self.repo, env={"HOME": str(self.home), **env}) if level == "WARN"]

    def test_effort_override_and_unlisted_codex_models(self):
        self.assertEqual(self.warns(), [])  # no Codex cache: nothing to compare against
        self.assertIn("CLAUDE_CODE_EFFORT_LEVEL is set in the environment", self.warns(CLAUDE_CODE_EFFORT_LEVEL="high")[0])
        (self.home / ".claude").mkdir(); (self.home / ".claude/settings.json").write_text('{"env": {"CLAUDE_CODE_EFFORT_LEVEL": "low"}}')
        self.assertIn(str(self.home / ".claude/settings.json"), self.warns()[0])
        (self.home / ".claude/settings.json").unlink()
        codex = self.home / ".codex"; codex.mkdir()
        slugs = {"gpt-6.2-astra": [], "gpt-6.2-sol": [], "gpt-6.1-terra": [], "gpt-old": []}
        (codex / "models_cache.json").write_text(json.dumps({"models": [
            {"slug": s, "visibility": "hide" if s == "gpt-old" else "list", "available_access_programs": {"cyber": ["standard"]}}
            for s in slugs]}))
        self.assertEqual(self.warns(), [])
        (codex / "config.toml").write_text('model = "gpt-old"\n[x]\nmodel = "ignored"\n')
        got = self.warns(); self.assertEqual(len(got), 1); self.assertIn("gpt-old (", got[0])
        self.assertIn("gpt-peer (peer settings)", mp.doctor_findings(self.repo, env={"HOME": str(self.home)}, extra_codex=["gpt-peer"])[-1][1])
        (self.repo / ".agents").mkdir(); (self.repo / ".agents/model-policy.json").write_text('{"codex_cyber": "daybreak_blue"}')
        self.assertTrue(any("do not offer" in w and "gpt-6.2-sol" in w for w in self.warns()))


class BuildCardCheck(unittest.TestCase):
    def test_a_card_that_disagrees_with_the_policy_fails_the_build(self):
        self.assertEqual(build.card_model_errors(), [])
        core = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, core)
        shutil.copytree(CORE / "agents", core / "agents"); shutil.copy(CORE / "model-policy.json", core)
        (core / "lib").mkdir()
        card = core / "agents/reviewer.md"; card.write_text(card.read_text().replace("model: sonnet", "model: opus", 1))
        self.assertEqual(len(errors := build.card_model_errors(core)), 1)
        self.assertIn("reviewer.md: model: opus, but model-policy.json resolves reviewer to sonnet", errors[0])


class Cli(unittest.TestCase):
    def test_resolve_prints_one_line_and_exits_2_on_an_unknown_role(self):
        at = lambda *a: subprocess.run([str(CORE / "bin/at"), "models", *a], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(at("resolve", "reviewer", "--variant", "cross").stdout, "codex gpt-6.2-sol medium\n")
        p = at("resolve", "nope"); self.assertEqual(p.returncode, 2); self.assertIn("unknown role 'nope'", p.stderr)

    def test_fallback_is_the_providers_next_different_model_stronger_first(self):
        at = lambda *a: subprocess.run([str(CORE / "bin/at"), "models", "resolve", *a, "--fallback"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(at("implementer").stdout, "claude opus medium\n")      # sonnet -> the next stronger model
        self.assertEqual(at("final-reviewer").stdout, "claude sonnet high\n")   # opus: never frontier, so the next cheaper
        self.assertEqual(at("status").stdout, "claude sonnet low\n")
        self.assertEqual(at("implementer", "--tier", "frontier").stdout, "claude opus medium\n")
        p = at("background"); self.assertEqual(p.returncode, 1); self.assertIn("lists no model other than glm-5.3", p.stderr)


if __name__ == "__main__":
    unittest.main()
