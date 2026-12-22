"""`at task report <TASK-ID>... [--since REV] [--usage]` -- the morning report of a run, one file per task.

Writes docs/tasks_manager/_reports/<date>-<TASK-ID>.md, a function of the run's ledger, not of HEAD:
"Commits" lists the commits recorded in the phase rows of state.md, in row order; `--since REV` adds
a section "Commits since REV" (`REV..HEAD`, first-parent, leaving out commits that touch only
`_reports/`), which depends on HEAD by request. <date> is the commit date of `base_rev` (for an archived
task without a run directory: the `Base: <rev>` line of its completion summary, else `--since`; with
neither, exit 2). No clock, no absolute paths, git config neutralised: a rerun is byte-identical.
With `--usage`, the result also depends on locally available provider response records linked to dispatch receipts.
Exit 0 on success, 2 on usage, input or filesystem errors. Imported by lib/at.py.

`at task status [<ID>...]` (status_main) prints one line per open run, with no model call: every state.md
under docs/tasks_manager/_runs/ and docs/_plans/_runs/ plus the `state` lines of run-guard markers armed in
this repo. Also includes recorded final holds and required maintenance finals awaiting a result.
An explicit lookup reports an unknown final for older all-committed runs without a disposition.

"Needs you" is what is open now: rows that are `parked` or `blocked`, each with its ledger lines
(`Phase N: ...`, `Note: parked phase N: ...` or, in a run not marked unattended, `Note: blocked phase N: ...`,
with the reason and the kept worktree path), and `Note: parked: <question>` lines while some row is
not `committed`. In a task that is not archived, every other row that is not `committed` (a run that aborted
before or during the phase) is listed with its status and the last `Note: run aborted: <reason>` line. Once every row is committed, or the task is archived, parked notes are history
("Parked during the run"). `Decision:`, `Ruling:` and parked notes are copied verbatim.
"""
from __future__ import annotations

import os
import json
import hashlib
import math
from collections import Counter
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from task_report_inputs import activity_inputs, directory, read_text, task_state
from task_run import State
from task_usage import THREAD, timestamp
from task_run_evidence import reported_cost

TASKS = "docs/tasks_manager"
REPORTS = f"{TASKS}/_reports"
ID_RE = re.compile(r"[A-Z][A-Z0-9]*-[0-9]+")
HEX_RE = re.compile(r"[0-9a-f]{4,40}")
KEPT = re.compile(r"(Decision|Ruling):|Note: (parked|blocked)")
USAGE = "usage: at task report <TASK-ID>... [--since <rev>] [--usage]"
PLANS_RUNS = "docs/_plans/_runs"
MARKER_SIDE = re.compile(r"\.(status|count|watch|sent|arm)(\.|$)")  # side files next to a run-guard marker
# user config must not change the output
GIT = ["git", "-c", "core.quotePath=false", "-c", "i18n.logOutputEncoding=UTF-8", "-c", "log.showSignature=false"]


class ReportError(Exception):
    pass


def git(repo: Path, *args: str) -> str:
    p = subprocess.run([*GIT, *args], cwd=repo, capture_output=True, check=False)
    if p.returncode:
        raise ReportError(f"git {args[0]} failed: {p.stderr.decode('utf-8', 'replace').strip() or 'exit ' + str(p.returncode)}")
    return p.stdout.decode("utf-8", "replace")


def resolve(repo: Path, rev: str, what: str) -> str:
    if not rev or rev.startswith("-"):
        raise ReportError(f"{what}: not a revision: {rev!r}")
    try:
        return git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{rev}^{{commit}}").strip()
    except ReportError:
        raise ReportError(f"{what}: unknown revision {rev!r}") from None


def find_task(repo: Path, taskid: str) -> tuple[Path | None, bool, bool]:
    """The task file (`_todos` first), whether it is archived, whether both places hold it."""
    hits = [sorted((repo / TASKS / sub).glob(f"{taskid}[-_]*.md")) for sub in ("_todos", "_todos_archived")]
    live, old = (h[0] if h else None for h in hits)
    return live or old, live is None and old is not None, live is not None and old is not None


def clean(raw: str) -> str:
    return re.sub(r"^\s*[-*]\s+", "", raw).rstrip()


def commit_of(row: list[str]) -> str:
    return row[7] if len(row) > 7 else ""


def mapped_worktree(hub, primary, mapped):
    """Use the run's explicit worktree when the local map points at the same Git repository."""
    import review_policy
    checkout = Path(mapped).resolve()
    if (checkout / ".git").exists():
        common = review_policy.common_dir(checkout)
        for candidate in (primary, hub):
            if (candidate / ".git").exists() and review_policy.common_dir(candidate) == common:
                return candidate
    return checkout


def review_targets(repo, taskid, st, records):
    """Resolve this task's declared checkouts via its worktree map and their pinned start commits."""
    import review_policy
    import sup_workers
    repo = repo.resolve()
    primary = (repo / st.front.get("code_repo", ".")).resolve()
    hub_rev = st.front.get("hub_policy_rev") or st.front.get("base_rev")
    paths = {}
    try:
        slugs = sup_workers._task_repos(repo, taskid)
        _, mapping = sup_workers._repos(repo)
    except sup_workers.Refused as exc:
        raise ReportError(str(exc)) from exc
    for slug in sorted(slugs):
        if slug not in mapping:
            if len(slugs) > 1:
                if slug == review_policy.repo_label(repo):
                    paths[repo] = slug
                    continue
                raise ReportError(f"{taskid}: missing checkout mapping for {slug} in .local/repos.map")
            continue
        checkout = mapped_worktree(repo, primary, mapping[slug])
        paths[checkout] = slug
    if primary != repo or not paths:
        paths.setdefault(primary, primary.name)
    if repo not in paths and hub_rev and hub_rev != "unknown":
        if any(not p.startswith(("docs/tasks_manager/", "docs/areas/"))
               for p in review_policy.changed_paths(repo, hub_rev)):
            paths[repo] = "."
    return review_bases(repo, taskid, st.front, st.ledger, paths, records)


