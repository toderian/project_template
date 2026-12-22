"""`at task phase start|package|verdicts|commit <TASK_ID> N`: one phase of `at task run`, one step per command.

The commands call the same Runner steps the driver does (`phase_precheck`, `review_pack`, `review_results`,
`phase_converge`, `phase_package`, `phase_commit`), so gate.json, the objective allowance, the state.md rows and the
commit message come out as the driver leaves them. Nothing here dispatches a harness: a worker or the coordinator
does that between the commands, with the prompt files `start` and `package` write. Each command prints at most 8
lines and ends with the task digest line; a refusal prints one line to stderr and exits 3. Python 3 stdlib only.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import os
import re
import shutil
import sys
from pathlib import Path

import model_policy
import task_objective
import task_run
from task_run import PhaseCtx, RunError

REFUSED = 3
KNOWN_JOBS = {"both", "spec", "quality", "security", "peer"}
MAX_LINES = 8
CHECKS_LINE = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*)?Checks?:(?:\*\*)?\s*(.+)$", re.I)


def one_line(text: str) -> str:
    if not text.strip() or re.search(r"[\x00-\x1f\x7f]", text):
        raise argparse.ArgumentTypeError("must be one non-empty line")
    return text.strip()


def commit_type(text: str) -> str:
    if not re.fullmatch(r"[a-z]+", text):
        raise argparse.ArgumentTypeError("must be lowercase letters, like feat or fix")
    return text


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="at task phase", allow_abbrev=False, description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="step", required=True, metavar="start|package|verdicts|commit")

    def step(name: str, help: str) -> argparse.ArgumentParser:
        s = sub.add_parser(name, help=help, allow_abbrev=False)
        s.add_argument("task_id", metavar="TASK_ID")
        s.add_argument("phase", type=int, metavar="N")
        return s

    def checks(s: argparse.ArgumentParser) -> None:
        s.add_argument("--check", action="append", default=[], metavar="CMD",
                       help="shell command run as the phase check; repeatable. The coordinator omits it: the checks "
                            "then come from the phase's `Checks:` line in the task file")

    s = step("start", "dirty-tree and baseline checks, brief, row to implementing, implementer prompt")
    checks(s)
    s.add_argument("--fence", action="append", default=[], metavar="PATH", help="a path the phase may touch; repeatable")
    s.add_argument("--note", action="append", default=[], type=one_line, metavar="TEXT", help="a line for the brief; repeatable")
    s = step("package", "stage the tree, write the review pack and the reviewer prompts, row to reviewing")
    s.add_argument("--fix", type=int, default=0, metavar="R", help="the fix round to package (the one `verdicts` opened)")
    s = step("verdicts", "read the reviewer reports, update the row, open the next fix round when findings block")
    s.add_argument("--round", type=int, metavar="R", help="default: the round `package` last packed")
    s = step("commit", "run the checks, tick the phase, commit the reviewed tree and the bookkeeping, close the row. "
                       "Without --check it runs the commands on the phase's `Checks:` line in the task file")
    checks(s)
    s.add_argument("--type", dest="kind", required=True, type=commit_type, metavar="T", help="commit type, like feat")
    s.add_argument("--summary", required=True, type=one_line, metavar="TEXT", help="subject text after `phase N -`")
    s.add_argument("--why", type=one_line, metavar="TEXT", help="the `Why:` line (default: the task file)")
    return p


def brief_checks(task, n: int) -> list[str]:
    """Commands in backticks on the phase's `Checks:` line; a line without backticks names no command."""
    found = []
    for line in task.phases[n - 1].body:
        if m := CHECKS_LINE.match(line):
            found += re.findall(r"`([^`]+)`", m[1])
    return found


def digest(runner, state) -> str:
    rows = state.rows
    nxt = next((r for r in rows if r[1] != "committed"), None)
    open_count = sum(int(r[6]) for r in rows if r[6].isdigit())
    return (f"{runner.task.taskid}: {sum(r[1] == 'committed' for r in rows)}/{len(rows)} committed; "
            + (f"next phase {nxt[0]} ({nxt[1]})" if nxt else "all phases committed") + f"; open findings {open_count}")


