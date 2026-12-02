"""Offline restore replay through the public CLI; all records live in disposable local repositories."""
import argparse
from contextlib import redirect_stderr
import hashlib
import io
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
AT = ROOT / "plugins/agents-core/bin/at"
LIB = ROOT / "plugins/agents-core/lib"
SCRIPTS = ROOT / "plugins/agents-tasks/skills/task-ledger/scripts"
sys.path[:0] = [str(LIB), str(SCRIPTS)]
import maintenance_restore as restore
import task_brief
import task_run_evidence as evidence

PRIVATE = "PRIVATE_PAYLOAD_do_not_copy_"
LARGE = PRIVATE * 9000


def snapshot(repo):
    return {str(p.relative_to(repo)): hashlib.sha256(p.read_bytes()).digest()
            for p in repo.rglob("*") if p.is_file()}


def replay(home, task, kind, view):
    repo = home / task
    repo.mkdir()
    env = dict(PATH=os.environ["PATH"], HOME=str(home), AT_TASKS_ROOT=str(ROOT / "plugins/agents-tasks"),
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")
    tm = Path("docs/tasks_manager")
    run = tm / "_runs" / task
    state = repo / run / "state.md"
    todo = tm / "_todos" / (task + "-F_copy.md")
    spec = Path("docs/resources/source.md")
    spec_text = "## Copy\n" + PRIVATE + "\n"
    body = (f"| Field | Value |\n|---|---|\n| Task ID | {task} |\n| Maintenance scope | {kind} |\n"
            f"| Owner | {PRIVATE} |\n| Spec refs | {spec}#copy |\n\n## Update text\n"
            f"### Acceptance Criteria\n- [ ] Independent final review by Claude {PRIVATE}\n"
            f"### Unattended run\nOwner only: {PRIVATE}\nAuthorised: {PRIVATE}\nDefaults: {PRIVATE}\n"
            f"### Phases\n#### Phase 1: {PRIVATE}\nFiles: {spec}\n")

    def cmd(*args):
        return subprocess.check_output(args, cwd=repo, env=env, timeout=15)

    def put(rel, data):
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data if isinstance(data, str) else json.dumps(data))
        return p

    def commit(*paths):
        cmd("git", "add", "--", *paths)
        cmd("git", "-c", "user.name=Tester", "-c", "user.email=t@example.invalid", "commit", "-qm", "fixture")
        return cmd("git", "rev-parse", "HEAD").decode().strip()

    def output():
        raw = cmd(AT, "task", view, task)
        assert PRIVATE.encode() not in raw and len(raw) <= 8192
        return json.loads(raw)

    def refused():
        proc = subprocess.run([AT, "task", view, task], cwd=repo, env=env, capture_output=True, timeout=15)
        assert proc.returncode and not proc.stdout and PRIVATE.encode() not in proc.stderr, proc.stdout

    put(spec, spec_text)
    put(todo, body)
    cmd("git", "init", "-qb", "copy-review")
    base = commit(".")
    put(spec, spec_text + "Reviewed copy.\n")
    if kind == "translation":
        with (repo / "unrelated.bin").open("wb") as stream:
            stream.truncate(16 * 1024 * 1024)
        head = commit(spec, "unrelated.bin")
    else:
        head = commit(spec)
    cmd(AT, "task", "run-state", "init", task, "--base", base, "--branch", "copy-review", "--runtime", "claude")
    control = state.read_text().replace("runtime: claude", "runtime: claude\nmode: small")
    fixing = control.replace("| 1 | pending | 0 | — | — | — | 0 | — | — |",
                             "| 1 | fixing | 1 | FAIL | PASS | n/a | 1 | — | copy-worker-17 |")
    holds = ["Note: parked phase 1: owner-only: " + PRIVATE, "Note: parked: publication needs owner",
             "- Note: blocked phase 1: " + PRIVATE, "Needs you: " + PRIVATE,
             "Run: BLOCKED owner: " + PRIVATE, "Owner only: " + PRIVATE]
    state.write_text(fixing + "\n".join(holds) + f"\n- Ruling: {PRIVATE}\nDecision: {PRIVATE}\n")
    put(run / "phase-1/findings-1.md", LARGE)
    put(run / "phase-1/transcript.jsonl", LARGE)
    obj_path = tm / "_objectives" / (task + ".json")
    gate = dict(limit=3, waves=["native/" + PRIVATE], native={PRIVATE: dict(key=PRIVATE, task=task, wave=1)})
    put(obj_path, dict(active=task, gates={"phase-1": gate}))
    dispatch_dir = run / "phase-1/dispatches"
    receipt = dispatch_dir / ("a" * 64 + ".json")
    event = dict(id="c"*32, phase=1, scope_revision="a"*64, gate="phase", provider="codex", role="implementer",
                 status="reserved", error=PRIVATE, codex_thread_id=PRIVATE)
    put(receipt, event)
    if view == "status":
        return {"task": task, "stdout_bytes": len(cmd(AT, "task", view, task))}
    before = snapshot(repo)
    raw = cmd(AT, "task", view, task)
    data = output()
    assert data == json.loads(raw) and before == snapshot(repo)
    assert data["recorded_base"] == base != head == data["head"] and data["dirty_outside_checkpoint"] is None
    assert data["spec_refs"] == [str(spec)+"#copy"] and data["open_rows"][0]["worker"] == "copy-worker-17"
    assert data["recorded_owner_holds"] == [
        dict(phase=phase, decision_owner=owner, action_state_line=len(fixing.splitlines()) + offset)
        for offset, (phase, owner) in enumerate(((1, "owner"), (None, "owner"), (1, None),
                                                (None, "owner"), (None, "owner"), (None, "owner")), 1)]
    assert [r["kind"] for r in data["recorded_decisions"]] == ["ruling", "decision"]
    assert data["owner_task_line"] == 5 and data["unchecked_criterion_lines"] == [10]
    assert data["task_sections"]["unattended run"] and data["final_review"]["status"] == "unrecorded"
    assert data["objective"]["gates"]["phase-1"] == dict(limit=3, spent=1, remaining=2, exhausted=False,
                                                       pending_native_waves=[1])
    assert data["unsettled_dispatches"]["phase-1"][0]["id"] == event["id"]
    assert data["unsettled_dispatches"]["final"] is None
    put(receipt, event | {"status": "completed", "reply": PRIVATE})
    assert output()["unsettled_dispatches"]["phase-1"] == []
    (repo / obj_path).unlink()
    assert output()["objective"] is None
    put(obj_path, dict(active=task, gates={}))
    assert output()["objective"]["gates"] == {}
    saved = state.read_text()
    put(todo, body + f"#### Phase 2: Publication\nFiles: {spec}\n")
    first = next(line for line in fixing.splitlines() if line.startswith("| 1 | fixing |"))
    second = "| 2 | parked | 0 | — | — | — | 0 | — | waits |"
    two_phases = fixing.replace(first, first + "\n" + second)
    notes = ["Phase 1: owner-only: decide supported locales " + PRIVATE,
             "Note: parked: publication needs owner",
             "Note: parked phase 2: waits on phase 1, which is not committed",
             "Phase 2: complete (review clean)"]
    state.write_text(two_phases + "\n".join(notes) + "\n")
    assert output()["recorded_owner_holds"] == [
        dict(phase=phase, decision_owner=owner, action_state_line=len(two_phases.splitlines()) + offset)
        for offset, (phase, owner) in enumerate(((1, "owner"), (None, "owner"), (2, None)), 1)]
    put(todo, body)
    state.write_text(saved.replace("branch: copy-review", "branch: other"))
    refused()
    state.write_text(saved.replace("base_rev: "+base, "base_rev: HEAD"))
    refused()
    state.write_text(saved + ("Ruling: "+PRIVATE+"\n") * 1000)
    refused()
    state.write_text(saved)
    for old, new in ((f"| {kind} |", "| mixed |"), ("Maintenance scope", "Unknown field"),
                     (str(spec)+"#copy", ".git/config"), ("#copy", "#missing"),
                     (str(spec)+"#copy", "../DOC-999.md"), (f"Files: {spec}", "Files: src/server.py"),
                     (f"Files: {spec}", "Files: foreign:docs/readme.md")):
        put(todo, body.replace(old, new))
        refused()
    put(todo, body)
    put(obj_path, dict(active=task, gates={"bad-"+PRIVATE: gate}))
    refused()
    put(obj_path, dict(active=task, gates={}))
    put(receipt, event | {"status": PRIVATE})
    refused()
    put(receipt, event | {"status": "completed"})
    (repo / spec).rename(repo / spec.with_suffix(".bak"))
    (repo / spec).symlink_to(repo / spec.with_suffix(".bak"))
    refused()
    (repo / spec).unlink()
    (repo / spec.with_suffix(".bak")).rename(repo / spec)
    # The runner records a completed decision and its identity in separate files.
    criteria, policy, identity = (evidence.digest(value) for value in ("criteria", "policy", "coverage"))
    accepted = body.replace("[ ]", "[x]") + "\nFinal evidence: " + identity + "\n"
    put(todo, accepted)
    state.write_text(control.replace("| 1 | pending | 0 | — | — | — | 0 | — | — |",
                                     f"| 1 | committed | 1 | PASS | PASS | n/a | 0 | {head[:12]} | — |"))
    report = "## Status: DONE\n## Verdict: PASS\n"
    put(run / "final-review-1.md", report)
    result = dict(status="passed", base=base, head=head[:12], criteria=criteria, policy=policy,
                  checks=[], missing=[], reports={"final-review-1.md": evidence.digest(report)}, identity=identity)
    outcome_path = run / "final-outcome.json"
    put(outcome_path, result)
    historical = dict(status="unknown", gate="open", recorded_status="passed", recorded_head=head,
                      recorded_base=base, source=str(outcome_path), reports=[str(run / "final-review-1.md")])
    assert output()["final_review"] == historical
    # The 16 MiB unrelated commit diff and 32K staged paths are outside checkpoint inputs.
    if kind == "translation":
        blob = cmd("git", "rev-parse", "HEAD:unrelated.bin").strip()
        entries = b"".join(b"100644 " + blob + f"\tunrelated/file-{i}\n".encode() for i in range(32768))
        subprocess.run(["git", "update-index", "--index-info"], input=entries, cwd=repo, env=env, check=True)
        guard = home / "guard"
        guard.mkdir()
        wrapper = guard / "git"
        wrapper.write_text("#!/bin/sh\ncase \" $* \" in\n"
                           "*' rev-parse --show-toplevel '*|*' symbolic-ref HEAD '*|"
                           "*' rev-list --first-parent --max-count=64 HEAD '*) ;;\n"
                           "*) echo 'restore inspected unrelated Git inputs' >&2; exit 92 ;;\nesac\n"
                           'exec "$REAL_GIT" "$@"\n')
        wrapper.chmod(0o755)
        with patch.dict(env, PATH=str(guard) + os.pathsep + env["PATH"], REAL_GIT=shutil.which("git")):
            assert output()["final_review"] == historical
        cmd("git", "read-tree", "HEAD")
    repair_file = put(run / "final/repair.json", dict(status="reserved", wave=1))
    assert output()["final_review"] == historical
    repair_file.unlink()
    scratch = put("untracked.md", PRIVATE)
    assert output()["final_review"] == historical
    scratch.unlink()
    put(run / "final-review-1.md", report + PRIVATE)
    assert "recorded_status" not in output()["final_review"]
    failed = report.replace("PASS", "FAIL")
    put(run / "final-review-1.md", failed)
    put(outcome_path, result | {"reports": {"final-review-1.md": evidence.digest(failed)}})
    assert "recorded_status" not in output()["final_review"]
    put(run / "final-review-1.md", report)
    for change in ({"reports": {"../../.git/config": "x"}}, {"identity": "b"*64}):
        put(outcome_path, result | change)
        assert "recorded_status" not in output()["final_review"]
    put(outcome_path, result)
    put(spec, spec_text + "Local edit.\n")
    assert output()["dirty_outside_checkpoint"] is None and output()["final_review"] == historical
    cmd("git", "add", spec)
    assert output()["final_review"] == historical
    commit(spec)
    assert output()["final_review"] == historical | {"status": "stale"}
    # Ignore long blank prefixes in linear time; refuse a checkpoint beyond the line budget.
    started = time.process_time()
    assert task_brief.strip_trailing_blank([""] * 400000 + ["Files: README.md"]) == ["Files: README.md"]
    assert time.process_time() - started < 3, "blank-line trimming exceeded 3 CPU seconds"
    put(todo, accepted.replace("Files: ", "\n" * 1800 + "Files: "))
    assert output()["final_review"]["gate"] == "open"
    put(todo, accepted.replace("Files: ", "\n" * 100000 + "Files: "))
    refused()
    put(todo, accepted)
    # Change a verified input between snapshots while leaving every projected value identical.
    original = restore.checkpoint
    reads = []
    def changing(root, arg):
        if reads:
            put(spec, spec_text+"Another edit.")
        reads.append(True)
        return original(root, arg)
    with patch.object(restore, "checkpoint", changing), redirect_stderr(io.StringIO()):
        assert restore.cmd_restore(argparse.Namespace(task_id=task), repo) == 1
    return {"task": task, "stdout_bytes": len(raw), "checks": "passed"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--view", choices=("status", "restore"), default="restore")
    view = parser.parse_args().view
    with tempfile.TemporaryDirectory() as tmp:
        import sup_state
        with patch.dict(os.environ, AGENTS_SUP_DIR=str(Path(tmp) / "sup")):
            assert sup_state.config("fixture")["cap"] == 3
        assert json.loads((ROOT / "plugins/agents-core/seed/settings.json").read_text())["autoCompactWindow"] == 300000
        cases = [replay(Path(tmp), task, kind, view) for task, kind in (
            ("LOC-001", "translation"), ("DOC-001", "documentation"))]
    print(json.dumps(cases))


if __name__ == "__main__":
    main()