def review_bases(repo, taskid, front, ledger, paths, records):
    """Pinned starting revision per checkout, using the run ledger or its review receipts."""
    import review_policy
    primary = (repo / front.get("code_repo", ".")).resolve()
    hub_rev = front.get("hub_policy_rev") or front.get("base_rev")
    notes = dict(re.findall(r"^Note: Code base (\S+) ([a-f0-9]{7,64})$", "\n".join(ledger), re.M))
    targets = {}
    for checkout, slug in paths.items():
        if not (checkout / ".git").exists():
            raise ReportError(f"{taskid}: missing declared checkout {slug} at {checkout}")
        label = review_policy.repo_label(checkout, repo)
        if label in targets:
            raise ReportError(f"{taskid}: ambiguous repository name {label}; give the code repositories distinct checkout names")
        base = notes.get(slug) or notes.get(label)
        if not base and primary == checkout:
            base = front.get("code_policy_rev") or front.get("base_rev")
        if not base and checkout == repo:
            base = hub_rev
        if not base:
            bases = {r["code_base"] for r in records if r.get("repo") == label and r.get("code_base")}
            if len(bases) != 1:
                raise ReportError(f"{taskid}: record Note: Code base {slug} <starting-commit> in the run ledger")
            base = bases.pop()
        targets[label] = (checkout, base)
    return targets


def live_commits(repo, taskid, st, targets=None):
    """Attribute phase references to their actual repo and retain intervening task fix commits."""
    rows = [commit_of(r).strip("`") for r in st.rows]
    qualified = {ref.partition("@")[0] for ref in rows if "@" in ref}
    if qualified:
        import review_policy
    if targets is None:
        receipts = [json.loads(p.read_text()) for p in (st.path.parent / "review-evidence").glob("*.json")]
        try:
            targets = review_targets(repo, taskid, st, receipts)
        except ReportError:
            # Historical display can retain a SHA even if the code checkout is no longer present.
            code = (repo / st.front.get("code_repo", ".")).resolve()
            label = code.name if code != repo.resolve() else "."
            if qualified and (code / ".git").exists():
                label = review_policy.repo_label(code, repo)
            targets = {label: (code, st.front.get("base_rev"))}
    qualified_repos = {}
    if qualified:
        import sup_workers
        try:
            declared = sup_workers._task_repos(repo, taskid)
            _, mapping = sup_workers._repos(repo)
        except sup_workers.Refused as exc:
            raise ReportError(str(exc)) from exc
        for slug in qualified:
            checkout = mapping.get(slug)
            if not checkout and slug == review_policy.repo_label(repo):
                checkout = repo
            if slug not in declared or not checkout or not (Path(checkout) / ".git").exists():
                raise ReportError(f"{taskid}: cannot verify phase commit in {slug!r}; check Repos and .local/repos.map")
            qualified_repos[slug] = (review_policy.repo_label(checkout, repo), Path(checkout))
    shas = {name: [] for name in targets}
    ordered = []
    for ref in dict.fromkeys(rows):
        slug, sep, sha = ref.partition("@")
        sha = (sha if sep else ref).lower()
        if sep:
            if not re.fullmatch(r"[a-f0-9]{4,64}", sha):
                raise ReportError(f"{taskid}: malformed phase commit {ref!r}")
            name, checkout = qualified_repos[slug]
            resolve(checkout, sha, f"{taskid} phase commit {ref}")
        elif not HEX_RE.fullmatch(sha):
            continue
        elif len(targets) > 1:
            matches = []
            for label, (checkout, base) in targets.items():
                try:
                    rev = resolve(checkout, sha, "phase commit")
                    if rev in git(checkout, "rev-list", "--end-of-options", f"{resolve(checkout, base, 'code base')}..HEAD").splitlines():
                        matches.append(label)
                except ReportError:
                    continue
            if len(matches) != 1:
                raise ReportError(f"{taskid}: phase commit {sha} is missing or ambiguous across {', '.join(targets)}")
            name = matches[0]
        else:
            name = next(iter(targets))
        if not sep:
            checkout = targets[name][0]
        if sha not in shas.setdefault(name, []):
            shas[name].append(sha)
            ordered.append((slug if sep else name, sha, checkout))
    for label, (checkout, base) in targets.items():
        if not (checkout / ".git").exists():
            continue
        try:
            base = resolve(checkout, base, "code base")
            log = git(checkout, "log", "--reverse", "--format=%H%x09%s", f"{base}..HEAD")
        except ReportError:
            continue
        for line in log.splitlines():
            sha, _, subject = line.partition("\t")
            if not re.search(rf"(?<![A-Z0-9-]){re.escape(taskid)}(?![A-Z0-9-])", subject):
                continue
            if any(sha.startswith(old) for old in shas[label]):
                continue
            files = git(checkout, "diff-tree", "--root", "-r", "--no-commit-id", "--name-only", sha).splitlines()
            if any(not f.startswith((TASKS + "/", PLANS_RUNS + "/")) for f in files):
                ordered.append((label, sha, checkout))
    return ordered