def make_runner(a: argparse.Namespace, repo: Path, core_root: Path, scripts: Path) -> task_run.Runner:
    args = task_run.build_parser().parse_args([a.task_id])
    args.worker, args.task_id, args.explicit_harness = None, a.task_id, True
    sys.path.insert(0, str(scripts))
    import task_brief
    front = task_brief.state_front(repo / task_brief.RUNS_DIR / a.task_id / "state.md")
    args.harness = front.get("runtime") or ("codex" if shutil.which("codex") and not shutil.which("claude") else "claude")
    return task_run.Runner(args, repo, core_root, scripts)


class Step:
    """One command's working set: the runner, the state, the phase directory and the driver's gate.json."""

    def __init__(self, runner: task_run.Runner, state, n: int, out: list[str]) -> None:
        self.r, self.state, self.n, self.out = runner, state, n, out
        self.rel = f"{runner.runs_rel}/phase-{n}"

    def refuse(self, why: str):
        raise RunError(why)

    def ctx(self) -> PhaseCtx:
        r, n = self.r, self.n
        import task_lanes
        c = PhaseCtx(n)
        c.pdir = r.runs / f"phase-{n}"
        c.checkpoint_path = c.pdir / "gate.json"
        c.gate = task_objective.read_json(c.checkpoint_path, {})
        if not c.gate.get("id") or c.gate.get("exhausted"):
            self.refuse(f"phase {n} has no open start record; run: at task phase start {r.task.taskid} {n}")
        c.gate_name = f"phase-{n}"
        c.initial_policy = r.policy(self.state, "phase", task_lanes.fence(r.task, n))
        c.limit = min(r.args.max_rounds, c.initial_policy["fix_cap"])
        c.cap, _ = task_objective.allowance(r.objective_repo, r.task.taskid, c.gate_name, c.limit)
        c.base, c.verdicts, c.dispatch_head = c.gate["base"], c.gate.get("verdicts", {}), r.head()
        return c

    def want(self, *statuses: str) -> None:
        got = self.state.row(self.n)[1]
        if got not in statuses:
            self.refuse(f"phase {self.n} is {got}; this step needs it {' or '.join(statuses)}")

    def prompt(self, c: PhaseCtx, name: str, text: str) -> str:
        self.r.write_output(c.pdir / name, text + "\n")
        return f"{self.rel}/{name}"


def start(s: Step, a: argparse.Namespace, checks: list[str]) -> None:
    r, n, state = s.r, s.n, s.state
    s.want("pending", "implementing")
    waits = [d for d in task_run.phase_deps(r.task, n) if state.row(d)[1] not in r.done_rows]
    if waits:
        s.refuse(f"phase {n} waits on phase {waits[0]}, which is not committed")
    import task_lanes
    for path in a.fence:
        if not task_lanes.entry_ok(path):
            s.refuse(f"--fence {path!r} must be a relative path inside the repository")
    r.decide_mode(state)
    c = PhaseCtx(n)
    old = task_objective.read_json(r.runs / f"phase-{n}" / "gate.json", {})
    resumed = bool(old) and bool(old.get("exhausted") or state.row(n)[1] == "implementing")  # precheck skips the baseline then
    if (done := r.phase_precheck(state, c)) is not None:  # exhausted, or a committed review recovered from HEAD
        s.refuse(f"phase {n} is {state.row(n)[1]}; see its notes in {r.runs_rel}/state.md" if not done else f"phase {n} is already committed")
    if c.gate.get("verdicts"):
        s.refuse(f"phase {n} already has reviews; use package, verdicts or commit")
    fence = a.fence or task_lanes.fence(r.task, n) or []
    r.write_brief(state, c, fence, [f"Note: {t}" for t in a.note])
    r.open_attempt(state, c)
    prompt = s.prompt(c, "prompt-implementer.md", task_run.implementer_prompt(r.runs_rel, n, r.project))
    ran = "resumed, baseline checks not rerun" if resumed else f"{len(checks)} baseline check(s) passed"
    s.out += [f"phase {n} started: BASE {c.base[:12]}, {ran}",
              f"brief: {s.rel}/brief.md", f"implementer prompt: {prompt} (report: {s.rel}/report.md)",
              f"next: at task phase package {r.task.taskid} {n}"]


