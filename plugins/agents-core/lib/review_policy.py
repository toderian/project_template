"""Resolve additive downstream review requirements from committed Git blobs; bind reports to covered inputs."""
import argparse
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

POLICY = ".agents/review-policy.json"
GATES = {"plan": 1, "phase": 2, "final": 1, "closeout": 1, "push": 2, "integration": 1}
PHASE = {"spec", "quality", "security"}
PERSPECTIVES = PHASE | {"blind", "simplicity", "unanchored"}
PROVIDERS = {"claude", "codex", "peer"}


class PolicyError(ValueError):
    pass


def git(repo, *args):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if result.returncode:
        raise PolicyError(f"{repo}: {result.stderr.decode(errors='replace').strip() or 'git command failed'}")
    return result.stdout


def revision(repo, ref):
    return git(repo, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode().strip()


def policy_blob(repo, rev):
    if not git(repo, "ls-tree", "--end-of-options", rev, "--", POLICY):
        return b""
    return git(repo, "show", "--end-of-options", f"{rev}:{POLICY}")


def fields(obj, allowed):
    if not isinstance(obj, dict) or set(obj) - set(allowed):
        raise PolicyError(f"expected object with fields from {sorted(allowed)}")


def rules(data):
    fields(data, {"version", "gates", "sensitive"})
    if type(data.get("version")) is not int or data["version"] != 1:
        raise PolicyError("expected version 1")
    sensitive = data.get("sensitive", [])
    if not isinstance(sensitive, list):
        raise PolicyError("sensitive must be an array")
    for item in [{"gates": data.get("gates", {})}, *sensitive]:
        fields(item, {"path", "gates"})
        pattern = item.get("path", "*")
        if not isinstance(pattern, str) or not pattern or pattern.startswith("/") or ".." in pattern.split("/"):
            raise PolicyError("path must be a checkout-relative glob")
        gates = item.get("gates")
        fields(gates, GATES)
        for gate, rule in gates.items():
            fields(rule, {"perspectives", "providers", "fix_cap", "repair_ceiling", "auto_gates", "separate_native"})
            if type(rule.get("separate_native", False)) is not bool:
                raise PolicyError(f"{gate}.separate_native must be boolean")
            for key, allowed in (("perspectives", PHASE if gate == "phase" else PERSPECTIVES), ("providers", PROVIDERS)):
                values = rule.get(key, [])
                if not isinstance(values, list) or not all(isinstance(s, str) and s in allowed for s in values):
                    raise PolicyError(f"invalid {key} in {gate}: allowed {sorted(allowed)}")
            for key in ("fix_cap", "repair_ceiling", "auto_gates"):
                if type(rule.get(key, 0)) is not int or rule.get(key, 0) < 0:
                    raise PolicyError(f"{gate}.{key} must be a nonnegative integer")
            yield gate, rule, pattern


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def resolve(code, hub=None, *, code_rev="HEAD", hub_rev="HEAD", gate="final", paths=None, caller=None):
    """paths=None applies all sensitive rules to an unknown future diff. Local consent is checked in code."""
    import peer
    code, hub = Path(code).resolve(), Path(hub or code).resolve()
    if gate not in GATES:
        raise PolicyError(f"unknown review gate {gate}")
    perspectives, providers, caps, ceilings, sources, blockers = set(), set(), [], [], [], []
    autos = []
    separate_native = False
    revisions = {}
    locations = [(code, code_rev)] + ([(hub, hub_rev)] if hub != code else [])
    for checkout, ref in locations:
        rev = revisions[str(checkout)] = revision(checkout, ref)
        blob = policy_blob(checkout, rev)
        if policy_blob(checkout, "HEAD") != blob:
            blockers.append(f"{checkout}/{POLICY} changed after {rev}; reconcile the policy and record a new baseline")
        if not blob:
            continue
        try:
            for applies, rule, pattern in rules(json.loads(blob)):
                if applies != gate or (pattern != "*" and paths is not None
                                       and not any(fnmatch.fnmatchcase(p, pattern) for p in paths)):
                    continue
                separate_native |= rule.get("separate_native", False)
                perspectives.update(rule.get("perspectives", []))
                providers.update(rule.get("providers", []))
                if "fix_cap" in rule:
                    caps.append(rule["fix_cap"])
                if "repair_ceiling" in rule:
                    ceilings.append(rule["repair_ceiling"])
                if "auto_gates" in rule:
                    autos.append(rule["auto_gates"])
                sources.append({"repo": str(checkout), "revision": rev, "file": POLICY, "path": pattern, **rule})
        except (ValueError, UnicodeError) as exc:
            raise PolicyError(f"{checkout}/{POLICY}@{rev}: {exc}") from exc
    if gate in ("final", "closeout", "push") and peer.required(code):
        providers.add("peer")
        sources.append({"repo": str(code), "setting": peer.REQUIRED_KEY, "providers": ["peer"]})
    # Only a gate-capable CLI calls a gate: an advisory one (oc-glm) neither selects nor stands in for a reviewer.
    selected, reason = peer.pick(code, caller, allow_self=True) if caller in peer.GATE_CLIS else (None, "supply --from claude|codex")
    for name in sorted(providers):
        # A self-peer (the caller is the only CLI listed) stands in for the generic `peer`, never a named provider.
        if not selected or (name != "peer" and (name != selected[0] or name == caller)):
            why = reason or (f"a self-peer of {caller} satisfies only the generic peer provider" if selected[0] == caller
                             else f"selected peer is {selected[0]}, required peer is {name}")
            blockers.append(f"{code}: {gate} requires {name}: {why}; check local consent with at peer status --from {caller}")
    effective = dict(separate_native=separate_native, perspectives=sorted(perspectives), providers=sorted(providers),
                     fix_cap=min(caps) if caps else GATES[gate])
    # Repairs may run past the cap, up to two more, while the blocking count keeps reaching new minima; a committed
    # `repair_ceiling` wins. The ceiling stays out of the fingerprint: raising it never invalidates recorded evidence.
    ceiling = min(ceilings) if ceilings else effective["fix_cap"] + 2
    return dict(**effective, fingerprint=digest(effective), repair_ceiling=ceiling,
                auto_gates=min(autos) if autos else 1, gate=gate, code=str(code), hub=str(hub), revisions=revisions, caller=caller, selected_peer=selected[0] if selected else None,
                blockers=blockers, sources=sources)


def _criterion_text(text):
    text = re.split(r"^## (?:Execution log|Completion harvest|Completion summary)\s*$", text, 1, re.M | re.I)[0]
    text = re.sub(r"^\|\s*(?:Created|Updated|Last executed|Status)\s*\|.*?\n", "", text, flags=re.M | re.I)
    return re.sub(r"(?m)^(\s*[-*] )\[[xX ]\]", r"\1[]", text).strip()


def changed_paths(repo, rev, end=None):
    """Include renames as delete/add, staged, unstaged and untracked paths."""
    changed = git(repo, "--no-optional-locks", "diff", "--no-ext-diff", "--no-renames", "--name-only", "-z",
                  "--end-of-options", rev, *([end] if end else []), "--")
    others = b"" if end else git(repo, "ls-files", "-z", "--others", "--exclude-standard")
    return sorted(os.fsdecode(raw) for raw in set((changed + others).split(b"\0")) if raw)


def common_dir(repo):
    return Path(os.fsdecode(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())).resolve()


def repo_label(repo, hub=None):
    """Use the downstream registry slug when a local map identifies this Git repository."""
    common = common_dir(repo)
    if hub is not None:
        if common == common_dir(hub):
            return "."
        mp = Path(hub) / ".local/repos.map"
        if mp.is_file():
            for line in mp.read_text().splitlines():
                slug, sep, path = line.partition(":")
                mapped = Path(path.strip())
                if (sep and re.fullmatch(r"[a-z][a-z0-9-]*", slug.strip()) and mapped.is_absolute()
                        and (mapped / ".git").exists() and (mapped.resolve() == Path(repo).resolve()
                        or common_dir(mapped) == common)):
                    return slug.strip()
    return common.parent.name if common.name == ".git" else common.name


def file_content(repo, name, rev):
    if rev:
        row = git(repo, "ls-tree", "-z", "--end-of-options", rev, "--", f":(literal){name}")
        if not row:
            return "absent", None
        mode, _, oid = row.split(b"\t", 1)[0].split()
        if mode == b"160000":
            return "gitlink", oid
        return mode.decode(), git(repo, "cat-file", "blob", oid.decode())
    path = repo / name
    if path.is_symlink():
        return "120000", os.fsencode(os.readlink(path))
    if path.is_file():
        return ("100755" if path.stat().st_mode & stat.S_IXUSR else "100644"), path.read_bytes()
    if path.is_dir():
        if git(path, "status", "--porcelain"):
            raise PolicyError(f"dirty submodule {path}: establish a reviewable revision first")
        return "gitlink", revision(path, "HEAD").encode()
    return "absent", None


def _coverage(decision, criterion_name, text, heads=None, plan_path=None):
    covered = []
    for checkout, rev in decision["revisions"].items():
        repo = Path(checkout)
        end = (heads or {}).get(checkout)
        items = []
        for name in changed_paths(repo, rev, end):
            file = Path(name)
            task_copy = file.name == criterion_name and file.parent.name in ("_todos", "_todos_archived")
            if (task_copy or (checkout == decision["hub"] and name == plan_path)
                    or name.startswith(("docs/tasks_manager/_runs/", "docs/tasks_manager/_reports/",
                                              "docs/_plans/_runs/", "docs/tasks_manager/_objectives/"))
                    or name in ("docs/tasks_manager/_active.md", "docs/tasks_manager/_done.md")):
                continue
            mode, content = file_content(repo, name, end)
            if name.startswith("docs/areas/") and content is not None:
                # The ledger rewrites these precise generated blocks when archiving a task.
                pattern = rb"(?ms)^<!-- BEGIN (generated-area-(?:status|overview)) -->.*?^<!-- END \1 -->"
                content = re.sub(pattern, b"", content)
                old_mode, old = file_content(repo, name, rev)
                if old_mode == mode and old is not None and re.sub(pattern, b"", old) == content:
                    continue
            items.append((name, mode, hashlib.sha256(content).hexdigest() if content is not None else ""))
        covered.append(("code" if checkout == decision["code"] else "hub", repo_label(repo, decision["hub"]), rev, items))
    return coverage_digest(covered, criterion_name, text)


def coverage_digest(covered, criterion_name, text):
    return digest([covered, criterion_name, _criterion_text(text)])


def coverage(decision, criterion, *, heads=None):
    criterion = Path(criterion).resolve()
    hub = Path(decision["hub"])
    plan_path = criterion.relative_to(hub).as_posix() if criterion.parent == hub / "docs/_plans" else None
    return _coverage(decision, criterion.name, criterion.read_text(encoding="utf-8"), heads, plan_path)


def passed(report):
    return passed_text(report.read_text(encoding="utf-8"))


def passed_text(text):
    import task_run
    found = set(task_run.findings(text))
    header = task_run.findings_header(text)
    statuses = re.findall(r"^\s*(?:#+\s*)?Status:\s*(.*?)\s*$", text, re.M)
    verdicts = re.findall(r"^\s*(?:#+\s*)?Verdict:\s*(.*?)\s*$", text, re.M)
    headers = re.findall(r"^\s*#+\s*Findings:\s*(.*)$", text, re.M)
    return (len(statuses) == 1 and statuses[0] in ("DONE", "DONE_WITH_CONCERNS") and verdicts == ["PASS"]
            and not any(sev == "C" and task_run.origin(text) == "diff" for sev, text in found)
            and (not headers or (len(headers) == 1 and header and header[0] == len(found)
                 and (not header[1] or all(header[1].get(k, 0) == sum(sev == k for sev, _ in found)
                                           for k in ("C", "I", "M"))))))


def record(decision, directory, perspective, provider, report, criterion, *, before=None, blind=False, dedicated=False,
           heads=None):
    """Worker records the report after checking independence and the dispatch's actual inputs."""
    directory, report = Path(directory).resolve(), Path(report).resolve()
    if not report.is_relative_to(directory) or not report.is_file():
        raise PolicyError("persist the returned report inside the run directory before recording evidence")
    if perspective not in PERSPECTIVES or provider not in ("claude", "codex"):
        raise PolicyError("invalid review perspective or provider")
    if not passed(report):
        raise PolicyError(f"{report}: a completed PASS without unresolved critical findings is required")
    text = report.read_text(encoding="utf-8")
    if perspective == "blind" and not (blind and re.search(r"^## Spec satisfied:\s*yes\b", text, re.M | re.I)):
        raise PolicyError("blind evidence requires a separate fresh spec-validator PASS with Spec satisfied: yes")
    observed = coverage(decision, criterion, heads=heads)
    if before is not None and before != observed:
        raise PolicyError("reviewed inputs changed during dispatch; inspect changed inputs and revalidate")
    for previous in (directory / "review-evidence").glob("*.json"):
        rec = json.loads(previous.read_text())
        if rec["report"] == str(report.relative_to(directory)) and rec["perspective"] != perspective and (blind or rec["perspective"] == "blind" or (dedicated and rec.get("dedicated"))):
            raise PolicyError("dedicated and blind perspectives require separate dispatches and reports")
    peer = (provider != decision["caller"] or provider == decision.get("selected_peer")) and bool(
        re.match(rf"^Peer: {provider}\b[^\n]*role reviewer\b", text))
    label = repo_label(decision["code"], decision["hub"])
    rec = dict(repo=label, caller=decision["caller"], code_base=decision["revisions"][decision["code"]], hub_base=decision["revisions"][decision["hub"]],
               coverage=observed, criterion=Path(criterion).name, policy=decision["fingerprint"], gate=decision["gate"],
               perspective=perspective, provider=provider, peer=peer, blind=blind, dedicated=dedicated,
               report=str(report.relative_to(directory)), sha256=hashlib.sha256(report.read_bytes()).hexdigest())
    # One immutable file per observation; concurrent independent perspectives never overwrite one another.
    dest = directory / "review-evidence"
    dest.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=dest, delete=False) as handle:
        json.dump(rec, handle, sort_keys=True)
    Path(handle.name).replace(dest / (digest(rec) + ".json"))
    return rec


