"""Every `at <verb> [<subverb>]` that skill text names must exist in the `at` CLI.

Scans plugins/*/skills/**/*.md for backticked spans and fenced-block lines that start with `at `, and checks the
verb against the top-level parser and the subverb against the words that verb's help or usage error prints.
No network; `at` runs in a throwaway directory with a throwaway HOME.
"""
import os, pathlib, re, subprocess, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
AT = str(ROOT / "plugins/agents-core/bin/at")
WORD = re.compile(r"[a-z][a-z-]*")
# Verbs whose bad-subverb error prints their usage; the probe has no side effect on them.
PROBE = {"task", "sup", "lease", "job", "grant", "pr", "peer", "models", "dispatch", "addon", "run-guard", "ledger", "design"}


def run_at(*args, cwd, env):
    r = subprocess.run([AT, *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=60)
    return r.stdout + r.stderr


def invocations():
    """(file, verb, subverb or None) for each `at ...` command the skills name."""
    found = set()
    for path in sorted((ROOT / "plugins").glob("*/skills/**/*.md")):
        text = path.read_text(encoding="utf-8")
        spans = re.findall(r"`([^`\n]+)`", text) + [l.strip() for l in text.splitlines() if l.strip().startswith("at ")]
        for span in spans:
            tokens = span.split()
            if len(tokens) < 2 or tokens[0] != "at" or not WORD.fullmatch(tokens[1]):
                continue
            sub = tokens[2] if len(tokens) > 2 and WORD.fullmatch(tokens[2]) else None
            found.add((path.relative_to(ROOT).as_posix(), tokens[1], sub))
    return sorted(found, key=lambda c: (c[0], c[1], c[2] or ""))


class SkillCommands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.cwd = tmp.name
        cls.env = {**os.environ, "HOME": tmp.name, "AGENTS_JOB_DIR": tmp.name}
        cls.top = run_at("-h", cwd=cls.cwd, env=cls.env)
        cls.verbs = set(re.search(r"\{([a-z,-]+)\}", cls.top).group(1).split(","))
        cls.words = {}

    def subverbs(self, verb):
        if verb not in self.words:
            # the verb's own block of the top-level help, its -h, and (where harmless) its bad-subverb error
            block = re.search(rf"^    {re.escape(verb)} +(.*(?:\n {{20,}}.*)*)", self.top, re.M)
            text = (block.group(1) if block else "") + run_at(verb, "-h", cwd=self.cwd, env=self.env)
            if verb in PROBE:  # from the repo root, so `at task` finds the agents-tasks parser too
                text += run_at(verb, "zzzz", cwd=ROOT, env=self.env)
            if verb == "task":  # subcommands `at` dispatches by hand, with no parser of their own
                text += " ".join(re.findall(r'rest\[0\] == "([a-z-]+)"', (ROOT / "plugins/agents-core/lib/at.py").read_text()))
            self.words[verb] = set(WORD.findall(text))
        return self.words[verb]

    def test_every_named_command_exists(self):
        calls = invocations()
        self.assertGreater(len(calls), 20, "the scan found almost no `at` commands: the pattern is broken")
        bad = []
        for path, verb, sub in calls:
            if verb not in self.verbs:
                bad.append(f"{path}: `at {verb}` is not a verb")
            elif sub and verb in PROBE and sub not in self.subverbs(verb):
                bad.append(f"{path}: `at {verb} {sub}` is not a subcommand of `at {verb}`")
        self.assertEqual(bad, [], "\n" + "\n".join(bad))

    def test_scan_sees_the_commands_this_lane_names(self):
        seen = {(v, s) for _, v, s in invocations()}
        for pair in [("task", "phase"), ("job", "run"), ("wait", None), ("task", "run-state"), ("task", "size")]:
            self.assertIn(pair, seen)


if __name__ == "__main__":
    unittest.main()
