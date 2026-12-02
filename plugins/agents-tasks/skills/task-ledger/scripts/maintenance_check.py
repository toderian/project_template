"""Observe the checks a scripted maintenance phase recorded in Git. All Git operations are local reads."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import time

import mdtables


OID = r"(?:[a-f0-9]{40}|[a-f0-9]{64})"
TASK_FILE = r"docs/tasks_manager/_todos/([A-Z][A-Z0-9]{0,20}-[0-9]{1,12})-[\w.-]{1,120}\.md"
MAX_BLOB = 256 * 1024


def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return subprocess.check_output(["git", "--no-replace-objects", "--no-optional-locks", "-C", root, *args],
                                   stderr=subprocess.DEVNULL, env=env, timeout=5).decode().rstrip("\n")


def blob(root, commit, path):
    entry = git(root, "ls-tree", commit, "--", path)
    if not entry:
        return None
    match = re.fullmatch(r"100(?:644|755) blob (" + OID + r")\t" + re.escape(path), entry)
    if not match or int(git(root, "cat-file", "-s", match[1])) > MAX_BLOB:
        raise ValueError("unusable evidence blob")
    return git(root, "cat-file", "blob", match[1])


def scope(root, commit, path, task, common):
    text = blob(root, commit, path)
    if text is None:
        raise ValueError("missing maintenance declaration")
    metadata = {}
    for line in text.splitlines():
        if line.startswith("## "):
            break
        if line.startswith("|"):
            cells = mdtables.split_table_row(line)
            if cells and cells[0] in ("Task ID", "Maintenance scope", "Repos"):
                if len(cells) != 2 or cells[0] in metadata:
                    raise ValueError("ambiguous maintenance declaration")
                metadata[cells[0]] = cells[1]
    repo_name = common.parent.name if common.name == ".git" else root.name
    if (metadata.get("Task ID") != task or metadata.get("Maintenance scope") not in ("translation", "documentation")
            or metadata.get("Repos", ".") not in (".", repo_name)):
        raise ValueError("requires one declared local translation or documentation task")
    return metadata["Maintenance scope"]


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("ambiguous receipt")
        result[key] = value
    return result


def verified_tree(root, args, task, commit, tree):
    if git(root, "cat-file", "-t", tree) != "tree":
        raise ValueError("reviewed tree missing")
    # Match the scripted driver’s accepted-phase recovery comparison.
    manager = "docs/tasks_manager"
    objectives = f"{manager}/_objectives"
    owner = task
    pointer = blob(root, args.base, f"{objectives}/{task}.json")
    if pointer is not None:
        objective = json.loads(pointer, object_pairs_hook=unique)
        if not isinstance(objective, dict):
            raise ValueError("invalid objective")
        owner = objective.get("objective", task)
        if not isinstance(owner, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", owner):
            raise ValueError("invalid objective")
    bookkeeping = (f"{manager}/_runs/{task}", args.task_file, f"{manager}/_reports", f"{objectives}/{owner}.json",
                   f"{manager}/_active.md", f"{manager}/_done.md", "docs/areas")
    git(root, "diff-tree", "--quiet", "-r", "--no-ext-diff", "--no-textconv", "--no-renames",
        "--ignore-submodules=none", tree, commit, "--", ".", *(f":(exclude){path}" for path in bookkeeping))


def verify_check_proof(root, commit, gate, message, phase_tree):
    trailer = "Maintenance-check-tree-v1: "
    if "check_proof" in gate or any(line.startswith(trailer) for line in message.splitlines()):
        if gate.get("check_proof") != "staged-tree-v1" or message.splitlines()[-1:] != [trailer + phase_tree]:
            raise ValueError("unverified staged check record")
        return

    # Legacy messages joined commands with ', ' and gave no independent final tree identity.
    # Recognize one literal file operand only. Shell syntax or multiple commands need a typed record.
    checks = gate["checks"]
    match = (len(checks) == 1 and
             re.fullmatch(r"grep -qx [\w][\w.-]* ([A-Za-z0-9_][A-Za-z0-9_./-]*)", checks[0]))
    if not match:
        raise ValueError("unverifiable legacy check")
    path = match[1]
    if (any(part in ("", ".", "..", ".git") for part in path.split("/"))
            or path.startswith("docs/tasks_manager/")):
        raise ValueError("unverifiable legacy check input")
    reviewed = git(root, "ls-tree", gate["reviewed_tree"], "--", path)
    if (not re.fullmatch(r"100(?:644|755) blob " + OID + r"\t" + re.escape(path), reviewed)
            or git(root, "ls-tree", commit, "--", path) != reviewed):
        raise ValueError("legacy check input changed")


def observe(root, args, task, common, commit):
    path = f"docs/tasks_manager/_runs/{task}/phase-{args.phase}/gate.json"
    raw = blob(root, commit, path)
    if raw is None:
        return None
    gate = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(gate, dict) or gate.get("id") != args.gate:
        return None
    if gate.get("status") != "accepted":
        if "status" not in gate:
            return None
        raise ValueError("unrecognized gate status")
    checks = gate.get("checks")
    base = gate.get("base")
    if (not isinstance(base, str) or not re.fullmatch(r"[a-f0-9]{4,64}", base)
            or not args.base.startswith(base) or git(root, "rev-parse", "--verify", base + "^{commit}") != args.base
            or not re.fullmatch(OID, gate.get("reviewed_tree", "")) or not isinstance(checks, list)
            or not checks or not all(isinstance(check, str) and check.strip() for check in checks)):
        raise ValueError("unverified check result")
    if git(root, "show", "-s", "--format=%P", "--no-show-signature", commit) != args.base:
        # A later driver checkpoint records the original phase commit in the ledger.
        state = blob(root, commit, f"docs/tasks_manager/_runs/{task}/state.md")
        rows = [mdtables.split_table_row(line) for line in (state or "").splitlines() if line.startswith("|")]
        rows = [row for row in rows if row and row[0] == str(args.phase)]
        if (len(rows) != 1 or len(rows[0]) != 9 or rows[0][1] != "committed"
                or not re.fullmatch(r"[a-f0-9]{4,64}", rows[0][7])):
            raise ValueError("missing phase commit")
        head = commit
        commit = git(root, "rev-parse", "--verify", rows[0][7] + "^{commit}")
        git(root, "merge-base", "--is-ancestor", commit, head)
        if (git(root, "show", "-s", "--format=%P", "--no-show-signature", commit) != args.base
                or git(root, "rev-parse", f"{commit}:{path}") != git(root, "rev-parse", f"{head}:{path}")):
            raise ValueError("gate changed after phase commit")
    subject = git(root, "show", "-s", "--format=%s", "--no-show-signature", commit)
    if not subject.startswith(f"feat: {task} phase {args.phase} — "):
        raise ValueError("unrecognized phase commit")
    message = git(root, "show", "-s", "--format=%b", "--no-show-signature", commit)
    expected = f"\nWhy:\n- {args.task_file}\n\nChecks:\n- {', '.join(checks)}: pass\n- reviews: "
    if expected not in message:
        raise ValueError("phase commit does not confirm the requested checks")
    phase_tree = git(root, "rev-parse", "--verify", commit + "^{tree}")
    verify_check_proof(root, commit, gate, message, phase_tree)
    verified_tree(root, args, task, commit, gate["reviewed_tree"])
    scope(root, commit, args.task_file, task, common)
    # The receipt is identified by its immutable blob, even after the branch moves.
    oid = git(root, "rev-parse", "--verify", f"{commit}:{path}")
    return dict(task=task, phase=args.phase, gate=args.gate, base=args.base, repository=str(common), task_file=args.task_file,
                source_commit=commit, source_path=path, receipt_blob=oid, checked_tree=gate["reviewed_tree"],
                phase_tree=phase_tree, checks_passed=len(checks))


@contextmanager
def receipt_directory(path, create):
    """Pin each directory before using it as a parent for further operations."""
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open("/", flags)
    try:
        for index, name in enumerate(path.parts[1:], 1):
            try:
                child = os.open(name, flags, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    yield None
                    return
                try:
                    os.mkdir(name, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
                child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            if index >= len(path.parts) - 2:
                if info.st_uid != os.geteuid() or info.st_mode & 0o022:
                    raise ValueError("unsafe receipt directory")
            elif info.st_uid not in (0, os.geteuid()) or (info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX):
                raise ValueError("unsafe state ancestor")
        yield fd
    finally:
        os.close(fd)


def publish(directory, key, record):
    encoded = json.dumps(record).encode()
    if len(encoded) > 8192:
        raise ValueError("observation too large")
    name = ".pending-" + secrets.token_hex(16)
    fd = os.open(name, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(name, key, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
        except FileExistsError:
            return False
        os.fsync(directory)
        return True
    finally:
        os.unlink(name, dir_fd=directory)


def read_receipt(directory, key):
    try:
        fd = os.open(key, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > 8192:
            raise ValueError("unusable observation")
        record = json.loads(stream.read(8193), object_pairs_hook=unique)
        if (not isinstance(record, dict) or type(record.get("phase")) is not int
                or type(record.get("checks_passed")) is not int):
            raise ValueError("unusable observation")
        return record


def cmd_wait(args, root):
    match = re.fullmatch(TASK_FILE, args.task_file, flags=re.ASCII)
    if not (match and re.fullmatch(OID, args.base) and re.fullmatch(r"[a-f0-9]{32}", args.gate)
            and 1 <= args.phase <= 10000 and 0 <= args.timeout <= 3600):
        print("invalid task file, phase, gate, base or timeout", file=sys.stderr)
        return 2
    task = match[1]
    try:
        common = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve(strict=True)
        scope(root, args.base, args.task_file, task, common)
        key = hashlib.sha256(json.dumps([str(common), args.task_file, args.phase, args.gate, args.base]).encode()).hexdigest()
        state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
        directory = state / "agents-template/check-observations"
        if (state.anchor != "/" or ".." in state.parts or directory.is_relative_to(root)
                or directory.is_relative_to(common) or (common.name == ".git" and directory.is_relative_to(common.parent))):
            raise ValueError("observation storage must be outside the checkout")
        deadline = time.monotonic() + args.timeout
        while True:
            try:
                with receipt_directory(directory, create=False) as fd:
                    previous = read_receipt(fd, key) if fd is not None else None
                if previous is not None:
                    if not re.fullmatch(OID, previous.get("source_commit", "")):
                        raise ValueError("unusable observation")
                    record = observe(root, args, task, common, previous["source_commit"])
                    if record and "phase_tree" not in previous and "checked_tree" not in previous:
                        previous.update(phase_tree=record["phase_tree"], checked_tree=record["checked_tree"])
                    if record != previous:
                        raise ValueError("observation differs from committed evidence")
                    disposition, record = "already_observed", previous
                    break
                head = git(root, "rev-parse", "--verify", "HEAD^{commit}")
                record = observe(root, args, task, common, head)
            except (ValueError, TypeError, RecursionError, subprocess.SubprocessError):
                record = None  # The next poll may find valid committed or cached evidence.
            if record:
                with receipt_directory(directory, create=True) as fd:
                    if not publish(fd, key, record):
                        continue
                disposition = "new_observation"
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                print(json.dumps({"task": task, "gate": args.gate, "status": "unknown", "reason": "no_committed_result"}))
                return 1
            time.sleep(min(55, remaining))
        print(json.dumps(dict(record, status=disposition), sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, RecursionError, subprocess.SubprocessError):
        print(json.dumps({"task": task, "gate": args.gate, "status": "unknown"}))
        return 1