def dispatch_checkout(repo, state, stage, event):
    """Match the launch path against this run, including a recorded, since-removed parallel lane."""
    from task_lanes import lane_names

    cwd = event.get("dispatch_cwd")
    phase = event.get("phase")
    if phase is not None:
        if type(phase) is not int or stage != (f"phase-{phase}" if phase else "final"):
            return None
        if phase and str(phase) not in {row[0] for row in state.rows}:
            return None
    elif stage != "final" and stage not in {f"phase-{row[0]}" for row in state.rows}:
        return None
    if cwd == str(repo):
        return repo, None
    if not phase:
        return None
    lane, branch = lane_names(repo, state.front["task"], phase)
    prefix = f"Note: lane phase {phase}:"
    notes = {line for line in state.ledger if line.startswith(prefix)}
    if (cwd != str(lane) or lane.is_symlink()
            or notes != {f"{prefix} worktree {lane}, branch {branch}"}):
        return None
    if lane.exists():
        try:
            if (not (lane / ".git").is_file() or (lane / ".git").is_symlink()
                    or git(lane, "rev-parse", "--path-format=absolute", "--git-common-dir") !=
                    git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
                    or git(lane, "symbolic-ref", "--short", "HEAD").strip() != branch
                    or git(lane, "rev-parse", "--show-toplevel").strip() != str(lane)):
                return None
        except ReportError:
            return None
    return lane, branch


def collect_activity(run, with_usage, repo, state):
    """Portable figures derived from unique reservations; report bodies and provider prompts stay private."""
    events = {}
    missing_ids, conflicts = 0, set()
    checkouts = {}
    dispositions = Counter()
    for kind, stage, name, data in activity_inputs(run):
        if kind == "disposition":
            for ruling in data:
                dispositions[ruling["status"]] += 1
            continue
        key = data.get("id") if isinstance(data, dict) else None
        if with_usage:
            if not isinstance(key, str) or not key.strip():
                missing_ids += 1
                continue
            for field in ("role", "provider", "status", "requested_model", "requested_effort",
                          "effective_model", "effective_effort", "context"):
                if data.get(field) is not None and not isinstance(data[field], str):
                    raise ReportError(f"invalid {field} in dispatch receipt {name}")
            checkout = dispatch_checkout(repo, state, stage, data)
            if key in events:
                if checkouts[key] != checkout or json.dumps(data, sort_keys=True) != json.dumps(events[key], sort_keys=True):
                    conflicts.add(key)
                continue
            checkouts[key] = checkout
        if key:
            events[key] = data

    for key in conflicts:
        del events[key]
    return events, checkouts, dispositions, missing_ids, conflicts


def activity(run, with_usage=False, repo=None, state=None, group=None):
    if with_usage:
        from task_native_usage import UsageGroup
        task = state.front["task"]
        if group is None:
            group = UsageGroup(repo, [task])
        inputs = group.activity[task]
    else:
        inputs = collect_activity(run, False, repo, state)
    events, checkouts, dispositions, missing_ids, conflicts = inputs
    usage = []
    coverage_unknown = bool(missing_ids or conflicts)
    if with_usage:
        from task_usage import claude_usage
        if coverage_unknown:
            usage.append(f"Dispatch coverage unknown: {missing_ids} receipt file(s) without a usable dispatch ID, "
                         f"{len(conflicts)} dispatch ID(s) with conflicting receipts. Their role, tokens and cost are unattributed.")
        usage.extend(group.codex_lines(task, events.values(), coverage_unknown))
        usage.extend(claude_usage(events.values(), coverage_unknown, checkouts))
        usage.append("Codex compaction measurements unknown (no verified boundary).")
        native = group.native_lines(task)
        usage.extend(native or ["Native child and shared coordinator usage unknown (no verified native receipts)."])
        if not any(event.get("gate") == "final" and event.get("role") in ("reviewer", "security-auditor", "spec-validator")
                   for event in events.values()):
            usage.append("Scripted final review usage unknown (no verified scripted final review receipt)."
                         if native else "Final review usage unknown (no verified final review receipt).")
    if not events:
        if with_usage:
            usage.append("Provider-reported cost: unknown (no verifiable scripted dispatch receipts)."
                         if native else "Provider-reported cost: unknown (no verifiable dispatch receipts).")
        return usage
    starts, ends, roles, statuses = [], [], Counter(), Counter()
    seconds, timed, costs = Counter(), Counter(), []
    routing = Counter()
    for data in events.values():
        role = data.get("role") or "unknown"
        roles[role] += 1
        statuses[data.get("status") or "unknown"] += 1
        duration = data.get("elapsed_seconds")
        if type(duration) in (int, float) and duration >= 0 and math.isfinite(duration):
            seconds[role] += duration
            timed[role] += 1
        start, end = (timestamp(data.get(key)) for key in ("started", "finished"))
        if start is not None and end is not None and start <= end:
            starts.append(start)
            ends.append(end)
        price = reported_cost(data.get("cost_usd"))
        if price is not None:
            costs.append(price)
        provider = data.get("provider")
        link = {"codex": "codex_thread_id", "claude": "claude_session_id"}.get(provider)
        session = data.get(link)
        observed = provider if link and isinstance(session, str) and THREAD.fullmatch(session) else None
        routing[(role, provider, data.get("requested_model"), data.get("requested_effort"),
                 data.get("effective_model"), data.get("effective_effort"), data.get("context"),
                 observed if with_usage else None)] += 1
    pairs = lambda counts: ", ".join(f"{key}={value}" for key, value in sorted(counts.items()))
    elapsed = (f"{(max(ends) - min(starts)).total_seconds():.1f}s"
               if len(starts) == len(ends) == len(events) else "unknown")
    label = "Verified dispatches" if coverage_unknown else "Dispatches"
    lines = [f"{label}: {len(events)} ({pairs(statuses)}); elapsed between first start and last finish: {elapsed}."]
    for role, count in sorted(roles.items()):
        timed_count = f"{timed[role]} verified" if coverage_unknown else f"{timed[role]}/{count}"
        lines.append(f"Agent time: {role}: {seconds[role]:.1f}s over {timed_count} measured dispatches.")
    total = reported_cost(sum(map(float, costs))) if costs else None
    cost = f"${total:.4f}" if total is not None else "unknown"
    if coverage_unknown:
        lines.append(f"Provider-reported cost: total unknown; verified subtotal {cost} across {len(costs)} priced dispatch(es).")
    elif with_usage and 0 < len(costs) < len(events):
        lines.append(f"Provider-reported cost: total unknown; verified subtotal {cost}; coverage {len(costs)}/{len(events)} dispatches.")
    else:
        lines.append(f"Provider-reported cost: {cost}; coverage {len(costs)}/{len(events)} dispatches.")
    for route, count in sorted(routing.items(), key=lambda item: str(item[0])):
        role, provider, req_model, req_effort, model, effort, context, observed = [str(x or "unknown") for x in route]
        selection = f"requested provider {provider}, observed provider {observed}" if with_usage else f"on {provider}"
        lines.append(f"Routing: {role} {selection}: {count} {context}, requested {req_model}/{req_effort}, "
                     f"effective {model}/{effort}.")
    if dispositions:
        lines.append(f"Review findings: {pairs(dispositions)} (observations across repair waves).")
    followups = [p for p in sorted(Path(run).glob("*/followups.md")) if not p.is_symlink() and not p.parent.is_symlink()]
    if followups:
        count = sum(len(re.findall(r"^\d+\. ", p.read_text(encoding="utf-8"), re.M)) for p in followups)
        lines.append(f"Follow-ups: {count} non-blocking finding(s) in "
                     f"{', '.join(p.parent.name + '/followups.md' for p in followups)}; file them as tasks at closeout.")
    return lines + usage


