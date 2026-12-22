"""Fresh Codex acceptance worker for a public, standalone Linux executable."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile


def _profile(executable, workspace, checkout):
    # The npm launcher re-execs the installed native binary inside Codex's sandbox.
    # Expose those binaries, system runtime files and the validator's empty work area.
    resolved = Path(executable).resolve()
    binaries = [resolved]
    if resolved.name == "codex.js" and resolved.parent.name == "bin":
        binaries.extend(resolved.parent.parent.glob("node_modules/@openai/codex-*/vendor/*/bin/codex"))
    fs = {":minimal": "read", str(workspace): "write", str(checkout.resolve()): "deny"}
    for binary in binaries:
        fs[str(binary)] = "read"
    rules = ", ".join(json.dumps(k) + "=" + json.dumps(v) for k, v in fs.items())
    return ["-c", 'default_permissions="validator"', "-c", f"permissions.validator.filesystem={{{rules}}}",
            "-c", "permissions.validator.network.enabled=false", "-c", 'approval_policy="never"',
            "-c", 'shell_environment_policy.inherit="none"', "-c", 'shell_environment_policy.set={PATH="/usr/bin:/bin"}']


def _probe(harness, directory, env=None):
    executable = shutil.which(harness.driver_cmd or "codex")
    if not executable:
        return "Codex executable unavailable"
    private = directory / "private-probe"
    private.touch()
    workspace = directory / "public"
    workspace.mkdir()
    flags = _profile(executable, workspace, harness.repo)
    test = 'test ! -r "$1" && test ! -r "$2" && printf ok > probe && test "$(cat probe)" = ok'
    try:
        proc = subprocess.run([executable, "sandbox", "-C", str(workspace), "-P", "validator",
                               "--include-managed-config", *flags, "--", "/bin/sh", "-c", test,
                               "probe", str(private), str(harness.repo.resolve())], cwd=workspace,
                              capture_output=True, timeout=15, check=False, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"isolated test workspace unavailable ({type(exc).__name__})"
    if proc.returncode:
        return "Codex filesystem probe failed: need private workspace write access with host checkout reads denied"
    (workspace / "probe").unlink()
    return None


def preflight(harness, public_interface):
    if not harness.supports_blind or sys.platform != "linux":
        return "blind validation needs a fresh isolated validator; use a public-interface test host or Codex on supported Linux"
    if not public_interface:
        return "blind validation requires --public-interface pointing to an exported standalone ELF executable"
    artifact = Path(public_interface)
    if not artifact.is_absolute() or not artifact.is_file() or not os.access(artifact, os.X_OK):
        return "blind --public-interface must be the absolute path of an exported standalone executable"
    try:
        with artifact.open("rb") as stream:
            if stream.read(4) != b"\x7fELF":
                return "blind --public-interface needs an exported ELF binary; a source file would reveal implementation"
        with tempfile.TemporaryDirectory() as scratch:
            return _probe(harness, Path(scratch))
    except OSError as exc:
        return f"cannot prepare the blind public interface ({type(exc).__name__})"


def _tests(workspace):
    """Keep runnable public tests as inert text. Never follow links out of the scratch area."""
    root = workspace / "tests"
    if root.is_symlink() or not root.is_dir():
        return {}
    files = {}
    total = 0
    for path in sorted(root.glob("*")):
        if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
            continue
        total += path.stat().st_size
        if total > 262144:
            raise ValueError("blind test sources exceed the 256 KiB evidence limit")
        files[path.name] = path.read_text(encoding="utf-8")
    return files


def _export_cli(original, workspace):
    """Keep the original argv[0] basename for binaries that dispatch on it."""
    bundle = workspace / "public-bin"
    bundle.mkdir()
    program = bundle / original.name
    shutil.copyfile(original, program)
    program.chmod(0o500)
    entry = workspace / "public-cli"
    entry.write_text('#!/bin/sh\nexec ' + shlex.quote(str(program)) + ' "$@"\n', encoding="utf-8")
    entry.chmod(0o500)


def _replay(harness, directory, executable, artifact, tests):
    """Run the retained entry point with the original public binary in a clean sandbox."""
    if not tests.get("test_acceptance.py", "").strip():
        return {"exit_code": None, "reason": "missing tests/test_acceptance.py"}
    root = directory / "replay"
    root.mkdir()
    _export_cli(artifact, root)
    folder = root / "tests"
    folder.mkdir()
    for name, source in tests.items():
        (folder / name).write_text(source, encoding="utf-8")
    # Discovery fails closed on empty suites. -I keeps user site, PYTHONPATH and cwd out.
    driver = ("import sys, unittest\n"
              "suite = unittest.defaultTestLoader.discover('tests', pattern='test_acceptance.py')\n"
              "if not suite.countTestCases(): sys.exit('no acceptance tests discovered')\n"
              "sys.exit(0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)")
    argv = [executable, "sandbox", "-C", str(root), "-P", "validator", "--include-managed-config",
            *_profile(executable, root, harness.repo), "--", "/usr/bin/python3", "-I", "-c", driver]
    # The sandbox CLI needs no provider login. Never let a generated test inherit host secrets.
    env = {"HOME": str(directory / "replay-home"), "PATH": os.defpath}
    Path(env["HOME"]).mkdir()
    node = shutil.which("node")
    if node:
        env["PATH"] += os.pathsep + str(Path(node).resolve().parent)
    trial = harness._sh("blind-acceptance-check", argv, cwd=root, stdin=subprocess.DEVNULL, env=env)
    return {"exit_code": trial.returncode, "stdout": trial.stdout[-4096:], "stderr": trial.stderr[-4096:]}


def _verify_reply(harness, directory, executable, original, reply, tests):
    from task_objective import atomic_text
    from task_run import DispatchError, parse_verdict

    try:
        observation = _replay(harness, directory, executable, original, tests)
    except (DispatchError, OSError) as exc:
        observation = {"exit_code": None, "reason": f"acceptance command unavailable ({type(exc).__name__})"}
    payload = json.dumps({"tests": tests, "execution": observation}, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    name = "blind-tests-" + hashlib.sha256(payload.encode()).hexdigest()[:16] + ".json"
    target = harness.log.parent / "final" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_text(target, payload)
    if parse_verdict(reply) == "PASS" and observation["exit_code"] != 0:
        problem = observation.get("reason", f'acceptance command exited {observation["exit_code"]}')
        reply = ("## Status: DONE_WITH_CONCERNS\n## Verdict: FAIL\n## Spec satisfied: no\n"
                 f"## Findings: 1 (C:1 I:0 M:0)\n1. [C] Public acceptance could not be verified: {problem}.")
    return reply + f"\nRetained public tests and execution result: final/{name}\n"


def validate(harness, criteria, public_interface):
    from task_run import DispatchError
    blocker = preflight(harness, public_interface)
    if blocker:
        raise DispatchError(blocker)
    harness._last.usage = {}
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        blocker = _probe(harness, directory)
        if blocker:
            raise DispatchError(blocker)
        workspace = directory / "public"
        original_dir = directory / "original"
        original_dir.mkdir()
        original = original_dir / Path(public_interface).name
        shutil.copyfile(public_interface, original)
        _export_cli(original, workspace)
        executable = shutil.which(harness.driver_cmd or "codex")
        codex_home = directory / "provider"
        codex_home.mkdir(mode=0o700)
        # Reuse the owner's provider login without sharing instructions, memories, plugins
        # or session history. The sandbox probe denied reads in this sibling directory.
        auth = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "auth.json"
        if auth.is_file():
            (codex_home / "auth.json").symlink_to(auth.resolve())
        env = dict(os.environ, CODEX_HOME=str(codex_home), AT_TASK_ROLE="spec-validator")
        for key in ("CODEX_SESSION_ID", "CODEX_THREAD_ID", "CLAUDECODE", "CLAUDE_CODE_SESSION_ID"):
            env.pop(key, None)
        out = directory / "reply"
        cmd = [executable, "exec", "-C", str(workspace), "--ignore-user-config", "--ignore-rules",
               "--ephemeral", "--skip-git-repo-check", "--json", "--disable", "apps", "--disable", "plugins",
               "--disable", "multi_agent", "--disable", "multi_agent_v2", "--disable", "memories",
               "-c", 'web_search="disabled"', *_profile(executable, workspace, harness.repo),
               "-o", str(out), *(["-m", harness.strong] if harness.strong else [])]
        if harness.strong_effort:
            cmd.extend(["-c", "model_reasoning_effort=" + json.dumps(harness.strong_effort)])
        prompt = ("You are an independent spec-validator. The exported public CLI is ./public-cli. "
                  "Write Python unittest cases in tests/test_acceptance.py and run them. The execution worker independently reruns this retained entry point with a fresh copy of the binary. Judge each criterion only "
                  "from public calls and their observed outputs. Return the commands, observations, and "
                  "## Status: DONE | DONE_WITH_CONCERNS | BLOCKED, ## Verdict: PASS | FAIL, "
                  "## Spec satisfied: yes | no. A missing executable check cannot pass.\n\n"
                  f"Acceptance criteria:\n{criteria}")
        proc = harness._sh("spec-validator", cmd + ["-"], cwd=workspace, input=prompt, env=env)
        if proc.returncode or not out.is_file():
            raise DispatchError(f"isolated spec-validator exited {proc.returncode} without usable evidence")
        try:
            tests = _tests(workspace)
        except (OSError, ValueError) as exc:
            raise DispatchError(f"could not retain blind test evidence: {exc}") from exc
        return _verify_reply(harness, directory, executable, original, out.read_text(encoding="utf-8"), tests), None
