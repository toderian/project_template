"""Restrict provider calls for an explicitly selected scripted translation or documentation task."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

import peer
import review_policy
import task_lanes
import task_objective
from task_run import RunError, State


FIELD = "Maintenance providers"
PROFILES = {"translation codex/claude", "documentation codex/claude"}


def declaration(text):
    rows = []
    for line in text.splitlines():
        if line.startswith("## "):
            break
        if line.startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if cells[0].lower() == FIELD.lower() and cells[0] != FIELD:
                raise RunError(f"use the exact {FIELD} task field")
            if cells[0] == FIELD:
                rows.append(cells[1] if len(cells) == 2 else "")
    if rows and (len(rows) != 1 or rows[0] not in PROFILES):
        raise RunError(f"invalid or ambiguous {FIELD} task declaration")
    return rows[0] if rows else None


# These are opt-in content conventions. Other layouts keep their existing provider policy.
GUIDE = re.compile(r"docs/(?:guides|tutorials)/([a-z][a-z0-9]*(?:-[a-z0-9]+)*)\.md")
CONTROL_WORDS = {"agent", "agents", "claude", "codex", "instruction", "instructions", "skill", "skills",
                 "plugin", "plugins", "policy", "policies", "manifest", "config", "configuration", "rules"}
CATALOG = re.compile(r"(?:locales|l10n|i18n)/[a-z]{2}(?:-[A-Z][a-z]{3})?(?:-(?:[A-Z]{2}|[0-9]{3}))?\.json")


def eligible_name(doc, name):
    if doc:
        match = GUIDE.fullmatch(name)
        return bool(match and not CONTROL_WORDS.intersection(match[1].split("-")))
    return bool(CATALOG.fullmatch(name))


def eligible_file(r, profile, name, revisions):
    """Check both the path convention and the contents/modes in each bound tree."""
    doc = profile.startswith("documentation")
    if not eligible_name(doc, name):
        return False
    path = r.repo / name
    if path.resolve() != path or (path.exists() and
            (not path.is_file() or path.stat().st_mode & 0o111 or path.stat().st_nlink != 1)):
        return False
    for rev in revisions:
        mode, data = review_policy.file_content(r.repo, name, rev)
        if mode == "absent":
            continue
        if not eligible_content(doc, mode, data):
            return False
    return True


def eligible_content(doc, mode, data):
    if mode != "100644" or not data:
        return False
    try:
        text = data.decode("utf-8")
        if any(ord(c) < 32 and c not in "\n\r\t" for c in text):
            return False
        if doc:
            if not re.match(r"^# [^\r\n]+\r?\n", text) or re.search(
                    r"(?im)<(?:[!/?]|[a-z][a-z0-9-]*[\s>])|\{[{%]|^\s*(?:#!|---\s*$|%\{|:::[a-z]|"
                    r"[{\[]|[a-z_][a-z0-9_.-]*\s*[=:]\s*|(?:def|import|from|function|export)\s+)", text):
                return False
        else:
            catalog = json.loads(text)
            if (not isinstance(catalog, dict) or not catalog or
                    not all(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_.-]*", k) and isinstance(v, str)
                            for k, v in catalog.items()) or
                    {"scripts", "dependencies", "devDependencies", "version", "extends"} & catalog.keys()):
                return False
    except (ValueError, RecursionError):
        return False
    return True


def declared_files(r, phase=None):
    phases = (phase,) if phase is not None else range(1, len(r.task.phases) + 1)
    return {path for n in phases for path in task_lanes.fence(r.task, n)}


def check_reviewed_content(r, tree, phase=None):
    """Check the blobs in the actual reviewed tree, including any Git clean conversion."""
    doc = r.provider_profile.startswith("documentation")
    kind = "documentation-guide-v1" if doc else "translation-catalog-v1"
    passed = []
    if not tree:
        raise RunError("missing reviewed maintenance tree")
    for path in sorted(declared_files(r, phase)):
        mode, data = review_policy.file_content(r.repo, path, tree)
        if mode == "absent":
            continue
        if not eligible_content(doc, mode, data):
            raise RunError(f"{kind} failed on reviewed tree {tree}: {path}")
        passed.append(f"{kind} {path}")
    return passed


def bind(r, front, existing):
    """Check all three views before choosing the existing native transport or writing run state."""
    base = front.get("code_policy_rev") or front.get("base_rev") or "HEAD"
    def at(rev):
        proc = r.git("show", "--end-of-options", f"{rev}:{r.task_rel}")
        return proc.stdout if not proc.returncode else ""
    working = r.task.path.read_text(encoding="utf-8")
    head_text = at("HEAD")
    base_text = at(base) if base != "HEAD" else head_text
    values = [declaration(text) for text in (working, head_text, base_text)]
    saved = front.get("maintenance_providers")
    if not any(values) and not saved:
        return None
    profile = values[0]
    if not profile or len(set(values)) != 1 or (existing and saved != profile):
        raise RunError("maintenance provider declaration changed or run lacks its original binding")
    if existing and (front.get("runtime") != "codex" or front.get("implementer", "codex") != "codex"):
        raise RunError("recorded runtime or implementer conflicts with maintenance providers")
    if existing:
        if not front.get("code_policy_rev") or not front.get("base_rev"):
            raise RunError("maintenance provider binding is missing its original revision")
        if review_policy.revision(r.repo, front["base_rev"]) != front["code_policy_rev"]:
            raise RunError("maintenance provider binding has inconsistent baseline revisions")
    if len({review_policy._criterion_text(t) for t in (working, head_text, base_text)}) != 1:
        raise RunError("maintenance task scope changed since its provider binding")
    if len(r.args.task_ids) != 1 or r.args.lanes != 1 or not r.args.final_review or r.args.driver_cmd:
        raise RunError("maintenance providers require one serial task, named provider CLIs and its final review")
    if r.args.check:
        raise RunError("maintenance providers cannot run custom --check commands")
    for n in range(1, len(r.task.phases) + 1):
        files = task_lanes.fence(r.task, n)
        if not files or not all(eligible_file(r, profile, name, dict.fromkeys((None, "HEAD", base))) for name in files):
            raise RunError(f"phase {n} needs explicit {profile.split()[0]} Files: entries for this provider profile")
    if not shutil.which("codex"):
        raise RunError("maintenance providers require codex on PATH")
    return profile


def ledger_paths(r):
    tm = r.runs.parent.parent
    paths = [tm / "_active.md", tm / "_done.md", r.repo / "docs/areas/_overview.md"]
    area = r.task.meta.get("Area", "")
    if re.fullmatch(r"[a-z][a-z0-9-]*", area):
        paths.append(r.repo / "docs/areas" / (area + ".md"))
    return paths


def ledger_digest(path):
    if path.resolve() != path or not path.is_file() or path.stat().st_mode & 0o111 or path.stat().st_nlink != 1:
        raise RunError(f"maintenance output must be a regular content file: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sync_ledgers(r, gate, checkpoint):
    """Record only exact files changed by the driver's ledger generator from a clean input."""
    paths = {p.relative_to(r.repo).as_posix(): p for p in r.ledger_outputs}
    if set(review_policy.changed_paths(r.repo, "HEAD")).intersection(paths):
        raise RunError("maintenance ledger changed before the driver could regenerate it")
    r.sync_ledgers()
    changed = review_policy.changed_paths(r.repo, "HEAD")
    gate["generated_ledgers"] = {name: ledger_digest(paths[name]) for name in changed if name in paths}
    r.write_record(checkpoint, gate)