def credited(rec, decision):
    """Providers one evidence record discharges. A peer of the other CLI discharges `peer` and its own name; a
    self-peer, recorded while the caller was the only CLI listed, discharges only the generic `peer`."""
    if not rec["peer"]:
        return set()
    if rec["provider"] != decision["caller"]:
        return {"peer", rec["provider"]}
    return {"peer"} if decision.get("selected_peer") == decision["caller"] else set()


def cap_credit(decision, task_text, heads=None):
    """Providers a FAIL-AT-CAP stamp discharges: `at peer cap` stamped the code tip after the push gate's runs were
    spent, and every follow-up id it names appears in the task file, which holds the open findings. Only the peer's
    providers are credited, never a perspective: the caller's own reviews still need their PASS. The stamp lives in
    the checkout's git common dir, so this credit is local to the machine that ran the gate."""
    try:
        code = Path(decision["code"]).resolve()
        sha = revision(code, (heads or {}).get(str(code), "HEAD"))
        common = Path(git(code, "rev-parse", "--git-common-dir").decode().strip())
        note = ((code / common) / "agents" / "peer-reviewed" / sha).read_text(encoding="utf-8")
    except (PolicyError, OSError, UnicodeError, KeyError, TypeError):
        return set()
    m = re.search(r"FAIL-AT-CAP follow-ups: (.+)$", note.strip())
    ids = [i.strip() for i in m[1].split(",") if i.strip()] if m else []
    if not ids or not all(re.search(rf"(?<![\w#/.:-]){re.escape(i)}(?![\w#/:-])", task_text) for i in ids):
        return set()
    return {name for name in decision["providers"] if name != decision["caller"]}


