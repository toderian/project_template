"""Six named, offline handoffs through the task CLI and the runner's checkpoint writers."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
AT = ROOT / "plugins/agents-core/bin/at"
LIB = ROOT / "plugins/agents-core/lib"
SCRIPTS = ROOT / "plugins/agents-tasks/skills/task-ledger/scripts"
sys.path[:0] = [str(LIB), str(SCRIPTS)]
import maintenance_handoff as handoff
import task_run
import task_run_evidence as evidence

SECRET = "PRIVATE_PAYLOAD_do_not_copy"


def replay(home):
    for text, action in (("Run: BLOCKED owner: publish", "publish"),
                         ("Run: BLOCKED owner-only: deploy: api to prod | reply: deployed", "deploy"),
                         ("Note: parked phase 1: owner-only: publish: the package | reply: go", "publish"),
                         ("Run: BLOCKED owner-only: deploy: api to prod", None),
                         ("Run: BLOCKED owner-only: external: deploy | reply: ok", None)):
        named = handoff.ACTION.fullmatch(text)
        assert (named[1] if named else None) == action, text
    # The only executables handoff can reach are the interpreter, its shell launcher and local Git.
    bin_dir = home / "bin"
    bin_dir.mkdir()
    for name in ("git", "python3", "bash", "dirname", "readlink"):
        (bin_dir / name).symlink_to(shutil.which(name))
    env = dict(PATH=str(bin_dir), HOME=str(home), XDG_STATE_HOME=str(home / "state"),
               AT_TASKS_ROOT=str(ROOT / "plugins/agents-tasks"), GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CONFIG_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")

    def cmd(*args, cwd=home, ok=0):
        proc = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=30)
        assert proc.returncode == ok, (proc.returncode, proc.stderr, proc.stdout)
        return proc.stdout.decode()

    session = "12345678-9abc-4def-8123-456789abcdef"
    tasks = []
    states = []
    for i in range(6):
        task = f"{'DOC' if i % 2 == 0 else 'I18N'}-{i+1:03}"
        root = home / task
        kind = "documentation" if i % 2 == 0 else "translation"
        tm = root / "docs/tasks_manager"
        todo = tm / "_todos" / (task + "-F_copy.md")
        todo.parent.mkdir(parents=True)
        todo.write_text(f"| Field | Value |\n|---|---|\n| Task ID | {task} |\n| Maintenance scope | {kind} |\n"
                        f"| Owner | {SECRET} |\n\n## Update text\n### Acceptance Criteria\n"
                        "- [ ] Review translation\n### Phases\n#### Phase 1: Copy\nFiles: README.md\n")
        cmd("git", "init", "-qb", "copy", cwd=root)
        cmd("git", "add", ".", cwd=root)
        cmd("git", "-c", "user.name=Tester", "-c", "user.email=t@example.invalid",
            "commit", "-qm", "fixture", cwd=root)
        head = cmd("git", "rev-parse", "HEAD", cwd=root).strip()
        cmd(AT, "task", "run-state", "init", task, "--base", head, "--branch", "copy", cwd=root)
        run = tm / "_runs" / task
        state = task_run.State(run / "state.md")
        state.set(1, status="parked" if i == 0 else "implementing", agent=session if i == 1 else f"agent-{i+1}")
        if i == 0:
            state.note("Phase 1: owner-only: deploy")
        if i == 1:
            state.note("Ruling: keep spelling A")
        state.save()
        # A failed dispatch has an actual failed receipt and no successful wake result.
        if i == 1:
            def failed():
                raise RuntimeError(SECRET)
            try:
                evidence.dispatch(run / "phase-1/dispatches", ["implementer", task], failed,
                                  role="implementer", provider="codex", stage="impl", phase=1)
            except RuntimeError:
                pass
        tasks.extend(["--task", task, str(root)])
        states.append(state)

    wake = Path(env["XDG_STATE_HOME"]) / "agents-template/sup/copy/logs/I18N-002.wake-3.json"
    for directory in reversed(wake.parents):
        if directory.is_relative_to(home) and directory != home:
            directory.mkdir(mode=0o700, exist_ok=True)
    event = dict(type="result", subtype="success", is_error=False, session_id=session, result=SECRET)
    wake.write_text(json.dumps(event))
    wake.chmod(0o600)
    wake_args = ["--wake-record", "I18N-002", "copy", "3"]

    def cli(*extra, expected=0):
        output = cmd(AT, "task", "handoff", *tasks, *wake_args, *extra, ok=expected)
        assert SECRET not in output
        return json.loads(output)

    def dispositions(rows):
        return [r["disposition"] for r in rows]

    # Put A first. B's linked checkout lives elsewhere, but its main checkout owns the common .git.
    main_checkout = Path(tasks[5])
    main_checkout.chmod(0o700)
    linked = home / "linked"
    cmd("git", "worktree", "add", "-qb", "linked", linked, cwd=main_checkout)
    batch = [*tasks[:3], "--task", tasks[4], linked]
    misplaced = main_checkout / "private-state"
    with patch.dict(env, XDG_STATE_HOME=str(misplaced)):
        refused = json.loads(cmd(AT, "task", "handoff", *batch, ok=1))
        assert dispositions(refused) == ["unavailable", "unavailable"] and not misplaced.exists()
        # If B cannot be identified, A still cannot publish into B's tree.
        linked.rename(home / "unmounted")
        refused = json.loads(cmd(AT, "task", "handoff", *batch, ok=1))
        assert dispositions(refused) == ["unavailable", "unavailable"] and not misplaced.exists()
        (home / "unmounted").rename(linked)

    def counted():
        output = io.StringIO()
        with patch.dict(os.environ, env, clear=True), redirect_stdout(output):
            with patch.object(handoff, "project", wraps=handoff.project) as projection:
                assert handoff.main(tasks + wake_args) == 0
        return json.loads(output.getvalue()), [call.args[1] for call in projection.call_args_list]

    first = cli()
    assert dispositions(first) == ["refreshed"] * 6
    assert first[0]["recorded_owner_holds"][0]["decision_owner"] == "owner"
    assert first[0]["recorded_owner_holds"][0]["action"] == "deploy"
    assert first[1]["recorded_owner_holds"] == [] and first[1]["open_rows"][0]["worker"] == session
    assert first[1]["prior_scheduler_wake"] == dict(profile="copy", source="logs/" + wake.name,
                                                    session=session, recorded_result="completed")
    copied = home / "copied-checkout"
    shutil.copytree(main_checkout, copied)
    with patch.dict(env, XDG_STATE_HOME=str(home / "copy-state"), AGENTS_SUP_DIR=str(wake.parents[2])):
        copy_row, = json.loads(cmd(AT, "task", "handoff", "--task", tasks[4], copied, *wake_args))
    assert copy_row["prior_scheduler_wake"] == first[1]["prior_scheduler_wake"]
    assert copy_row["external_owner_and_worker_state"] is None and copy_row["current_lease"] is None
    assert first[1]["unsettled_dispatches"]["phase-1"][0]["status"] == "failed"
    assert all(r["final_review"]["gate"] == "open" and r["current_lease"] is None for r in first)
    repeated, calls = counted()
    assert dispositions(repeated) == ["reused"] * 6 and calls == []
    assert dispositions(cli("--as-recorded")) == ["as_recorded"] * 6
    # Change ruling contents with identical file size and preserved mtime.
    p = states[1].path
    times = p.stat()
    p.write_text(p.read_text().replace("spelling A", "spelling B"))
    os.utime(p, ns=(times.st_atime_ns, times.st_mtime_ns))
    second, calls = counted()
    assert calls == ["I18N-002"]
    expected = ["reused"] * 6
    expected[1] = "refreshed"
    assert dispositions(second) == expected
    assert second[0]["observed_at"] == first[0]["observed_at"] < second[1]["observed_at"]
    # Independent child advances after the publication hold was recorded.
    child = task_run.State(p)
    child.set(1, status="reviewing", spec="PASS")
    child.save()
    assert cli()[1]["open_rows"][0]["recorded_reviews"]["spec"] == "PASS"
    task, root = tasks[-2], Path(tasks[-1])
    cmd("git", "-c", "user.name=Tester", "-c", "user.email=t@example.invalid", "commit",
        "-qm", "next", "--allow-empty", cwd=root)
    third, calls = counted()
    assert calls == ["I18N-006"]
    assert dispositions(third) == ["reused"] * 5 + ["refreshed"]
    # Check receipt content changes at the same HEAD.
    gate = states[5].path.parent / "phase-1/gate.json"
    gate.parent.mkdir()
    gate.write_text(json.dumps(dict(status="accepted", checks=[SECRET], id="a"*32,
                                    reviewed_tree=cmd("git", "rev-parse", "HEAD^{tree}", cwd=root).strip())))
    checked = cli()
    assert dispositions(checked) == ["reused"] * 5 + ["refreshed"]
    assert checked[-1]["recorded_phase_checks"]["phase-1"]["recorded_pass_count"] == 1
    # Source-checked peers can reuse verified observations while one checkout is offline.
    directory = Path(env["XDG_STATE_HOME"]) / "agents-template/handoff-observations"
    root.rename(root.with_name("away"))
    assert dispositions(cli("--as-recorded")) == ["as_recorded"] * 6
    assert dispositions(cli(expected=1)) == ["reused"] * 5 + ["unavailable"]
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    p.write_text(p.read_text().replace("spelling B", "spelling C"))
    assert dispositions(cli(expected=1)) == ["reused", "unavailable", "reused", "reused", "reused", "unavailable"]
    assert before == {p.name: p.read_bytes() for p in directory.iterdir()}
    root.with_name("away").rename(root)
    # A refused fresh read cannot expose an older valid row as current.
    wake.write_text(json.dumps(event | dict(session_id="dddddddd-1111-2222-3333-444444444444")))
    mismatch = cli()
    assert mismatch[1]["prior_scheduler_wake"] is None and dispositions(mismatch).count("refreshed") == 1
    wake.write_text(json.dumps(event | dict(is_error=True, subtype="error_during_execution")))
    assert cli()[1]["prior_scheduler_wake"]["recorded_result"] == "error"
    other = home / tasks[1]
    todo = next((other / "docs/tasks_manager/_todos").iterdir())
    todo.write_text(todo.read_text().replace("| documentation |", "| mixed |"))
    assert dispositions(cli(expected=1)) == ["unavailable"] + ["reused"] * 5
    assert len(list(directory.glob("*.json"))) == 6
    for cache in directory.glob("*.json"):
        assert SECRET not in cache.read_text() and cache.stat().st_mode & 0o077 == 0


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        replay(Path(tmp))
    print("Six maintenance handoffs passed.")