def verified_ledgers(r, changed):
    paths = {p.relative_to(r.repo).as_posix(): p for p in r.ledger_outputs}
    needed = paths.keys() & set(changed)
    if not needed:
        return set()
    # Read the producer receipt from the committed phase, never from a writable checkpoint.
    produced = {}
    for row in State(r.runs / "state.md").rows:
        n, status, commit = row[0], row[1], row[7]
        if status != "committed" or not re.fullmatch(r"[0-9a-f]{7,40}", commit):
            continue
        proc = r.git("show", "--end-of-options", f"{commit}:{r.runs_rel}/phase-{n}/gate.json")
        if not proc.returncode:
            produced.update(json.loads(proc.stdout).get("generated_ledgers", {}))
    return {name for name in needed if produced.get(name) == ledger_digest(paths[name])}


class RunOutputs:
    """Bind the driver's actual writes to this checkout, task and original revision across restarts."""

    def __init__(self, r, base):
        self.r = r
        git_dir = Path(review_policy.git(r.repo, "rev-parse", "--absolute-git-dir").decode().strip())
        self.receipt = git_dir / "at-maintenance-outputs" / r.task.taskid / (base + ".json")
        self.receipt.parent.mkdir(parents=True, exist_ok=True)
        self.files = task_objective.read_json(self.receipt, {})
        if not isinstance(self.files, dict) or any(
                not name.startswith(r.runs_rel + "/") or ".." in Path(name).parts or
                not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)
                for name, digest in self.files.items()):
            raise RunError("invalid checkout-local maintenance output receipt")
        self.verify()

    def record(self, path):
        # Only the producer calls this, with the exact path it wrote (including gate/round).
        path.relative_to(self.r.runs)  # Only run-directory producers may extend this receipt.
        self.files[path.relative_to(self.r.repo).as_posix()] = ledger_digest(path)
        task_objective.write_json(self.receipt, self.files)

    def commit_paths(self):
        # Some producer outputs (e.g. diff.patch) are intentionally gitignored.
        listed = self.r.git("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", self.r.runs_rel)
        if listed.returncode:
            raise RunError("cannot enumerate maintenance run outputs for commit")
        return sorted(self.files.keys() & set(listed.stdout.split("\0")))

    def verify_staged(self):
        repo = self.r.repo
        tree = review_policy.git(repo, "write-tree").decode().strip()
        names = review_policy.git(repo, "diff", "--no-renames", "--name-only", "-z", "HEAD", tree, "--", self.r.runs_rel)
        for raw in names.split(b"\0"):
            if raw:
                name = os.fsdecode(raw)
                mode, data = review_policy.file_content(repo, name, tree)
                if mode != "100644" or self.files.get(name) != hashlib.sha256(data).hexdigest():
                    raise RunError(f"staged maintenance output differs from producer receipt: {name}")

    def verify_file(self, path):
        name = path.relative_to(self.r.repo).as_posix()
        if path.is_symlink() or not path.is_file() or self.files.get(name) != ledger_digest(path):
            raise RunError(f"maintenance changes outside declared files: {name}")

    def verify(self):
        r = self.r
        if not r.lock.is_file() or r.lock.read_text() != r.lock_token:
            raise RunError("maintenance run lock changed")
        paths = {p for p in r.runs.rglob("*") if p.is_symlink() or not p.is_dir()} - {r.lock}
        paths.update(r.repo / name for name in self.files)
        for path in sorted(paths):
            self.verify_file(path)
        if r.git("diff", "--cached", "--quiet", "--", r.runs_rel).returncode:
            raise RunError("maintenance run outputs independently staged; reconcile before dispatch or commit")