def budget(repo, taskid):
    import task_objective
    if not ID_RE.fullmatch(taskid):
        return []
    _, obj = task_objective.locate(repo, taskid)
    limits = []
    for key, gate in sorted(obj["gates"].items()):
        limit = gate["limit"] + sum(e["extra"] for e in gate.get("extensions", []))
        used = len(gate["waves"])
        limits.append(f"{key} {max(0, limit-used)}/{limit} remaining")
    return limits


def closeout_decisions(root, checkout, base, hub_rev, state_path, front, criterion, gates):
    """Resolve explicit closeout checks against the same package the final reviewer saw."""
    import review_policy
    import task_provider_profile as profile
    from task_run import RunError

    heads = None
    touched = review_policy.changed_paths(checkout, base)
    try:
        selected = profile.declaration(criterion.read_text())
        if selected or front.get("maintenance_providers"):
            from maintenance_check import verify_final

            if (not selected or selected != front.get("maintenance_providers") or checkout != root
                    or front.get("task_file") != criterion.relative_to(root).as_posix()
                    or review_policy.revision(checkout, base) != front.get("code_policy_rev")):
                raise ValueError("maintenance closeout does not match the recorded task and checkout")
            disposition, package = verify_final(root, state_path, front, rebuild=True)
            if disposition or not package:
                raise ValueError(f"maintenance closeout lacks current final approval: {disposition}")
            tree, approved_policy, approved_coverage = package
            heads = {str(checkout): tree}
            touched = sorted(set(touched) | set(review_policy.changed_paths(checkout, base, tree)))
    except (ImportError, RunError, subprocess.SubprocessError) as exc:
        raise ValueError(f"cannot verify maintenance closeout: {exc}") from exc
    decisions = [review_policy.resolve(checkout, root, gate=gate, paths=touched, code_rev=base,
                                       hub_rev=hub_rev, caller=front.get("runtime")) for gate in gates]
    if heads:
        # A profiled run requires the independent final even when checkout policy makes peers optional.
        final = decisions[0]
        if (final["fingerprint"] != approved_policy or
                review_policy.coverage(final, criterion, heads=heads) != approved_coverage):
            raise ValueError("maintenance closeout policy or package differs from the approved final")
        final["providers"] = sorted(set(final["providers"]) | {"peer"})
    return decisions, heads