def package(s: Step, a: argparse.Namespace) -> None:
    r, n, state, round_no = s.r, s.n, s.state, a.fix
    c = s.ctx()
    pending = c.gate.get("pending_wave", 0)
    if round_no != pending:
        s.refuse(f"phase {n} needs " + (f"--fix {pending}" if pending else "no --fix") + " here")
    s.want("fixing" if round_no else "implementing")
    r.must_not_have_committed(n, c.base)  # the driver's rule, after each implementer dispatch
    r.decide_mode(state)
    previous = c.gate["verdicts"] if round_no else None
    before = c.gate["reviewed_tree"] if round_no else None
    diff, paths = r.review_pack(state, n, c.pdir, c.base, round_no, before)
    if round_no and r.reviewed_tree == before:  # the driver's rule: a repair that changed nothing ends the phase
        c.gate.update(exhausted=True, stopped_at_cap=c.cap, blocker="repair left reviewed contents and failing criteria unchanged")
        r.write_record(c.checkpoint_path, c.gate)
        task_objective.exhaust(r.objective_repo, r.task.taskid, c.gate_name, c.limit)
        state.set(n, status="blocked", open=str(len(task_run.open_findings(c.gate["verdicts"]))))
        state.note(f"Phase {n}: repair {round_no} made no change; failing example and disposition in phase-{n}/gate.json")
        state.save()
        s.refuse(f"phase {n}: repair {round_no} changed nothing; row set to blocked")
    decision = r.policy(state, "phase", paths)
    jobs = r.review_jobs(state, n, decision, paths, diff, round_no, previous)
    prompts = []
    for k in jobs:
        role = "security-auditor" if k == "security" else "reviewer"
        text = (task_run.security_prompt(r.runs_rel, n, c.base) if k == "security" and not round_no else
                task_run.reviewer_prompt(r.runs_rel, n, k if k != "peer" else "both", c.base, round_no))
        prompts.append(s.prompt(c, f"prompt-{role}{'' if k in ('both', 'security') else '-' + k}{f'-{round_no}' if round_no else ''}.md", text))
    r.write_record(c.pdir / "review-pack.json", {"round": round_no, "jobs": jobs, "tree": r.reviewed_tree, "paths": paths})
    names = [f"re-review-{round_no}{'' if k == 'both' else '-' + k}.md" if round_no else f"review{'' if k == 'both' else '-' + k}.md"
             for k in jobs]
    s.out += [f"phase {n} round {round_no} packed: {len(diff.splitlines())} diff lines, {r.size_line(r.phase_size)}"[:300],
              f"reviews needed: {', '.join(jobs)}", "prompts: " + ", ".join(prompts),
              "reports go to: " + ", ".join(f"phase-{n}/{x}" for x in names),
              f"next: at task phase verdicts {r.task.taskid} {n}"]