def check_scope(r, phase, fresh_ledgers=None):
    r.run_outputs.verify()
    all_files = declared_files(r)
    # Earlier committed phases can change other declared files; the active phase cannot.
    dirty = set(review_policy.changed_paths(r.repo, "HEAD"))
    changed = dirty | set(review_policy.changed_paths(r.repo, r.provider_base))
    bookkeeping = {r.task_rel, *(p.relative_to(r.repo).as_posix() for p in r.objective_paths())}
    generated = verified_ledgers(r, changed)
    for name in sorted(changed):
        path = r.repo / name
        if name in bookkeeping or name in r.run_outputs.files or path == r.lock:
            if path.resolve() == path and (not path.exists() or
                    (path.is_file() and not path.stat().st_mode & 0o111)):
                continue
        elif fresh_ledgers and name in fresh_ledgers and ledger_digest(path) == fresh_ledgers[name]:
            continue
        elif name in generated and name not in dirty:
            continue
        elif name in all_files and (not phase or name not in dirty or name in task_lanes.fence(r.task, phase)):
            continue
        raise RunError(f"maintenance changes outside declared files: {name}")


def writer_bookkeeping(r, phase):
    """The worker may update its report. All other control files belong to the driver."""
    ignored = {r.harness.log}
    if phase:
        ignored.add(r.runs / f"phase-{phase}" / "report.md")
    paths = [r.task.path, *r.objective_paths(), *r.runs.rglob("*")]
    return {path: ledger_digest(path) for path in paths if path not in ignored and
            (path.is_symlink() or path.exists() and not path.is_dir())}


def check_dispatch(r, role, stage, phase, writable, peer_cli):
    front = r.tb.state_front(r.runs / "state.md")
    if (front.get("code_policy_rev") != r.provider_base or bind(r, front, True) != r.provider_profile
            or front.get("task") != r.task.taskid or front.get("task_file") != r.task_rel):
        raise RunError("maintenance provider binding changed during dispatch")
    if review_policy.policy_blob(r.repo, r.provider_base) != review_policy.policy_blob(r.repo, "HEAD"):
        raise RunError("review policy changed since the maintenance provider binding")
    check_scope(r, phase)
    provider = r.harness.name
    if peer_cli:
        selected, why = peer.pick(r.repo, r.harness.name)
        if not selected or selected[0] != peer_cli or r.harness.name != "codex":
            raise RunError(f"maintenance peer selection changed: {why or 'incompatible provider'}")
        provider = selected[0]
    if phase > 0:
        valid = ((role == "implementer" and writable and not stage) or
                 (role == "reviewer" and not writable and stage in ("both", "spec", "quality")) or
                 (role == "security-auditor" and not writable and stage == "security"))
        expected = "codex"
    elif stage == "final-fix":
        valid, expected = role == "implementer" and writable, "codex"
    else:
        valid = role == "reviewer" and not writable and stage == "final-peer" and peer_cli == "claude"
        expected = "claude"
    if not valid or provider != expected:
        raise RunError(f"maintenance providers block {provider} for {role}, phase {phase}, stage {stage or 'implementation'}")