def archive_evidence(repo, taskid):
    """Save compact attestations and commit references before closeout removes the live run."""
    import review_policy
    path, archived, _ = find_task(repo, taskid)
    run = repo / TASKS / "_runs" / taskid
    if not path or archived or not (run / "state.md").is_file():
        raise ReportError(f"{taskid}: archive-evidence needs an active task with a run state")
    st = State(run / "state.md")
    text = path.read_text()
    summary = re.search(r"^## Completion summary[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not summary:
        raise ReportError("write the task's Completion summary before archiving evidence")
    entries = [json.loads(entry.read_text()) for entry in sorted((run / "review-evidence").glob("*.json"))]
    targets = review_targets(repo, taskid, st, entries)
    hub_rev = st.front.get("hub_policy_rev") or st.front.get("base_rev")
    hub_rev = resolve(repo, hub_rev if hub_rev not in ("unknown", "", None) else "HEAD", "hub base")
    refs = [f"Commit: {name} {sha}" for name, sha, _ in live_commits(repo, taskid, st, targets)]
    if st.front.get("runtime") in ("claude", "codex"):
        refs.append("Review runtime: " + st.front["runtime"])
    records = []
    for label, (code, base) in targets.items():
        code_rev = resolve(code, base if base not in ("unknown", "", None) else "HEAD", f"{label} base")
        refs.append(f"Review base: {label} {code_rev}")
        decisions, heads = closeout_decisions(repo, code, code_rev, hub_rev, st.path, st.front, path,
                                              ("final", "closeout", "integration"))
        for decision in decisions:
            missing = review_policy.missing(decision, run, path, heads=heads)
            drift = [b for b in decision["blockers"] if "changed after" in b]
            if missing or drift:
                raise ReportError(f"{taskid}: {label} {decision['gate']} lacks reconciled evidence: {missing + drift}")
        expected = review_policy.coverage(decisions[0], path, heads=heads)
        for rec in entries:
            if rec["coverage"] != expected or rec.get("repo", label) != label:
                continue
            report = (run / rec["report"]).resolve()
            if (not report.is_relative_to(run.resolve()) or not report.is_file()
                    or rec["sha256"] != hashlib.sha256(report.read_bytes()).hexdigest() or not review_policy.passed(report)):
                continue
            records.append({**rec, "repo": label, "code_base": code_rev, "hub_base": hub_rev, "verdict": "PASS",
                            "blob": git(repo, "hash-object", "--no-filters", str(report)).strip()})
    if records:
        name = f"{taskid}-review-evidence.json"
        target = target_dir(repo, name) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(records, sort_keys=True, indent=2) + "\n"
        with tempfile.NamedTemporaryFile(mode="w", dir=target.parent, delete=False) as handle:
            handle.write(payload)
        Path(handle.name).replace(target)
        refs.append(f"Archive evidence: {target.relative_to(repo)} {hashlib.sha256(payload.encode()).hexdigest()}")
        refs.extend(dict.fromkeys(f"Review: {rec['repo']} {rec['blob']} {rec['report']}" for rec in records))
    refs.extend("Run metric: " + line for line in activity(run))
    if not any(clean(line).startswith("Base:") for line in summary.group(1).splitlines()):
        anchor = st.front.get("hub_policy_rev") or st.front.get("base_rev")
        if anchor and anchor != "unknown":
            refs.insert(0, f"Base: {anchor}")
    tail = [line for line in summary.group(1).splitlines()
            if not clean(line).startswith(("Commit:", "Review:", "Review base:", "Review runtime:", "Archive evidence:", "Run metric:"))]
    body = "\n".join(tail).rstrip() + "\n" + "\n".join(refs) + "\n\n"
    content = text[:summary.start(1)] + body + text[summary.end(1):]
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        handle.write(content)
    Path(handle.name).chmod(path.stat().st_mode)
    Path(handle.name).replace(path)


def build(repo: Path, taskid: str, since_arg: str | None, with_usage: bool = False, group=None) -> tuple[str, str]:
    """Return (file name, content) for one task."""
    sp = repo / TASKS / "_runs" / taskid / "state.md"
    try:
        st = task_state(sp, taskid)
    except (ValueError, IndexError) as exc:
        raise ReportError(f"{taskid}: unreadable run state ({exc})") from None
    path, archived, both = find_task(repo, taskid)
    if path is None and st is None:
        raise ReportError(f"{taskid}: no task file and no run state")
    if st is None and not archived:
        raise ReportError(f"{taskid}: no run state and the task is not archived")
    text = path.read_text(encoding="utf-8", errors="replace") if path else ""
    m = re.search(r"^## Completion summary[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    summary = [clean(x) for x in m.group(1).split("\n")] if m else []
    rows = st.rows if st else []
    if any(len(r) < 8 for r in rows):
        raise ReportError(f"{taskid}: unreadable run state (a phase row has fewer than 8 cells)")
    ledger = [clean(x) for x in st.ledger] if st else []
    base_arg = st.front.get("base_rev", "") if st else next((x[5:].strip() for x in summary if x.startswith("Base:")), "")
    anchor = resolve(repo, base_arg, f"{taskid} base_rev") if st or base_arg else ""
    since = resolve(repo, since_arg, "--since") if since_arg else ""
    if not (anchor or since):
        raise ReportError(f"{taskid}: no run state to date the report; add a `Base: <rev>` line to the "
                          "task's completion summary or pass --since <rev>")
    date = git(repo, "show", "-s", "--format=%cs", anchor or since).strip()

    status = {r[0]: r[1] for r in rows}
    open_ = not archived and any(s != "committed" for s in status.values())
    needs, hist, notes, explained = [], [], [], set()
    for r in rows:
        if r[1] in ("parked", "blocked"):
            needs.append(f"- Phase {r[0]} is {r[1]}")
            why = [x for x in ledger if re.match(rf"(Phase {r[0]}:|Note: (parked|blocked) phase {r[0]}\b)", x)]
            needs += [f"  - {x}" for x in why]
            explained.update(why)
    stuck = [r for r in rows if open_ and r[1] not in ("committed", "parked", "blocked")]  # no row note says why
    if stuck:
        needs += [f"- Phase {r[0]} is {r[1]}" for r in stuck]
        needs += [f"  - {x}" for x in ledger[::-1] if x.startswith("Note: run aborted")][:1]
    for x in dict.fromkeys(x for x in ledger + summary if KEPT.match(x)):
        if KEPT.match(x).group(2):
            pm = re.match(r"Note: (?:parked|blocked) phase (\d+)\b", x)
            live = open_ and not (pm and status.get(pm.group(1)) == "committed")
            if x not in explained:
                (needs if live else hist).append(f"- {x}")
        else:
            notes.append(f"- {x}")

    out = [f"# Morning report: {taskid}", "", "## Needs you", ""] + (needs or ["Nothing open."])
    sm = re.search(r"^\|\s*Status\s*\|\s*([^|]*?)\s*\|", text, re.M)
    out += ["", "## Task", "", f"Status: {sm.group(1) if sm else 'no task file' if path is None else 'unknown'}"]
    out += [f"Source: {'run state' if rows else 'completion summary of the archived task'}"]
    if both:
        out += ["Also present in _todos_archived; reported from _todos."]
    if rows:
        out += ["", "| Phase | Status | Spec | Quality | Security | Open | Commit |", "|---|---|---|---|---|---|---|"]
        out += ["| " + " | ".join(r[:2] + r[3:8]) + " |" for r in rows]
    out += ["", "## Decisions, rulings and notes", ""] + (notes or ["None."])
    out += ["", "## Parked during the run", ""] + (hist or ["None."])
    out += ["", "## Commits", ""]
    lines, missing = [], False
    if st:
        commits = live_commits(repo, taskid, st)
    else:
        commits = []
        for line in summary:
            match = re.fullmatch(r"Commit: (.+) ([0-9a-f]{4,64})", line)
            if match:
                label, sha = match.groups()
                commits.append((label, sha, repo if label == "." else None))
    for label, sha, checkout in commits:
        prefix = "" if label == "." else f"{label}@"
        subject = ""
        if checkout and checkout.is_dir():
            try:
                subject = " " + git(checkout, "show", "-s", "--format=%s", "--end-of-options", sha + "^{commit}").strip()
            except ReportError:
                missing = True
        lines.append(f"- {prefix}{sha}{subject}")
    out += lines or ["None recorded."]
    if missing:
        out += ["", "Some commits have no subject: they are not in this repository (`code_repo` or rewritten history)."]
    reviews = [line for line in summary if line.startswith(("Review:", "Archive evidence:"))]
    if reviews:
        out += ["", "## Archived review evidence", "", *[f"- {line}" for line in reviews]]
    if st:
        metrics = activity(sp.parent, with_usage, repo, st, group)
    else:
        metrics = [line.removeprefix("Run metric: ") for line in summary if line.startswith("Run metric: ")]
        if with_usage:
            metrics.append("Codex usage unknown (no live dispatch receipts).")
            metrics.append("Claude usage unknown (no live dispatch receipts).")
            if not any(line.startswith("Provider-reported cost:") for line in metrics):
                metrics.append("Provider-reported cost: unknown (no archived cost metric).")
    limits = budget(repo, taskid)
    if metrics or limits:
        out += ["", "## Run activity", "", *[f"- {line}" for line in metrics]]
        if limits:
            out.append("- Fix and critique allowance: " + ", ".join(limits))
    if since:
        log = git(repo, "log", "--first-parent", "--format=%H%x09%s", f"{since}..HEAD", "--", ".", f":(exclude){REPORTS}")
        out += ["", f"## Commits since {since_arg} (depends on HEAD)", ""]
        out += [f"- {h[:12]} {s}" for h, _, s in (ln.partition("\t") for ln in log.splitlines())] or ["None."]
    return f"{date}-{taskid}.md", "\n".join(out) + "\n"


def target_dir(repo: Path, name: str) -> Path:
    """The report directory, refusing symlinks on the way and a target that is not a regular file."""
    d = repo
    for part in REPORTS.split("/"):
        d = d / part
        if d.is_symlink():
            raise ReportError(f"{d.relative_to(repo)} is a symlink")
    target = d / name
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ReportError(f"{REPORTS}/{name} is not a regular file")
    return d


def write(repo: Path, name: str, content: str) -> None:
    d = target_dir(repo, name)
    d.mkdir(parents=True, exist_ok=True)
    target = d / name
    if target.exists():
        mode = stat.S_IMODE(target.stat().st_mode)
    else:
        mask = os.umask(0)
        os.umask(mask)
        mode = 0o666 & ~mask
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".report-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        os.chmod(tmp, mode)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def main(argv: list[str], repo: Path) -> int:
    ids, since, i = [], None, 0
    with_usage = False
    while i < len(argv):
        if argv[i] == "--since" and i + 1 < len(argv):
            since, i = argv[i + 1], i + 2
        elif argv[i] == "--usage":
            with_usage = True
            i += 1
        elif argv[i].startswith("-"):
            print(USAGE, file=sys.stderr)
            return 2
        else:
            ids.append(argv[i])
            i += 1
    bad = [t for t in ids if not ID_RE.fullmatch(t)]
    if not ids or bad:
        print(f"ERROR: bad task id {bad[0]!r}\n{USAGE}" if bad else USAGE, file=sys.stderr)
        return 2
    try:
        group = None
        if with_usage:
            from task_native_usage import UsageGroup
            group = UsageGroup(repo, ids)
        files = [build(repo, t, since, with_usage, group) for t in dict.fromkeys(ids)]
        for name, _ in files:
            target_dir(repo, name)
        for name, content in files:
            write(repo, name, content)
            print(f"{REPORTS}/{name}")
    except (ReportError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


# ---- at task status ------------------------------------------------------------

def printable(text: str) -> str:
    """Drop control and other non-printable characters: a session can write state.md and .status, and their text
    reaches a terminal (and the status line)."""
    return "".join(c for c in text if c.isprintable())


def marker_rows(marker: Path) -> list[list[str]]:
    """The tab-split lines of a run-guard marker (hooks/run-guard.sh documents them); [] for anything else."""
    if MARKER_SIDE.search(marker.name) or not marker.is_file():
        return []
    try:
        rows = [x.split("\t") for x in marker.read_text(errors="replace").split("\n") if x]
    except OSError:
        return []
    return rows if all(r[0] in ("task", "state", "meta") and len(r) > 1 for r in rows) else []


def marker_stop(marker: Path) -> tuple[float, str, str] | None:
    """(mtime, kind, text) of the last stop the Stop hook let through, from `<marker>.status`."""
    p = marker.with_name(marker.name + ".status")
    try:
        kv = dict(x.partition("=")[::2] for x in p.read_text(errors="replace").split("\n") if "=" in x)
        return p.stat().st_mtime, printable(kv.get("kind", "")), printable(kv.get("text", ""))
    except OSError:
        return None


def marker_ids(rows: list[list[str]]) -> list[str]:
    return [r[2] if r[0] == "task" else Path(r[1]).parent.name for r in rows
            if (r[0] == "state" and len(r) > 1) or (r[0] == "task" and len(r) > 2)]  # a malformed line is skipped


def final_stage(root: Path, st: State, explicit: bool) -> str:
    """Describe the recorded disposition after the phase rows, without resolving live policy."""
    rid = st.path.parent.name
    profile = st.front.get("maintenance_providers")
    unknown = "final unknown" if explicit or profile else ""
    if profile:
        if st.front.get("task") != rid or not ID_RE.fullmatch(rid) or st.path != root / TASKS / "_runs" / rid / "state.md":
            return unknown
        try:
            from maintenance_check import final_status
            return final_status(root, st)
        except (ImportError, OSError, ValueError, RecursionError, subprocess.SubprocessError):
            return unknown
    try:
        with directory(st.path.parent) as parent:
            try:
                outcome = json.loads(read_text(parent, "final-outcome.json"))
            except FileNotFoundError:
                return "" if st.front.get("final_review") == "skipped" else unknown
            status = outcome.get("status") if isinstance(outcome, dict) else None
            if status in ("blocked", "failed", "exhausted"):
                return f"final {status}"
            if status != "passed":
                return unknown
            return ""
    except (OSError, ValueError, ReportError, RecursionError):
        return "final unknown"


def running_jobs() -> list[dict]:
    """The metadata of every `at job` still running, of any repository."""
    import job
    here = job.jobs_dir()
    found = here.glob("*/meta.json") if os.environ.get("AGENTS_JOB_DIR") else here.parent.glob("*/*/meta.json")
    metas = [(p.parent, job.read_meta(p.parent)) for p in sorted(found)]
    return [m for d, m in metas if m and job.read_rc(d) is None and job.alive(m.get("pid"), m.get("start"))]


def open_question(marker: Path, states: list[Path]) -> str:
    """The recorded owner question of a run: the stop's `needs=` or BLOCKED text, else the newest `Needs you:` or
    `Note: parked` line of a run state that still has an open row."""
    try:
        kv = dict(x.partition("=")[::2] for x in marker.with_name(marker.name + ".status")
                  .read_text(errors="replace").split("\n") if "=" in x)
    except OSError:
        kv = {}
    if kv.get("needs") or kv.get("kind") == "BLOCKED":
        return kv.get("needs") or kv.get("text", "")
    for sp in states:
        try:
            st = State(sp)
        except (OSError, ValueError, IndexError):
            continue
        states_of = {r[1] for r in st.rows if len(r) > 1}
        if states_of - {"committed"}:
            for x in reversed(st.ledger):
                if x.startswith("Note: parked") and "parked" not in states_of:
                    continue  # answered: no row is parked any more
                if m := re.match(r"(?:Needs you:|Note: parked(?: phase \d+)?:)\s*(.*)", x):
                    return m.group(1)
    return ""


def status_all(guard: Path) -> int:
    """One line per armed run of this machine, whatever its repository. Reads files only."""
    import lease
    leases, jobs = lease.held(), running_jobs()
    shown, lines = set(), 0

    def holds(name: str, rec: dict) -> str:
        return f"{name} ({rec.get('task') or '-'})"

    for marker in sorted(guard.iterdir()) if guard.is_dir() else []:
        rows = marker_rows(marker)
        stop = marker_stop(marker)
        if not rows or (stop and stop[1] == "DONE"):
            continue
        parts, states, roots = [f"session {marker.name[:8]}"], [], []
        for r in rows:
            if r[0] == "task" and len(r) > 2:
                root, rid = Path(r[1]), r[2]
                sp = root / TASKS / "_runs" / rid / "state.md"
            elif r[0] == "state":
                sp = Path(r[1])
                rid = sp.parent.name
                root = next((x for x in sp.parents if (x / ".git").exists()), sp.parent)
            else:
                continue
            roots.append(str(root))
            what = "not started"
            if sp.is_file():
                states.append(sp)
                try:
                    st = State(sp)
                    todo = [x for x in st.rows if len(x) > 1 and x[1] != "committed"]
                    what = (f"phase {todo[0][0]} {todo[0][1]}" if todo else "every phase committed") + \
                        f" ({len(st.rows) - len(todo)}/{len(st.rows)})"
                except (OSError, ValueError, IndexError):
                    what = "unreadable state.md"
            parts.append(f"{rid} {what}")
        running = [j.get("name", "?") for j in jobs if j.get("repo") in roots]
        if running:
            parts.append("job " + ", ".join(running))
        if question := open_question(marker, states):
            parts.append(f"Needs you: {question[:160]}")
        mine = [(n, rec) for n, rec in leases if rec.get("session") == marker.name]
        if mine:
            shown.update(n for n, _ in mine)
            parts.append("holds " + ", ".join(holds(n, rec) for n, rec in mine))
        print(printable(" · ".join(parts)))
        lines += 1
    rest = ", ".join(holds(n, rec) for n, rec in leases if n not in shown)
    if not lines:
        print(printable("no armed run on this machine" + (f" · leases held: {rest}" if rest else "")))
    elif rest:
        print(printable(f"other leases held: {rest}"))
    return 0


def status_main(argv: list[str], repo: Path, guard: Path) -> int:
    if argv == ["--all"]:
        return status_all(guard)
    if any(a.startswith("-") for a in argv):
        print("usage: at task status [<TASK-ID|run id>...] | at task status --all", file=sys.stderr)
        return 2
    repo = repo.resolve()
    markers = []
    try:
        entries = sorted(guard.iterdir()) if guard.is_dir() else []
    except OSError:  # an unreadable guard dir hides only the marker runs
        entries = []
    for m in entries:
        rows = marker_rows(m)
        cwd = next((Path(r[2]) for r in rows if r[0] == "meta" and r[1] == "cwd" and len(r) > 2), None)
        if cwd and (cwd == repo or repo in cwd.parents):
            markers.append((m, rows))
    paths = sorted((repo / TASKS / "_runs").glob("*/state.md")) + sorted((repo / PLANS_RUNS).glob("*/state.md"))
    # a marker `state` path counts only as a state.md inside this repo or one of its worktrees
    try:
        roots = [Path(x[9:]).resolve() for x in git(repo, "worktree", "list", "--porcelain").split("\n") if x.startswith("worktree ")]
    except ReportError:
        roots = []
    roots = [repo] + roots
    paths += [Path(r[1]) for _, rows in markers for r in rows if r[0] == "state" and Path(r[1]).name == "state.md"]
    shown, seen_ids = 0, set()
    for sp in dict.fromkeys(p.resolve() for p in paths if p.is_file()):
        root = max((x for x in roots if x in sp.parents), key=lambda x: len(x.parts), default=None)
        if root is None:
            continue
        rid = sp.parent.name
        if argv and rid not in argv:
            continue
        seen_ids.add(rid)  # it has a state.md: even a finished run is not a chain parent
        try:
            st = State(sp)
        except (OSError, ValueError, IndexError):
            print(printable(f"{rid} · unreadable state.md ({sp.relative_to(root)})"))
            shown += 1
            continue
        todo = [r for r in st.rows if len(r) > 1 and r[1] != "committed"]
        phase = f"phase {todo[0][0]} {todo[0][1]}" if todo else final_stage(root, st, bool(argv))
        if not phase:
            continue
        parts = [rid, f"{len(st.rows) - len(todo)}/{len(st.rows)} committed", phase, *budget(repo, rid)]
        note = next((printable(x) for x in reversed(st.ledger) if x.startswith("Note:")), "")
        if note:
            parts.append(note[:160 if phase.startswith("final ") else 80])
        if phase.startswith("final ") and st.front.get("updated"):
            parts.append(f"state updated {st.front['updated']}")

        mine = [m for m, rows in markers if any((r[0] == "task" and r[2:3] == [rid])
                                                or (r[0] == "state" and Path(r[1]).resolve() == sp) for r in rows)]
        stops = [s for s in map(marker_stop, mine) if s and s[1] and s[1] != "DONE"]
        if stops:
            _, kind, text = max(stops)
            parts.append(f"{kind} {text[:80]}".rstrip())
        print(printable(" · ".join(parts)))
        shown += 1
    for rid in [a for a in argv if a not in seen_ids]:
        shown += chain_status(repo, rid, markers)
    if not shown:
        print("no open run")
    return 0


def chain_status(repo: Path, rid: str, markers: list) -> int:
    """For a task with no state.md of its own, the parent of an armed chain: one line with its last Execution-log
    entry and the state of each task the chain's run-guard marker names (archived, a run, or waiting). 0 when no
    armed marker names it with other tasks."""
    files = sorted((repo / TASKS / "_todos").glob(f"{rid}[-_]*.md"))
    chain = []
    for _, rows in markers:
        ids = [r[2] for r in rows if r[0] == "task" and len(r) > 2]
        if rid in ids:
            chain += [i for i in ids if i != rid and i not in chain]
    if not chain:
        return 0
    last = ""
    if files:
        log, inside = [], False
        for line in files[0].read_text(errors="replace").splitlines():
            if line.startswith("## "):
                inside = line.strip().lower() == "## execution log"
            elif inside and line.strip():
                log.append(line.strip().lstrip("- "))
        last = log[-1] if log else ""

    def state(c: str) -> str:
        if sorted((repo / TASKS / "_todos_archived").glob(f"{c}[-_]*.md")):
            return "archived"
        return "run open" if (repo / TASKS / "_runs" / c / "state.md").is_file() else "waiting"
    parts = [rid, "no run state of its own"]
    if chain:
        parts.append("chain: " + ", ".join(f"{c} {state(c)}" for c in chain))
    if last:
        parts.append(f"last log: {last[:120]}")
    print(printable(" · ".join(parts)))
    return 1
