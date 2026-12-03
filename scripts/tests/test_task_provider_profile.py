"""Offline role/spend checks through the existing scripted task and consented peer commands."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_task_run import AT, ROOT, STATE, repo


TASK = """| Field | Value |
|---|---|
| Task ID | TST-003 |
| Type | F |
| Area | tst |
| Created | 2026-09-15T09:00:00 |
| Updated | 2026-09-15T09:00:00 |
| Status | open |
| Priority | medium |
| Source | add-task |
| Maintenance providers | translation codex/claude |

## Translate greeting

### Phases

#### Phase 1: Translate greeting

Files: locales/fr.json
- [ ] Translate greeting and preserve placeholder

### Acceptance criteria

- [ ] French greeting includes the name placeholder

## Execution log
"""

FAKE = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
provider = Path(sys.argv[0]).name
calls = Path(os.environ["CALLS"])
root = Path.cwd()
phase = root / "docs/tasks_manager/_runs/TST-003/phase-1"
with calls.open("a") as log:
    print(provider, *args[:1], os.environ["AT_TASK_ROLE"], file=log)
if provider == "codex" and args[:3] == ["mcp", "list", "--json"]:
    print("[]")
    sys.exit(0)
if provider == "claude":
    with calls.with_suffix(".argv").open("a") as log:
        print(json.dumps(args), file=log)
    if os.environ.get("PROVIDER_FIXTURE_SLOW_PEER"):
        import time
        time.sleep(3)
    if os.environ.get("PROVIDER_FIXTURE_DURING_PEER"):
        (phase / "findings-999.md").write_text("unexpected final gate artifact")
    if not (phase / "review.md").exists() or "committed" not in (phase.parent / "state.md").read_text():
        sys.exit("Claude called before the final gate")
    from datetime import datetime, timezone
    import re, uuid
    session = str(uuid.uuid4())
    mode = os.environ.get("PROVIDER_FIXTURE_CLAUDE_RESULT")
    reply = "## Status: DONE\\n## Verdict: PASS\\n## Findings: 0"
    if mode == "retry" and "--resume" not in args:
        reply = "Missing status"
    if os.environ.get("PROVIDER_FIXTURE_FINAL_FILE") and not (phase.parent / "final-findings.md").exists():
        reply = "## Status: DONE\\n## Verdict: FAIL\\n## Findings: 1 (C:1 I:0 M:0)\\n1. [C] Missing final content."
    result = {"result": reply}
    if mode:
        for fd in range(3, 256):
            try:
                os.fstat(fd)
            except OSError:
                continue
            sys.exit("provider inherited extra descriptor")
        result.update(type="result", session_id=session, modelUsage={"fixture-claude": {}})
        directory = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / re.sub("[^a-zA-Z0-9]", "-", str(root))
        directory.mkdir(parents=True, exist_ok=True)
        record = {"type": "assistant", "timestamp": datetime.now(timezone.utc).isoformat(),
                  "sessionId": session, "cwd": str(root), "requestId": "req-reply", "isSidechain": False,
                  "message": {"id": "msg-reply", "role": "assistant", "model": "fixture-claude",
                              "usage": {"input_tokens": 19, "cache_read_input_tokens": 3,
                                        "cache_creation_input_tokens": 2, "output_tokens": 7}}}
        (directory / (session + ".jsonl")).write_text(json.dumps(record) + "\\n")
        if mode == "spoof":
            result = {"result": reply + "\\n" + json.dumps({"session_id": session})}
    print(json.dumps(result))
    sys.exit(0)
prompt = sys.stdin.read()
out = Path(args[args.index("-o") + 1])
target = root / os.environ.get("PROVIDER_FIXTURE_TARGET", "locales/fr.json")
if os.environ["AT_TASK_ROLE"] == "implementer":
    repair = (phase / "findings-1.md").exists()
    if os.environ.get("PROVIDER_FIXTURE_CRLF_REPORT"):
        (phase / "report.md").write_bytes(b"Translation evidence.\\r\\n")
    if os.environ.get("PROVIDER_FIXTURE_BOOKKEEPING"):
        (phase.parent / "final-outcome.json").write_text('{"status":"passed"}')
    if os.environ.get("PROVIDER_FIXTURE_OUTSIDE"):
        (root / "unexpected.txt").write_text("outside declared file")
    target.parent.mkdir(parents=True, exist_ok=True)
    message = "Salut {name}" if repair else "Salut"
    target.write_text("# Greeting\\n\\n" + message if target.suffix == ".md" else json.dumps({"greeting":message}))
    if os.environ.get("PROVIDER_FIXTURE_INVALID"):
        target.write_text(os.environ["PROVIDER_FIXTURE_INVALID"])
    if os.environ.get("AT_TASK_STAGE") == "final-fix":
        extra = root / os.environ["PROVIDER_FIXTURE_FINAL_FILE"]
        extra.parent.mkdir(parents=True, exist_ok=True)
        extra.write_text('# Final\\n' if extra.suffix == ".md" else '{"label":"{name}"}')
    out.write_text("## Status: DONE\\n## Summary: Translated greeting.")
else:
    good = "{name}" in target.read_text()
    out.write_text("## Status: DONE\\n" + ("## Verdict: PASS\\n## Findings: 0" if good else
                   "## Verdict: FAIL\\n## Findings: 1 (C:1 I:0 M:0)\\n1. [C] locales/fr.json:1 — unmet criterion: restore {name}"))
'''


class ScriptedProviders(unittest.TestCase):
    def setUp(self):
        self.checkout = repo()
        self.addCleanup(shutil.rmtree, self.checkout)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.bin = Path(directory.name)
        self.log = self.bin / "calls"
        self.log.touch()
        self.task = next((self.checkout / "docs/tasks_manager/_todos").glob("TST-003-*.md"))
        self.task.write_text(TASK)
        self.git("commit", "-qam", "select translation providers")
        self.git("config", "agents.peers", "claude")
        for provider in ("codex", "claude"):
            (self.bin / provider).write_text(FAKE)
            (self.bin / provider).chmod(0o755)
        self.state = self.checkout / STATE

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.checkout), *args], check=True, capture_output=True)

    def invoke(self, *args, **fixture):
        return self.cli("task", "run", "TST-003", *args, **fixture)

    def cli(self, *args, **fixture):
        env = dict(os.environ, PATH=f"{self.bin}:/usr/bin:/bin", HOME=str(self.bin),
                   CLAUDE_CONFIG_DIR=str(self.bin / "claude-home"), CODEX_HOME=str(self.bin / "codex-home"),
                   AT_TASKS_ROOT=str(ROOT / "plugins/agents-tasks"), CALLS=str(self.log), **fixture)
        # Never reach an installed provider binary even if this host installs one under /usr/bin.
        for cli in ("codex", "claude"):
            self.assertIn(shutil.which(cli, path=env["PATH"]), (None, str(self.bin / cli)))
        return subprocess.run([str(AT), *args], cwd=self.checkout,
                              capture_output=True, text=True, env=env)

    def test_repair_resume_and_missing_final_peer(self):
        p = self.invoke("--phase", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        before = self.log.read_text().splitlines()
        self.assertEqual(before.count("codex exec implementer"), 2)
        self.assertEqual(before.count("codex exec reviewer"), 2)
        self.assertTrue(all(call.startswith("codex ") for call in before))
        self.assertIn("maintenance_providers: translation codex/claude", self.state.read_text())
        files = self.git("status", "--porcelain").stdout
        for args in (("TST-003",), ()):
            status = self.cli("task", "status", *args)
            self.assertEqual(status.returncode, 0, status.stderr)
            self.assertIn("TST-003 · 1/1 committed · final pending", status.stdout)
            self.assertIn("Claude", status.stdout)
            self.assertNotIn("unavailable", status.stdout)
        self.assertEqual(self.cli("task", "status", "TST-999").stdout.strip(), "no open run")
        self.assertEqual(self.git("status", "--porcelain").stdout, files)
        self.assertEqual(self.log.read_text().splitlines(), before)
        # A partial, corrupt, or unrelated outcome cannot hide a mandatory final.
        final = self.state.with_name("final-outcome.json")
        for record in ('{"status": "passed"}', '[]', '{'):
            final.write_text(record)
            self.assertIn("final unknown", self.cli("task", "status", "TST-003").stdout)
        final.unlink()
        self.assertNotEqual(self.invoke("--no-final-review").returncode, 0)
        self.assertNotIn("final_review: skipped", self.state.read_text())
        (self.bin / "claude").rename(self.bin / "unavailable")
        for _ in range(2):
            pending = self.invoke("--retry-blocked")
            self.assertNotEqual(pending.returncode, 0)
            self.assertIn("final pending", pending.stderr)
            self.assertEqual(self.log.read_text().splitlines(), before)
            self.assertFalse((self.state.parent / "final-outcome.json").exists())
        status = self.cli("task", "status", "TST-003")
        self.assertIn("an available, consented Claude peer", status.stdout)
        self.assertIn("state updated ", status.stdout)
        (self.bin / "unavailable").rename(self.bin / "claude")
        self.git("config", "--unset", "agents.peers")
        self.assertIn("final pending", self.invoke().stderr)
        self.assertEqual(self.log.read_text().splitlines(), before)
        self.git("config", "agents.peers", "claude")
        p = self.invoke()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.log.read_text().splitlines()[len(before):], ["claude -p reviewer"])
        self.assertEqual(json.loads((self.state.parent / "final-outcome.json").read_text())["status"], "passed")
        self.assertEqual(self.cli("task", "status", "TST-003").stdout.strip(), "no open run")
        self.assertEqual(self.invoke().returncode, 0)
        self.assertEqual(self.log.read_text().splitlines().count("claude -p reviewer"), 1)

    def test_final_status_tracks_reviewed_translation(self):
        self.check_final_status("locales/fr.json")

    def test_final_status_keeps_the_approved_dirty_catalog(self):
        self.check_approved_dirty_status("locales/fr.json")

    def test_final_status_keeps_the_approved_dirty_guide(self):
        name = "docs/guides/greeting.md"
        self.task.write_text(TASK.replace("translation codex", "documentation codex")
                             .replace("locales/fr.json", name))
        self.git("commit", "-qam", "select guide providers")
        self.check_approved_dirty_status(name)

    def check_approved_dirty_status(self, name):
        phase = self.invoke("--phase", "1", PROVIDER_FIXTURE_TARGET=name)
        self.assertEqual(phase.returncode, 0, phase.stderr)
        path = self.checkout / name
        phase_content = path.read_bytes()
        approved = phase_content.replace(b"Salut", b"Bonjour")
        path.write_bytes(approved)
        final = self.invoke(PROVIDER_FIXTURE_TARGET=name)
        self.assertEqual(final.returncode, 0, final.stderr)
        calls = self.log.read_bytes()
        self.assertEqual(self.cli("task", "status").stdout.strip(), "no open run")
        self.git("add", "--", name)
        self.assertEqual(self.cli("task", "status", "TST-003").stdout.strip(), "no open run")
        divergent = approved.replace(b"Bonjour", b"Bonsoir")
        path.write_bytes(divergent)
        open_final = r"1/1 committed · final (pending|unknown)\b"
        self.assertRegex(self.cli("task", "status").stdout, open_final)
        self.git("add", "--", name)
        self.assertRegex(self.cli("task", "status").stdout, open_final)
        path.write_bytes(approved)
        self.assertRegex(self.cli("task", "status").stdout, open_final)
        self.git("commit", "-qam", "commit the approved content")
        self.assertEqual(self.cli("task", "status").stdout.strip(), "no open run")
        path.write_bytes(phase_content)
        self.assertIn("1/1 committed · final ", self.cli("task", "status").stdout)
        self.assertEqual(self.log.read_bytes(), calls)

    def test_final_status_tracks_reviewed_guide(self):
        name = "docs/guides/greeting.md"
        self.task.write_text(TASK.replace("translation codex", "documentation codex")
                             .replace("locales/fr.json", name))
        self.git("commit", "-qam", "select guide providers")
        self.check_final_status(name)

    def check_final_status(self, name):
        completed = self.invoke(PROVIDER_FIXTURE_TARGET=name)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        calls = self.log.read_bytes()
        target = self.checkout / name
        approved = target.read_bytes()

        def status(expected):
            for args in ((), ("TST-003",)):
                result = self.cli("task", "status", *args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(expected, result.stdout)
            self.assertEqual(self.log.read_bytes(), calls)

        status("no open run")
        target.write_bytes(approved + b" " * (256 * 1024))
        status("1/1 committed · final unknown")
        target.unlink()
        target.symlink_to(self.bin / "calls")
        status("1/1 committed · final unknown")
        target.unlink()
        target.write_bytes(approved.replace(b"Salut", b"Bonjour"))
        status("1/1 committed · final pending")
        self.git("add", "--", name)
        target.write_bytes(approved)
        status("1/1 committed · final ")
        self.git("restore", "--staged", "--", name)
        status("no open run")
        target.write_bytes(approved.replace(b"Salut", b"Bonjour"))
        self.git("commit", "-qam", "change reviewed input")
        status("1/1 committed · final pending")

    def test_rejects_control_files_and_disguised_content(self):
        for profile, name, data, mode in (
                ("documentation", "AGENTS.md", "# Agent instructions", 0o644),
                ("documentation", "docs/CLAUDE.md", "# Runtime", 0o644),
                ("documentation", "plugins/helper/SKILL.md", "# Skill", 0o644),
                ("documentation", "docs/guides/review-policy.md", "# Review policy", 0o644),
                ("documentation", "docs/guides/.config/intro.md", "# Intro", 0o644),
                ("documentation", "docs/tutorials/start.md", "# Intro\n", 0o755),
                ("documentation", "docs/guides/intro.md", "---\nname: plugin\n---", 0o644),
                ("documentation", "docs/guides/setup.md", "#!/bin/bash\ntrue", 0o644),
                ("translation", "locales/package.json", '{"version":"1"}', 0o644),
                ("translation", "locales/fr.json", '{"scripts":{"build":"test"}}', 0o644),
                ("translation", "locales/en.json", '{"messages":[0]}', 0o644),
                ("translation", "plugins/locales/es.json", '{"label":"Salir"}', 0o644)):
            with self.subTest(name=name):
                self.task.write_text(TASK.replace("translation codex", f"{profile} codex").replace("locales/fr.json", name))
                path = self.checkout / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(data)
                path.chmod(mode)
                self.git("add", "-A")
                self.git("commit", "-qm", "select fixture path")
                p = self.invoke()
                self.assertIn("Files: entries", p.stderr)
                self.assertFalse(self.log.read_text())
                self.assertFalse(self.state.exists())

    def declare_observer_scope(self, scope, name):
        task = TASK.replace("| Maintenance providers | translation", f"| Maintenance scope | {scope} |\n| Maintenance providers | {scope}")
        self.task.write_text(task.replace("locales/fr.json", name))
        self.git("commit", "-qam", "select observable maintenance phase")

    def wait_check(self, gate):
        base = self.git("rev-parse", gate["base"]).stdout.decode().strip()
        before = self.log.read_bytes()
        result = self.cli("task", "wait-check", str(self.task.relative_to(self.checkout)),
                          "--base", base, "--phase", "1", "--gate", gate["id"],
                          XDG_STATE_HOME=str(self.bin / "observer"))
        self.assertEqual(self.log.read_bytes(), before)
        return result

    def assert_profile_check(self, scope, name, kind):
        self.declare_observer_scope(scope, name)
        phase = self.invoke("--phase", "1", PROVIDER_FIXTURE_TARGET=name)
        self.assertEqual(phase.returncode, 0, phase.stdout + phase.stderr)
        path = (self.state.parent / "phase-1/gate.json").relative_to(self.checkout).as_posix()
        gate = json.loads(self.git("show", f"HEAD:{path}").stdout)
        self.assertIn("1/1 committed · final pending", self.cli("task", "status", "TST-003").stdout)
        self.assertEqual(gate["check_proof"], "profile-content-v1")
        self.assertEqual(gate["checks"], [f"{kind} {name}"])
        self.assertFalse((self.state.parent / "final-outcome.json").exists())
        for status in ("new_observation", "already_observed"):
            result = self.wait_check(gate)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            observation = json.loads(result.stdout)
            self.assertEqual((observation["status"], observation["check_kind"], observation["checks_passed"]),
                             (status, kind, 1))
            self.assertEqual(observation["checked_tree"], gate["reviewed_tree"])
            commit = observation["source_commit"]
            self.assertEqual(observation["receipt_blob"], self.git("rev-parse", f"{commit}:{path}").stdout.decode().strip())
            self.assertEqual(observation["phase_tree"], self.git("rev-parse", f"{commit}^{{tree}}").stdout.decode().strip())

    def test_wait_check_profiled_translation(self):
        self.assert_profile_check("translation", "locales/fr.json", "translation-catalog-v1")

    def test_wait_check_profiled_documentation(self):
        self.assert_profile_check("documentation", "docs/guides/greeting.md", "documentation-guide-v1")

    def test_wait_check_rejects_ambiguous_typed_record(self):
        name = "locales/fr.json"
        self.declare_observer_scope("translation", name)
        phase = self.invoke("--phase", "1")
        self.assertEqual(phase.returncode, 0, phase.stdout + phase.stderr)
        path = self.state.parent / "phase-1/gate.json"
        gate = json.loads(path.read_text())
        phase_commit = self.git("log", "-1", "--format=%H", "--", str(path)).stdout.decode().strip()
        message = self.git("show", "-s", "--format=%B", phase_commit).stdout.decode()
        check, = gate["checks"]
        literal = "grep -qx label locales/fr.json"
        original_task = self.task.read_text()
        unmarked = original_task.replace("| Maintenance providers | translation codex/claude |\n", "")
        for checks, proof, task_text in (
                ([check, check], "profile-content-v1", original_task),
                (["translation-catalog-v1 locales/it.json"], "profile-content-v1", original_task),
                (["documentation-guide-v1 " + name], "profile-content-v1", original_task),
                ([check], "staged-tree-v1", original_task),
                ([literal], None, original_task),
                ([check], "profile-content-v1", unmarked),
                ([literal], "staged-tree-v1", unmarked)):
            with self.subTest(checks=checks, proof=proof, changed_task=task_text == unmarked):
                self.git("read-tree", phase_commit)
                fields = dict(gate, checks=checks)
                if proof is None:
                    del fields["check_proof"]
                else:
                    fields["check_proof"] = proof
                path.write_text(json.dumps(fields))
                self.task.write_text(task_text)
                self.git("add", str(path), str(self.task))
                tree = self.git("write-tree").stdout.decode().strip()
                body = message.split("Maintenance-check-tree-v1: ")[0].replace(check + ": pass", ", ".join(checks) + ": pass")
                if proof is not None:
                    body += "Maintenance-check-tree-v1: " + tree
                commit = self.git("commit-tree", tree, "-p", gate["base"], "-m", body).stdout.decode().strip()
                self.git("update-ref", "HEAD", commit)
                result = self.wait_check(gate)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertEqual(json.loads(result.stdout)["status"], "unknown")

    def test_wait_check_invalid_reviewed_blob(self):
        self.declare_observer_scope("translation", "locales/fr.json")
        # Even-length ASCII is valid UTF-16LE input. Git converts it into a non-JSON staged blob.
        (self.checkout / ".git/info/attributes").write_text("locales/fr.json working-tree-encoding=UTF-16LE\n")
        valid = '{"label":"{name}"}'
        phase = self.invoke("--phase", "1", PROVIDER_FIXTURE_INVALID=valid)
        self.assertNotEqual(phase.returncode, 0, phase.stdout + phase.stderr)
        self.assertIn("translation-catalog-v1 failed on reviewed tree", phase.stderr)
        self.assertEqual((self.checkout / "locales/fr.json").read_text(), valid)
        gate = json.loads((self.state.parent / "phase-1/gate.json").read_text())
        self.assertNotIn("check_proof", gate)
        self.assertNotEqual(gate.get("status"), "accepted")
        result = self.wait_check(gate)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["reason"], "no_committed_result")
        self.assertFalse((self.bin / "observer").exists())

    def test_final_peer_inherits_driver_budget(self):
        result = self.invoke("--budget-usd", "0.37")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        args, = [json.loads(line) for line in self.log.with_suffix(".argv").read_text().splitlines()]
        self.assertIn("--max-budget-usd", args)
        self.assertEqual(args[args.index("--max-budget-usd") + 1], "0.37")
        self.assertEqual(args[args.index("--tools") + 1], "Read,Glob,Grep")
        gate = json.loads((self.state.parent / "phase-1/gate.json").read_text())
        self.assertNotIn("check_proof", gate)

    def test_final_peer_inherits_driver_timeout(self):
        phase = self.invoke("--phase", "1")
        self.assertEqual(phase.returncode, 0, phase.stderr)
        result = self.invoke("--timeout", "1", "--budget-usd", "0", PROVIDER_FIXTURE_SLOW_PEER="1")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no reply within 1s", result.stderr)
        args, = [json.loads(line) for line in self.log.with_suffix(".argv").read_text().splitlines()]
        self.assertNotIn("--max-budget-usd", args)
        self.assertFalse((self.state.parent / "final-outcome.json").exists())

    def test_reviewed_catalog_enforced_without_observer(self):
        name = "locales/fr.json"
        (self.checkout / ".git/info/attributes").write_text(f"{name} working-tree-encoding=UTF-16LE\n")
        valid = '{"label":"{name}"}'
        before = self.git("rev-parse", "HEAD").stdout
        result = self.invoke("--phase", "1", PROVIDER_FIXTURE_INVALID=valid)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("translation-catalog-v1 failed on reviewed tree", result.stderr)
        self.assertEqual((self.checkout / name).read_text(), valid)
        self.assertEqual(self.log.read_text().splitlines(), ["codex mcp capability-check", "codex exec implementer"])
        self.assertEqual(self.git("rev-parse", "HEAD").stdout, before)
        gate = json.loads((self.state.parent / "phase-1/gate.json").read_text())
        self.assertNotEqual(gate.get("status"), "accepted")

    def test_invalid_staged_guide_stops_before_repair_review(self):
        name = "docs/guides/greeting.md"
        self.task.write_text(TASK.replace("translation codex", "documentation codex").replace("locales/fr.json", name))
        self.git("commit", "-qam", "select guide")
        # Only the repair contains this placeholder. Git turns its line into invalid guide content.
        self.git("config", "filter.guide.clean", "sed 's/^Salut {name}$/---/'")
        (self.checkout / ".git/info/attributes").write_text(f"{name} filter=guide\n")
        before = self.git("rev-parse", "HEAD").stdout
        result = self.invoke("--phase", "1", PROVIDER_FIXTURE_TARGET=name)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("documentation-guide-v1 failed on reviewed tree", result.stderr)
        self.assertIn("Salut {name}", (self.checkout / name).read_text())
        self.assertIn(b"---", self.git("show", f":{name}").stdout)
        calls = self.log.read_text().splitlines()
        self.assertEqual(calls.count("codex exec implementer"), 2)
        self.assertEqual(calls.count("codex exec reviewer"), 1)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout, before)

    def test_final_package_checks_catalog_before_dispatch_and_reuse(self):
        self.check_final_package("locales/fr.json", "translation-catalog-v1")

    def test_final_package_checks_guide_before_dispatch_and_reuse(self):
        name = "docs/guides/greeting.md"
        self.task.write_text(TASK.replace("translation codex", "documentation codex").replace("locales/fr.json", name))
        self.git("commit", "-qam", "select guide")
        self.check_final_package(name, "documentation-guide-v1")

    def check_final_package(self, name, kind):
        phase = self.invoke("--phase", "1", PROVIDER_FIXTURE_TARGET=name)
        self.assertEqual(phase.returncode, 0, phase.stderr)
        path = self.checkout / name
        working = path.read_bytes().replace(b"Salut", b"Bonjour")
        path.write_bytes(working)
        attributes = self.checkout / ".git/info/attributes"
        self.git("config", "filter.content.clean", "sed 's/.*/---/'")
        outcome = self.state.parent / "final-outcome.json"
        for cached in (False, True):
            with self.subTest(cached=cached):
                calls = self.log.read_bytes()
                previous = outcome.read_bytes() if cached else None
                index_blob = self.git("show", f":{name}").stdout
                head = self.git("rev-parse", "HEAD").stdout
                attributes.write_text(f"{name} filter=content\n")
                # Only the private review index gets this conversion. The working file stays valid.
                result = self.invoke(PROVIDER_FIXTURE_TARGET=name)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(f"{kind} failed on reviewed tree", result.stderr)
                self.assertEqual(self.log.read_bytes(), calls)
                self.assertEqual(path.read_bytes(), working)
                self.assertEqual(self.git("show", f":{name}").stdout, index_blob)
                self.assertEqual(self.git("rev-parse", "HEAD").stdout, head)
                self.assertEqual(outcome.read_bytes() if outcome.exists() else None, previous)
                attributes.unlink()
                result = self.invoke(PROVIDER_FIXTURE_TARGET=name)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.log.read_bytes()[len(calls):].splitlines(), [] if cached else [b"claude -p reviewer"])
                self.assertEqual(json.loads(outcome.read_text())["status"], "passed")

    def test_final_repair_checks_staged_guide_without_observer(self):
        name, extra = "docs/guides/greeting.md", "docs/tutorials/final.md"
        self.task.write_text(TASK.replace("translation codex", "documentation codex")
                             .replace("locales/fr.json", f"{name}, {extra}"))
        self.git("commit", "-qam", "select guide and tutorial")
        (self.checkout / ".git/info/attributes").write_text(f"{extra} working-tree-encoding=UTF-16LE\n")
        phase = self.invoke("--phase", "1", PROVIDER_FIXTURE_TARGET=name)
        self.assertEqual(phase.returncode, 0, phase.stdout + phase.stderr)
        before = self.git("rev-parse", "HEAD").stdout
        result = self.invoke(PROVIDER_FIXTURE_TARGET=name, PROVIDER_FIXTURE_FINAL_FILE=extra)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("documentation-guide-v1 failed on reviewed tree", result.stderr)
        self.assertEqual((self.checkout / extra).read_text(), "# Final\n")
        self.assertEqual(self.git("rev-parse", "HEAD").stdout, before)
        self.assertFalse((self.state.parent / "final-outcome.json").exists())

    def test_blocks_invalid_catalog_after_writer(self):
        p = self.invoke(PROVIDER_FIXTURE_INVALID='{"scripts":{"build":"demo"}}')
        self.assertIn("translation-catalog-v1 failed on reviewed tree", p.stderr)
        self.assertEqual(self.log.read_text().splitlines(), ["codex mcp capability-check", "codex exec implementer"])

    def test_documentation_profile_end_to_end(self):
        name = "docs/guides/greeting.md"
        self.task.write_text(TASK.replace("translation codex", "documentation codex").replace("locales/fr.json", name))
        self.git("commit", "-qam", "select guide")
        p = self.invoke(PROVIDER_FIXTURE_TARGET=name, PROVIDER_FIXTURE_CLAUDE_RESULT="single")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.log.read_text().splitlines()[-1], "claude -p reviewer")

        self.assert_peer_usage(1)
        receipt_path, = (self.state.parent / "final/dispatches").glob("*.json")
        receipt = json.loads(receipt_path.read_text())
        self.assertEqual(receipt["dispatch_cwd"], str(self.checkout))
        self.assertLessEqual(receipt["started"], receipt["provider_started"])
        self.assertLessEqual(receipt["provider_finished"], receipt["finished"])
        self.assertEqual(receipt["effective_model"], "fixture-claude")
        transcript, = (self.bin / "claude-home/projects").glob("*/*.jsonl")
        record = json.loads(transcript.read_text())
        record["timestamp"] = receipt["started"]  # Inside the driver reservation, before the peer call.
        transcript.write_text(json.dumps(record) + "\n")
        self.assert_peer_usage(0)

    def assert_peer_usage(self, verified):
        doctor = self.cli("doctor", "--usage", "TST-003")
        report = self.cli("task", "report", "--usage", "TST-003")
        for p in (doctor, report):
            self.assertEqual(p.returncode, 0, p.stderr)
        for text in (doctor.stdout, (self.checkout / report.stdout.strip()).read_text()):
            self.assertIn(f"Claude final review (reviewer): {verified}/1 recorded dispatches", text)
            if verified:
                self.assertIn("responses 1, uncached input 19, cache reads 3, cache writes 2, output 7", text)
            else:
                self.assertIn("Observed Claude usage (reviewer): responses unknown", text)

    def test_peer_usage_excludes_format_retry(self):
        p = self.invoke(PROVIDER_FIXTURE_CLAUDE_RESULT="retry")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.log.read_text().splitlines().count("claude -p reviewer"), 2)
        self.assert_peer_usage(0)

    def test_peer_usage_excludes_uuid_in_reply_text(self):
        p = self.invoke(PROVIDER_FIXTURE_CLAUDE_RESULT="spoof")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assert_peer_usage(0)

    def test_rejects_invalid_phase_before_opening_run(self):
        for n in ("0", "-1", "2", "missing"):
            with self.subTest(phase=n):
                p = self.invoke("--phase", n)
                self.assertNotEqual(p.returncode, 0)
                self.assertIn("--phase", p.stderr)
                self.assertFalse(self.state.exists())
                self.assertFalse(self.log.read_text())

    def test_custom_check_and_pinned_readiness_never_execute(self):
        marker = self.bin / "unexpected-check"
        command = f"touch '{marker}'"
        p = self.invoke("--check", command)
        self.assertIn("--check", p.stderr)
        self.assertFalse(self.state.exists())
        ready = self.checkout / "readiness.sh"
        ready.write_text(command)
        self.git("add", ready.name)
        self.git("commit", "-qm", "pin synthetic readiness")
        self.git("config", "agents.readinessCheck", ready.name)
        p = self.invoke()
        self.assertIn("agents.readinessCheck", p.stderr)
        self.assertFalse(marker.exists())
        self.assertFalse(self.log.read_text())

    def test_unrelated_or_modified_bookkeeping_blocks_final(self):
        p = self.invoke("--phase", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        phase_head = self.git("rev-parse", "HEAD").stdout.decode().strip()
        before = self.log.read_text()
        for name in ("docs/areas/unrelated.txt", "docs/areas/tst.md", "docs/tasks_manager/_active.md",
                     "docs/tasks_manager/_reports/other.md", str(Path(STATE).parent / "unexpected.md")):
            with self.subTest(name=name):
                path = self.checkout / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("a") as f:
                    f.write("\nUnrelated new content.\n")
                # A subsequent external commit is also outside the recorded producer output.
                self.git("add", name)
                self.git("commit", "-qm", "external fixture edit")
                p = self.invoke()
                self.assertIn("outside declared files", p.stderr)
                self.assertEqual(self.log.read_text(), before)
                self.git("reset", "--hard", phase_head)

    def test_final_accepts_only_outputs_of_actual_phase_and_repair(self):
        phase = self.invoke("--phase", "1")
        self.assertEqual(phase.returncode, 0, phase.stdout + phase.stderr)
        before = self.log.read_text()
        head = self.git("rev-parse", "HEAD").stdout
        directory = self.state.parent / "phase-1"
        findings = directory / "findings-1.md"
        original = findings.read_bytes()
        phantom = directory / "findings-999.md"
        for change in ("untracked", "staged", "modified", "renamed", "receipt", "fake-final"):
            with self.subTest(change=change):
                supplied = phantom
                if change == "renamed":
                    findings.rename(phantom)
                elif change == "modified":
                    findings.write_bytes(original + b"Different finding.\n")
                elif change == "receipt":
                    supplied = directory / "dispatches" / ("a" * 64 + ".json")
                    supplied.write_text('{"status":"completed"}')
                elif change == "fake-final":
                    supplied = self.state.parent / "final-outcome.json"
                    supplied.write_text('{"status":"passed"}')
                else:
                    phantom.write_bytes(original)
                if change == "staged":
                    self.git("add", str(phantom))
                index = self.git("diff", "--cached", "--binary").stdout
                p = self.invoke()
                self.assertNotEqual(p.returncode, 0)
                self.assertIn("outside declared files", p.stderr)
                self.assertEqual(self.log.read_text(), before)
                self.assertEqual(self.git("rev-parse", "HEAD").stdout, head)
                self.assertEqual(self.git("diff", "--cached", "--binary").stdout, index)
                if change == "staged":
                    self.git("reset", "--", str(phantom))
                supplied.unlink(missing_ok=True)
                findings.write_bytes(original)
        self.assertEqual(self.invoke().returncode, 0)
        self.assertEqual(self.log.read_text()[len(before):].splitlines(), ["claude -p reviewer"])
        self.assertFalse(phantom.exists())

    def test_surprise_output_during_final_call_never_reaches_commit(self):
        phase = self.invoke("--phase", "1")
        self.assertEqual(phase.returncode, 0, phase.stderr)
        head = self.git("rev-parse", "HEAD").stdout
        result = self.invoke(PROVIDER_FIXTURE_DURING_PEER="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("findings-999.md", result.stderr)
        self.assertFalse((self.state.parent / "final-outcome.json").exists())
        self.assertEqual(self.git("rev-parse", "HEAD").stdout, head)
        self.assertEqual(self.git("diff", "--cached", "--name-only").stdout, b"")
        self.assertEqual(self.log.read_text().splitlines().count("claude -p reviewer"), 1)

    def test_git_stages_exact_bytes_from_producer(self):
        report = Path(STATE).parent / "phase-1/report.md"
        (self.checkout / ".git/info/attributes").write_text(f"{report.as_posix()} text\n")
        head = self.git("rev-parse", "HEAD").stdout
        result = self.invoke("--phase", "1", PROVIDER_FIXTURE_CRLF_REPORT="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"staged maintenance output differs from producer receipt: {report.as_posix()}", result.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout, head)
        self.assertNotIn("claude", self.log.read_text())

    def test_worker_cannot_supply_driver_bookkeeping(self):
        p = self.invoke(PROVIDER_FIXTURE_BOOKKEEPING="1")
        self.assertIn("worker changed driver-owned bookkeeping", p.stderr)
        self.assertEqual(self.log.read_text().splitlines(), ["codex mcp capability-check", "codex exec implementer"])

    def test_outside_work_stops_before_review(self):
        p = self.invoke(PROVIDER_FIXTURE_OUTSIDE="1")
        self.assertIn("outside declared files", p.stderr)
        self.assertEqual(self.log.read_text().splitlines(), ["codex mcp capability-check", "codex exec implementer"])

    def test_conflict_and_changed_binding_stop_before_spawn(self):
        for args in (("--harness", "claude"), ("--no-final-review",), ("--driver-cmd", "arbitrary")):
            self.assertNotEqual(self.invoke(*args).returncode, 0)
            self.assertFalse(self.log.read_text())
        self.assertEqual(self.invoke("--dry-run").returncode, 0)
        original = self.state.read_text()
        self.state.write_text(original.replace("maintenance_providers: translation", "maintenance_providers: documentation"))
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertFalse(self.log.read_text())
        self.state.write_text(original)
        self.task.write_text(TASK.replace("translation codex/claude", "documentation codex/claude"))
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertFalse(self.log.read_text())

    def test_mandatory_phase_peer_and_native_final_are_preserved(self):
        for gate, rule, problem in (("phase", {"providers": ["claude"]}, "incompatible"),
                                    ("final", {"perspectives": ["blind"]}, "additional native")):
            with self.subTest(gate=gate):
                directory = self.checkout / ".agents"
                directory.mkdir(exist_ok=True)
                (directory / "review-policy.json").write_text(json.dumps({"version": 1, "gates": {gate: rule}}))
                self.git("add", ".agents/review-policy.json")
                self.git("commit", "-qm", "require extra review")
                p = self.invoke()
                self.assertIn(problem, p.stderr)
                self.assertFalse(self.log.read_text())
                shutil.rmtree(self.state.parent)

    def test_large_final_and_changed_policy_are_preserved(self):
        large = self.invoke("--mode", "large")
        self.assertIn("additional native review jobs", large.stderr)
        self.assertFalse(self.log.read_text())
        directory = self.checkout / ".agents"
        directory.mkdir(exist_ok=True)
        (directory / "review-policy.json").write_text(json.dumps({"version": 1, "gates": {"phase": {"providers": ["claude"]}}}))
        self.git("add", ".agents/review-policy.json")
        self.git("commit", "-qm", "require phase peer")
        changed = self.invoke()
        self.assertIn("changed after", changed.stderr)
        self.assertFalse(self.log.read_text())


if __name__ == "__main__":
    unittest.main()