def missing(decision, directory, criterion, *, heads=None):
    perspectives, providers = set(decision["perspectives"]), set(decision["providers"])
    if not perspectives and not providers:
        return []
    directory = Path(directory).resolve()
    current = coverage(decision, criterion, heads=heads)
    for entry in (directory / "review-evidence").glob("*.json"):
        try:
            rec = json.loads(entry.read_text())
            report = (directory / rec["report"]).resolve()
            gate = rec["gate"]
            compatible = gate == decision["gate"] or (gate == "final" and decision["gate"] == "closeout")
            if (not compatible or rec["coverage"] != current or not report.is_relative_to(directory)
                    or rec["sha256"] != hashlib.sha256(report.read_bytes()).hexdigest() or not passed(report)):
                continue
            if gate == decision["gate"] and rec["policy"] != decision["fingerprint"]:
                continue
            if rec["perspective"] == "blind" and not rec.get("blind"):
                continue
            if not decision["separate_native"] or (rec["provider"] == decision["caller"] and rec.get("dedicated")):
                perspectives.discard(rec["perspective"])
            providers -= credited(rec, decision)
        except (ValueError, KeyError, TypeError, OSError):
            continue
    if providers:
        try:
            providers -= cap_credit(decision, Path(criterion).read_text(encoding="utf-8"), heads)
        except (OSError, UnicodeError):
            pass
    return [*sorted(perspectives), *(f"provider:{name}" for name in sorted(providers))]


