"""One real scripted phase with fake providers, then only passive observer entry points."""
import contextlib
import io
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
AT = ROOT / "plugins/agents-core/bin/at"
sys.path.insert(0, str(ROOT / "plugins/agents-tasks/skills/task-ledger/scripts"))
import maintenance_check
import task_brief


class MaintenanceCheck(unittest.TestCase):
    def test_typed_observation_requires_declared_and_valid_reviewed_input(self):
        # Supply consistent receipt metadata to the observer in memory. All task and
        # input blobs come from one real Git snapshot. No phase commit or provider is needed.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(["git", "-C", root, *args], text=True).strip()

            git("init", "-q")
            task = "TST-003"
            task_file = "docs/tasks_manager/_todos/TST-003-F_greeting.md"
            path = root / task_file
            path.parent.mkdir(parents=True)
            declaration = ("| Task ID | TST-003 |\n| Maintenance scope | translation |\n"
                           "| Maintenance providers | translation codex/claude |\n## Greeting\n"
                           "### Phases\n#### Phase 1: Greeting\nFiles: locales/fr.json\n")
            (root / "locales").mkdir()
            args = SimpleNamespace(phase=1, base="a" * 40, gate="b" * 32, task_file=task_file)
            phase_commit = "c" * 40
            gate_path = f"docs/tasks_manager/_runs/{task}/phase-1/gate.json"
            git_read = maintenance_check.git
            fr, it = "locales/fr.json", "locales/it.json"
            valid = b'{"label":"salut"}'
            both = declaration.replace(fr, fr + ", locales/de.json")
            for name, data, original, reviewed, checked in (
                    (it, b"invalid", declaration, declaration, [it]),
                    (it, valid, declaration, declaration, [it]),
                    (fr, b"invalid", declaration, declaration, [fr]),
                    (fr, valid, declaration.replace("translation codex", "documentation codex"), declaration, [fr]),
                    (it, valid, declaration, declaration.replace(fr, it), [it]),
                    (fr, valid, both, both, [fr]),
                    (fr, valid, both, both, ["locales/de.json", fr]),
                    (fr, valid + b" " * maintenance_check.MAX_BLOB, declaration, declaration, [fr])):
                with self.subTest(name=name, length=len(data), original=original, reviewed=reviewed, checked=checked):
                    path.write_text(original)
                    git("add", str(path))
                    base_tree = git("write-tree")
                    path.write_text(reviewed)
                    (root / name).write_bytes(data)
                    git("add", ".")
                    tree = git("write-tree")
                    checks = ["translation-catalog-v1 " + file for file in checked]
                    gate = dict(id=args.gate, status="accepted", checks=checks, check_proof="profile-content-v1",
                                base=args.base, reviewed_tree=tree)
                    message = (f"What changed:\n- Greeting\n\nWhy:\n- {task_file}\n\nChecks:\n- {', '.join(checks)}: pass\n"
                               f"- reviews: PASS\n\nMaintenance-check-tree-v1: {tree}")
                    metadata = {
                        ("rev-parse", "--verify", args.base + "^{commit}"): args.base,
                        ("show", "-s", "--format=%P", "--no-show-signature", phase_commit): args.base,
                        ("show", "-s", "--format=%s", "--no-show-signature", phase_commit): f"feat: {task} phase 1 — greeting",
                        ("show", "-s", "--format=%b", "--no-show-signature", phase_commit): message,
                        ("rev-parse", "--verify", phase_commit + "^{tree}"): tree,
                        ("rev-parse", "--verify", f"{phase_commit}:{gate_path}"): "d" * 40,
                    }
                    def read(repo, *cmd):
                        if cmd in metadata:
                            return metadata[cmd]
                        return git_read(repo, *(tree if v in (args.base, phase_commit) else v for v in cmd))

                    read_blob = maintenance_check.blob
                    def committed_blob(repo, rev, filename):
                        if filename == gate_path:
                            return json.dumps(gate)
                        return read_blob(repo, base_tree if rev == args.base else tree, filename)

                    with (patch.object(maintenance_check, "git", side_effect=read),
                          patch.object(maintenance_check, "blob", side_effect=committed_blob)):
                        common = root / ".git"
                        for proof in ("profile-content-v1", "staged-tree-v1"):
                            gate["check_proof"] = proof
                            with self.subTest(proof=proof), self.assertRaises(ValueError):
                                base_scope = maintenance_check.scope(root, args.base, args, task, common)
                                maintenance_check.observe(root, args, task, common, phase_commit, base_scope)

    def test_historical_translation_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            repo, observer = home / "producer", home / "observer"
            fixture = ROOT / "scripts/tests/fixtures/task-brief"
            shutil.copytree(fixture, repo, ignore=shutil.ignore_patterns("_todos"))
            env = dict(PATH=os.environ["PATH"], HOME=tmp, XDG_STATE_HOME=str(home / "state"),
                       AT_TASKS_ROOT=str(ROOT / "plugins/agents-tasks"),
                       GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                       GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                       GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")
            def cmd(*args, cwd=repo):
                proc = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=30)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                return proc.stdout.strip()

            task_path = "docs/tasks_manager/_todos/TST-005-F_save.md"
            path = repo / task_path
            path.parent.mkdir(parents=True)
            path.write_text("| Field | Value |\n|---|---|\n| Task ID | TST-005 |\n| Repos | producer |\n"
                            "| Maintenance scope | translation |\n| Status | open |\n| Type | F |\n| Area | tst |\n"
                            "| Created | 2026-12-01T10:00:00 |\n| Updated | 2026-12-01T10:00:00 |\n| Priority | medium |\n"
                            "| Source | add-task |\n\n## French save label\n"
                            "### Phases\n#### Phase 1: Polish label\nFiles: docs/areas/fr.txt\n"
                            "- [ ] Verify French spelling\n\n### Acceptance criteria\n- [ ] French label preserved\n")
            (repo / "docs/areas/fr.txt").write_text("Enregistrer")
            cmd("git", "init", "-q")
            cmd("git", "add", ".")
            cmd("git", "commit", "-qm", "seed French translation")
            # Bootstrapping the run can make its own metadata commit. Use the actual gate's base below.
            fake = home / "provider.py"
            calls = home / "calls"
            env["CALL_LOG"] = str(calls)
            gate_path = "docs/tasks_manager/_runs/TST-005/phase-1/gate.json"
            env["PENDING_GATE"] = str(home / "pending.json")
            fake.write_text(
                "#!/usr/bin/env python3\nimport os, json\nfrom pathlib import Path\n"
                "with open(os.environ['CALL_LOG'], 'a') as log: print(os.environ['AT_TASK_ROLE'], file=log)\n"
                "if os.environ['AT_TASK_ROLE'] == 'implementer':\n"
                f"    Path(os.environ['PENDING_GATE']).write_bytes(Path({gate_path!r}).read_bytes())\n"
                "    Path('docs/areas/fr.txt').write_text('Enregistrer\\n')\n"
                "    reply = '## Status: DONE\\n## Summary: Normalized French label newline'\n"
                "else: reply = '## Status: DONE\\n## Verdict: PASS\\n## Findings: 0 (C:0 I:0 M:0)'\n"
                "print(json.dumps({'type':'result', 'result':reply}))\n")
            fake.chmod(0o700)
            file_check = "grep -qx Enregistrer docs/areas/fr.txt"
            comma_check = "test -n 'un, deux'"
            cmd(AT, "task", "run", "TST-005", "--phase", "1", "--harness", "claude",
                "--mode", "small", "--driver-cmd", str(fake), "--check", file_check, "--check", comma_check)
            after = cmd("git", "rev-parse", "HEAD")
            gate = json.loads(cmd("git", "show", f"{after}:{gate_path}"))
            pending = json.loads((home / "pending.json").read_text())
            self.assertNotEqual(pending.get("status"), "accepted")
            self.assertEqual(pending["id"], gate["id"])
            base = cmd("git", "rev-parse", pending["base"])
            self.assertEqual(gate["status"], "accepted")
            self.assertTrue(calls.read_text().splitlines())
            cmd("git", "worktree", "add", "--quiet", "--detach", str(observer), base)
            flags = ["wait-check", task_path, "--base", base, "--phase", "1", "--gate", pending["id"]]
            forbidden = home / "bin"
            forbidden.mkdir()
            seen_calls = calls.read_bytes()
            for name in ("claude", "codex"):
                stub = forbidden / name
                stub.write_text('#!/bin/sh\necho unexpected >> "$CALL_LOG"\nexit 99\n')
                stub.chmod(0o700)
            env["PATH"] = str(forbidden) + ":" + env["PATH"]
            waiting = subprocess.run([AT, "task", *flags], cwd=observer, env=env,
                                     capture_output=True, text=True, timeout=15)
            self.assertEqual(waiting.returncode, 1)
            self.assertEqual(json.loads(waiting.stdout)["reason"], "no_committed_result")
            self.assertFalse((home / "state/agents-template/check-observations").exists())
            # Build historical commits with the driver's real message and parent. Each differs from the
            # accepted phase by only one field. Publish them, in turn, through the observer's branch ref.
            phase_commit = cmd("git", "log", "-1", "--format=%H", after, "--", gate_path)
            variants = home / "variants"
            cmd("git", "worktree", "add", "--quiet", "--detach", str(variants), phase_commit)
            msg = cmd("git", "show", "-s", "--format=%B", phase_commit)
            phase_tree = cmd("git", "rev-parse", phase_commit + "^{tree}")
            trailer = f"Maintenance-check-tree-v1: {phase_tree}"
            self.assertTrue(msg.endswith(trailer))
            self.assertEqual(gate["check_proof"], "staged-tree-v1")

            gate_bytes = (variants / gate_path).read_bytes()

            def variant(fields, message, content="Enregistrer\n"):
                target = variants / "docs/areas/fr.txt"
                if content is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_text(content)
                (variants / gate_path).write_bytes(gate_bytes if fields == gate else json.dumps(fields).encode())
                cmd("git", "add", "-A", cwd=variants)
                tree = cmd("git", "write-tree", cwd=variants)
                return cmd("git", "commit-tree", tree, "-p", base, "-m", message)

            history = []
            for fields in ({"id": "0" * 32}, {"reviewed_tree": "0" * len(base)},
                           {"reviewed_tree": cmd("git", "rev-parse", base + "^{tree}")},
                           {"checks": ["unrecorded check"]},
                           {"checks": [", ".join(gate["checks"])]}):
                history.append(variant(dict(gate, **fields), msg))
            legacy = dict(gate)
            del legacy["check_proof"]
            legacy_msg = msg.removesuffix(trailer).rstrip()
            display = ", ".join(gate["checks"])
            single_msg = legacy_msg.replace(display + ": pass", file_check + ": pass")
            history.append(variant(gate, legacy_msg))
            for checks in ([display], gate["checks"], display.split(", ")):
                history.append(variant(dict(legacy, checks=checks), legacy_msg))
            single = dict(legacy, checks=[file_check])
            for content in (None, "Mutated\n"):
                history.append(variant(single, single_msg, content))
                history.append(variant(gate, msg, content))
            # The legacy format can still prove one literal file check on identical reviewed content.
            legacy_ok = variant(single, single_msg)
            cmd("git", "update-ref", "--no-deref", "HEAD", legacy_ok, cwd=variants)
            saved_state = env["XDG_STATE_HOME"]
            env["XDG_STATE_HOME"] = str(home / "legacy-state")
            old = json.loads(cmd(AT, "task", *flags, cwd=variants))
            self.assertEqual((old["checks_passed"], old["checked_tree"]), (1, gate["reviewed_tree"]))
            env["XDG_STATE_HOME"] = saved_state
            history.append(after)
            cmd("git", "update-ref", "--no-deref", "HEAD", history[0], base, cwd=observer)
            elapsed = []
            def advance(seconds):
                elapsed.append(seconds)
                index = len(elapsed)
                cmd("git", "update-ref", "--no-deref", "HEAD", history[index], history[index - 1], cwd=observer)

            out = io.StringIO()
            with (patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(out),
                  patch.object(maintenance_check, "time", SimpleNamespace(monotonic=lambda: sum(elapsed), sleep=advance))):
                self.assertEqual(task_brief.main(["--root", str(observer), *flags, "--timeout", str(55 * (len(history) - 1))]), 0)
            first = json.loads(out.getvalue())
            self.assertEqual(elapsed, [55] * (len(history) - 1))
            self.assertEqual(first["status"], "new_observation")
            self.assertEqual((first["checks_passed"], first["source_commit"]), (2, phase_commit))
            self.assertEqual((first["checked_tree"], first["phase_tree"]), (gate["reviewed_tree"], phase_tree))
            self.assertEqual(first["receipt_blob"], cmd("git", "rev-parse", phase_commit + ":" + gate_path))
            def observe(checkout):
                return json.loads(cmd(AT, "task", *flags, cwd=checkout))["status"]
            self.assertEqual(observe(repo), "already_observed")
            # The next subscriber registers after completion. Two contenders share one atomic receipt.
            env["XDG_STATE_HOME"] = str(home / "concurrent")
            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertCountEqual(pool.map(observe, (repo, observer)), ["new_observation", "already_observed"])
            wrong = subprocess.run([AT, "task", *flags[:-1], "0" * 32], cwd=observer, env=env,
                                   capture_output=True, text=True, timeout=15)
            self.assertEqual((wrong.returncode, json.loads(wrong.stdout)["status"]), (1, "unknown"))
            # A subscriber can recover its receipt after this checkout moves beyond the result.
            cmd("git", "update-ref", "--no-deref", "HEAD", base, after, cwd=observer)
            self.assertEqual(observe(observer), "already_observed")
            directory = home / "concurrent/agents-template/check-observations"
            receipt, = directory.iterdir()
            receipt.write_text("null")
            broken = subprocess.run([AT, "task", *flags], cwd=observer, env=env,
                                    capture_output=True, text=True, timeout=15)
            self.assertEqual((broken.returncode, json.loads(broken.stdout)["status"]), (1, "unknown"))
            # Change an already-open ancestor as the exclusive receipt file is created. All writes,
            # publication and cleanup must stay with the opened directory.
            state = home / "race"
            original = home / "saved-state"
            diversion = repo / "diversion"
            for parent in (state, diversion):
                parent.mkdir(mode=0o700)
                (parent / "agents-template").mkdir(mode=0o700)
                (parent / "agents-template/check-observations").mkdir(mode=0o700)
            env["XDG_STATE_HOME"] = str(state)
            opened = os.open
            def swap(path, flags, *args, **kwargs):
                if flags & os.O_CREAT and not original.exists():
                    state.rename(original)
                    state.symlink_to(diversion, target_is_directory=True)
                return opened(path, flags, *args, **kwargs)
            with (patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(io.StringIO()),
                  patch.object(os, "open", side_effect=swap)):
                self.assertEqual(task_brief.main(["--root", str(repo), *flags]), 0)
            self.assertEqual(len(list((original / "agents-template/check-observations").iterdir())), 1)
            self.assertEqual(list((diversion / "agents-template/check-observations").iterdir()), [])
            redirected = subprocess.run([AT, "task", *flags], cwd=repo, env=env,
                                        capture_output=True, text=True, timeout=15)
            self.assertEqual((redirected.returncode, json.loads(redirected.stdout)["status"]), (1, "unknown"))
            self.assertEqual(calls.read_bytes(), seen_calls)


if __name__ == "__main__":
    unittest.main()