def verdicts(s: Step, a: argparse.Namespace) -> None:
    r, n, state = s.r, s.n, s.state
    s.want("reviewing")
    c = s.ctx()
    pack = task_objective.read_json(c.pdir / "review-pack.json", {})
    if not pack:
        s.refuse(f"phase {n} has no review pack; run: at task phase package {r.task.taskid} {n}")
    # review-pack.json sits in a directory the implementer can write: trust nothing in it but the round, and check
    # that against the gate; the tree, the paths and the stages are recomputed here.
    round_no, tree = pack.get("round"), pack.get("tree")
    if type(round_no) is not int or round_no != c.gate.get("pending_wave", 0):
        s.refuse(f"phase {n}: the review pack names round {round_no!r}, not the open round; package it again")
    if a.round is not None and a.round != round_no:
        s.refuse(f"phase {n} packed round {round_no}, not {a.round}")
    if not isinstance(tree, str) or tree != r.stage_code():  # the pack's tree is only a claim: it must be the contents now
        s.refuse(f"phase {n}: the contents changed since the review pack was made, or it names no tree; package it again")
    if not isinstance(pack.get("jobs"), list) or not all(isinstance(k, str) for k in pack["jobs"]):
        s.refuse(f"phase {n}: the review pack's stages are not a list of names; package it again")
    before = c.gate["reviewed_tree"] if round_no else None
    diff, paths, _ = task_run.tree_patch(r.repo, tree, before or c.base, r.runs_rel, r.objective_path().relative_to(r.repo),
                                         None if round_no else state.front.get("base_rev", c.base))
    decision = r.policy(state, "phase", paths)
    r.decide_mode(state)
    notes = list(state.ledger)
    jobs = r.review_jobs(state, n, decision, paths, diff, round_no, c.gate["verdicts"] if round_no else None)
    state.ledger = notes  # `package` wrote the path-count note already
    if sorted(pack["jobs"]) != jobs or not set(jobs) <= KNOWN_JOBS:
        s.refuse(f"phase {n}: the review pack's stages {pack.get('jobs')!r} differ from the expected {jobs}; package it again")
    replies, missing = {}, []
    for k in jobs:
        name = f"re-review-{round_no}{'' if k == 'both' else '-' + k}.md" if round_no else f"review{'' if k == 'both' else '-' + k}.md"
        (replies.__setitem__(k, (c.pdir / name).read_text(encoding="utf-8")) if (c.pdir / name).is_file() else missing.append(name))
    if missing:
        s.refuse(f"missing reviewer report(s) in {s.rel}: {', '.join(missing)}")
    out = r.review_results(state, n, c.pdir, round_no, c.gate["verdicts"] if round_no else None, decision, replies,
                           r.coverage_before(decision))
    c.gate.update(verdicts=out, reviewed_tree=tree, policy=c.initial_policy["fingerprint"], session=c.gate.get("session"),
                  wave=round_no or c.gate["wave"])
    c.gate.pop("pending_wave", None)
    c.verdicts = out
    r.note_review(c.gate_name, c.gate, out, c.limit, c.initial_policy)
    c.cap, _ = task_objective.allowance(r.objective_repo, r.task.taskid, c.gate_name, c.limit)
    r.write_record(c.checkpoint_path, c.gate)
    summary = ", ".join(f"{k} {v['verdict']}" for k, v in out.items())
    if task_run.verdicts_pass(out):
        s.out += [f"phase {n} reviews pass: {summary}", f"next: at task phase commit {r.task.taskid} {n} --type T --summary TEXT"]
        return
    if any(v.get("operational") for v in out.values()):
        state.set(n, status="blocked")
        state.note(f"Phase {n}: review returned an incomplete report; see {s.rel}/gate.json")
        state.save()
        s.refuse(f"phase {n}: a review report is incomplete; row set to blocked")
    if c.gate["wave"] >= c.cap:  # the allowance is spent: the driver's converge step decides (block, or continue at the cap)
        if r.phase_converge(state, c) is False:
            s.refuse(f"phase {n}: {len(task_run.open_findings(out))} open finding(s) at the fix cap; row set to blocked")
        s.out += [f"phase {n} at the fix cap with only non-critical findings; the commit decision is recorded",
                  f"next: at task phase commit {r.task.taskid} {n} --type T --summary TEXT"]
        return
    new = task_objective.reserve(r.objective_repo, r.task.taskid, c.gate_name, c.limit,
                                 f"{r.task.taskid}/{c.gate['id']}/{c.gate['wave'] + 1}")
    c.gate.update(pending_wave=new, exhausted=False)
    r.write_record(c.checkpoint_path, c.gate)
    items = [f"{i}. [{sev}] {{{task_run.finding_id(text)}}} {text}  (from {stage})"
             for i, (sev, text, stage) in enumerate(task_run.blocking_findings(out), 1)]
    r.write_output(c.pdir / f"findings-{new}.md", f"# Open findings — phase {n}, round {new}\n\n" + "\n".join(items) + "\n")
    attempt = c.gate.get("initial_attempt", 1) + new - c.gate.get("starting_wave", 0)
    state.set(n, status="fixing", attempt=str(attempt), open=str(len(items)))
    state.note(f"Phase {n}: fix round {new}/{c.cap} ({len(items)} open)")
    state.save()
    # simplicity: no structural-round escalation here (two rounds growing one file); revisit when a CLI run needs it
    prompt = s.prompt(c, f"prompt-implementer-{new}.md", task_run.implementer_prompt(r.runs_rel, n, r.project, new, new >= 3))
    s.out += [f"phase {n} reviews: {summary}; {len(items)} blocking finding(s), fix round {new}/{c.cap}",
              f"findings: {s.rel}/findings-{new}.md", f"fix prompt: {prompt}",
              f"next: at task phase package {r.task.taskid} {n} --fix {new}"]


def run_checks(s: Step, c: PhaseCtx, checks: list[str]) -> None:
    """Run each check, log it to phase-N/checks.log; the first failure blocks the row."""
    log = []
    for cmd in checks:
        proc = task_run.sh(["bash", "-lc", cmd], s.r.repo)
        log.append(f"$ {cmd}\n{proc.stdout}{proc.stderr}exit {proc.returncode}\n")
        if proc.returncode:
            s.r.write_output(c.pdir / "checks.log", "".join(log))
            s.state.set(s.n, status="blocked")
            s.state.note(f"Phase {s.n}: check failed: {cmd}")
            s.state.save()
            s.refuse(f"phase {s.n}: check failed: {cmd} (see {s.rel}/checks.log)")
    if log:
        s.r.write_output(c.pdir / "checks.log", "".join(log))