def configure(parser):
    parser.add_argument("--code-repo", type=Path)
    parser.add_argument("--code-rev", default="HEAD")
    parser.add_argument("--hub-rev", default="HEAD")
    parser.add_argument("--gate", choices=GATES, default="final")
    parser.add_argument("--from", dest="caller", choices=("claude", "codex"), required=True)
    parser.add_argument("--path", action="append", dest="paths")
    parser.add_argument("--record", type=Path, help="directory in which to record successful review evidence")
    parser.add_argument("--evidence", type=Path, help="query outstanding requirements against saved evidence")
    parser.add_argument("--criterion", type=Path)
    parser.add_argument("--perspective", choices=sorted(PERSPECTIVES))
    parser.add_argument("--provider", choices=("claude", "codex"))
    parser.add_argument("--report", type=Path)
    parser.add_argument("--dedicated", action="store_true", help="worker attests a separate native dispatch assigned only this perspective")
    parser.add_argument("--blind", action="store_true", help="worker attests separate fresh, public-input-only spec validation")


def main(args, repo):
    try:
        policy = resolve(args.code_repo or repo, repo, code_rev=args.code_rev, hub_rev=args.hub_rev,
                         gate=args.gate, paths=args.paths, caller=args.caller)
        if args.record:
            runs = [Path(repo).resolve() / folder for folder in ("docs/tasks_manager/_runs", "docs/_plans/_runs")]
            if not any(Path(args.record).resolve().is_relative_to(run) for run in runs):  # symlinks resolved first
                raise PolicyError("--record must be a directory under docs/tasks_manager/_runs/ or docs/_plans/_runs/ of this checkout")
            if not all((args.perspective, args.provider, args.report, args.criterion)):
                raise PolicyError("--record requires --perspective, --provider, --report and --criterion")
            if policy["blockers"]:
                raise PolicyError("; ".join(policy["blockers"]))
            record(policy, args.record, args.perspective, args.provider, args.report, args.criterion, blind=args.blind, dedicated=args.dedicated)
        if args.evidence:
            if not args.criterion:
                raise PolicyError("--evidence requires --criterion")
            policy["missing"] = missing(policy, args.evidence, args.criterion)
        print(json.dumps(policy, indent=2))
        return 3 if policy["blockers"] or policy.get("missing") else 0
    except (PolicyError, OSError, UnicodeError) as exc:
        print(f"at review-policy: {exc}", file=sys.stderr)
        return 2


def archived_records(hub, task_text, head=None):
    """Read portable, compact worker attestations. Original review bodies stay outside the archive bundle."""
    match = re.search(r"^(?:- )?Archive evidence: (docs/tasks_manager/_reports/[A-Z][A-Z0-9]*-[0-9]+-review-evidence.json) ([a-f0-9]{64})$", task_text, re.M)
    if not match:
        return []
    path = (Path(hub) / match[1]).resolve()
    if not path.is_relative_to(Path(hub).resolve()):
        raise PolicyError("archived review evidence points outside the hub")
    data = git(hub, "show", "--end-of-options", f"{head}:{match[1]}") if head else path.read_bytes()
    if hashlib.sha256(data).hexdigest() != match[2]:
        raise PolicyError(f"archived review evidence digest mismatch: {path.name}")
    records = json.loads(data)
    keys = {"criterion", "repo", "blob", "report", "verdict", "gate", "policy", "perspective", "provider", "peer", "coverage"}
    if not isinstance(records, list) or not all(isinstance(rec, dict) and keys <= rec.keys() for rec in records):
        raise PolicyError(f"invalid archived review evidence: {path.name}")
    return records


def archive_missing(hub, task_text, decision, *, heads=None):
    perspectives, providers = set(decision["perspectives"]), set(decision["providers"])
    label = repo_label(decision["code"], hub)
    for rec in archived_records(hub, task_text, (heads or {}).get(str(Path(hub).resolve()))):
        if (rec["repo"] != label or rec.get("caller", decision["caller"]) != decision["caller"]
                or rec["coverage"] != _coverage(decision, rec["criterion"], task_text, heads)):
            continue
        ref = f"Review: {rec['repo']} {rec['blob']} {rec['report']}"
        if (ref not in task_text.splitlines() or rec.get("verdict") != "PASS" or
                not (rec["gate"] == decision["gate"] or (rec["gate"] == "final" and decision["gate"] == "closeout"))):
            continue
        if rec["gate"] == decision["gate"] and rec["policy"] != decision["fingerprint"]:
            continue
        if not decision["separate_native"] or (rec["provider"] == decision["caller"] and rec.get("dedicated")):
            perspectives.discard(rec["perspective"])
        providers -= credited(rec, decision)
    if providers:
        providers -= cap_credit(decision, task_text, heads)
    return [*sorted(perspectives), *(f"provider:{name}" for name in sorted(providers))]