def commit(s: Step, a: argparse.Namespace, checks: list[str]) -> None:
    r, n, state = s.r, s.n, s.state
    s.want("reviewing")
    c = s.ctx()
    if c.gate.get("pending_wave") or not c.gate.get("reviewed_tree"):
        s.refuse(f"phase {n} has no finished review round; run: at task phase verdicts {r.task.taskid} {n}")
    r.reviewed_tree = c.gate["reviewed_tree"]
    r.phase_size = task_run.task_size.measure(r.repo, c.base)
    c.kind, c.title, c.why = a.kind, a.summary, a.why or ""
    if c.gate.get("status") == "accepted":
        # An earlier commit got as far as the accepted gate and the ticked task file, then git refused (a hook). The
        # checks and the review are done; the ticked task file and the ledgers are the only change since, so check the rest and commit.
        now = r.stage_code()
        bookkeeping = [Path(r.runs_rel).parent.as_posix(), r.reports_rel, r.task_rel,
                       *(p.relative_to(r.repo).as_posix() for p in [*r.objective_paths(), *r.ledger_outputs])]
        changed = r.git("diff", "--name-only", "--end-of-options", r.reviewed_tree, now, "--", ".", *(f":(exclude){x}" for x in bookkeeping)).stdout.split()
        if changed:
            state.set(n, status="blocked")
            state.note(f"Phase {n}: the tree changed after review ({', '.join(changed[:5])}); nothing committed")
            state.save()
            s.refuse(f"phase {n}: the tree changed after review ({', '.join(changed[:5])})")
        c.checks, c.decision, c.record_checks = c.gate.get("checks", []), c.gate.get("decision", ""), False
        c.summary = ", ".join(f"{k} {v['verdict']}" for k, v in c.verdicts.items())
        c.size = r.size_line(r.phase_size)
    else:
        run_checks(s, c, checks) if task_run.verdicts_pass(c.verdicts) else None
        r.args.check = []  # run above, so the driver's converge step does not run them again
        if r.phase_converge(state, c) is False:  # blocked: findings still open, or the tree changed since the last review
            s.refuse(f"phase {n} not committed: {next((x[len(f'Phase {n}: '):] for x in reversed(state.ledger) if x.startswith(f'Phase {n}:')), 'see state.md')}")
        r.args.check = checks
        r.phase_package(state, c)
    ok = r.phase_commit(state, c)
    row = state.row(n)
    s.out += [f"phase {n} committed {row[7]}: {a.kind}: {a.summary}", f"checks: {', '.join(checks) + ': pass' if checks else 'none configured'}; "
              f"reviews: {c.summary}", f"size: {c.size}"[:300]]
    if not ok:
        s.out.append(f"warning: the post-phase ledger or run-state check failed; see {r.runs_rel}/state.md")


def main(argv: list[str], repo: Path, core_root: Path, scripts: Path) -> int:
    a = build_parser().parse_args(argv)
    if problems := task_run.preflight(repo, scripts, [a.task_id], a.phase):
        print("at task phase: " + problems[0], file=sys.stderr)
        return 2
    os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"
    state, runner, out = None, None, []
    try:
        runner = make_runner(a, repo, core_root, scripts)
        checks = getattr(a, "check", None) or brief_checks(runner.task, a.phase)
        runner.args.check = checks
        if a.step != "start" and not (runner.runs / "state.md").is_file():
            raise RunError(f"no run state for {a.task_id}; run: at task phase start {a.task_id} {a.phase}")
        runner.acquire_lock()
        try:
            with contextlib.redirect_stdout(io.StringIO()):  # the driver's progress lines are not this command's output
                state = runner.open_state()
                step = Step(runner, state, a.phase, out)
                {"start": lambda: start(step, a, checks), "package": lambda: package(step, a),
                 "verdicts": lambda: verdicts(step, a), "commit": lambda: commit(step, a, checks)}[a.step]()
        finally:
            runner.release_lock()
    except (RunError, model_policy.PolicyError, ValueError, SystemExit) as exc:
        print(f"at task phase: {' '.join(str(exc).split())[:300]}", file=sys.stderr)
        code = REFUSED
    else:
        code = 0
    lines = out[:MAX_LINES - 1]
    if state is not None:
        lines.append(digest(runner, task_run.State(state.path)))
    print("\n".join(lines))
    return code
