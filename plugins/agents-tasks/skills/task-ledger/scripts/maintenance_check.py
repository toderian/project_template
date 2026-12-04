"""Observe recorded maintenance checks and rebuild scoped Git packages for explicit closeout."""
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
from maintenance_restore import unique


OID = r"(?:[a-f0-9]{40}|[a-f0-9]{64})"
TASK_FILE = r"docs/tasks_manager/_todos/([A-Z][A-Z0-9]{0,20}-[0-9]{1,12})-[\w.-]{1,120}\.md"
MAX_BLOB = 256 * 1024
MAX_CHECKED_BYTES = 4 * MAX_BLOB
MAX_CHECKED_FILES = 128


def git_bytes(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return subprocess.check_output(["git", "--no-replace-objects", "--no-optional-locks", "-C", root, *args],
                                   stderr=subprocess.DEVNULL, env=env, timeout=5)


def git(root, *args):
    return git_bytes(root, *args).decode().rstrip("\n")


def bounded_blob(root, commit, path, limit=MAX_BLOB):
    entry = git(root, "ls-tree", commit, "--", path)
    if not entry:
        return None
    match = re.fullmatch(r"(100(?:644|755)) blob (" + OID + r")\t" + re.escape(path), entry)
    if not match or int(git(root, "cat-file", "-s", match[2])) > limit:
        raise ValueError("unusable evidence blob")
    return match[1], git_bytes(root, "cat-file", "blob", match[2])


def blob(root, commit, path):
    entry = bounded_blob(root, commit, path)
    return entry[1].decode() if entry else None


def content_entries(root, revision, names):
    """Read the modes and object IDs of exact declared paths without reading their blobs."""
    entries = {}
    for entry in git_bytes(root, "ls-tree", "-z", revision, "--", *names).split(b"\0"):
        if entry:
            header, name = entry.decode().split("\t", 1)
            match = re.fullmatch(r"100644 blob (" + OID + r")", header)
            if not match or name not in names:
                raise ValueError("unusable content entry")
            entries[name] = match[1]
    return entries


def plain_package_inputs(root, names):
    """Prove raw bytes describe Git's package without ever invoking a conversion driver."""
    import maintenance_restore as restore

    if not names:
        return True
    # Match the user's effective config and attributes, including .git/info/attributes. Git's attr
    # pathspec distinguishes an unspecified attribute from a driver literally named "unspecified".
    if restore.git(root, "config", "--default", "false", "--get", "core.autocrlf").lower() not in ("false", "no", "off", "0"):
        return False
    neutral = ":(literal,attr:!filter !text !crlf !eol !ident !working-tree-encoding)"
    listed = restore.git(root, "-c", "core.fsmonitor=false", "ls-files", "-z", "--cached", "--others",
                         "--exclude-standard", "--", *(neutral + name for name in sorted(names)))
    return {entry for entry in listed.split("\0") if entry} == names


def final_status(root, state):
    return verify_final(root, state.path, state.front, rebuild=False)[0]


def verify_final(root, state_path, front, *, rebuild):
    """Explicit closeout may run Git conversions. Passive status reads plain content only."""
    import maintenance_restore as restore
    import review_policy
    import task_lanes
    import task_provider_profile as profile
    import task_run_evidence as evidence
    import task_run_final
    from task_brief import parse_task

    rid = state_path.parent.name
    task_file = front.get("task_file", "")
    match = re.fullmatch(TASK_FILE, task_file)
    base = front.get("code_policy_rev", "")
    start = front.get("base_rev", "")
    restore.require(state_path == root / "docs/tasks_manager/_runs" / rid / "state.md"
                    and front.get("task") == rid and front.get("runtime") == "codex"
                    and match and match[1] == rid and re.fullmatch(OID, base) and
                    re.fullmatch(restore.SHA, start) and base.startswith(start))
    inputs = restore.Inputs(root)
    task = Path(task_file)
    inputs.confirm_task_file(task, rid)
    archived = inputs.names(task.parent.with_name("_todos_archived")) or []
    restore.require(not any(name.startswith(rid + "-") and name.endswith(".md") for name in archived))
    original = blob(root, base, task_file)
    selected = front["maintenance_providers"]
    try:
        restore.require(original and selected in profile.PROFILES and profile.declaration(original) == selected)
    except profile.RunError as exc:
        raise ValueError("invalid provider declaration") from exc
    run = state_path.parent.relative_to(root)
    outcome_path = run / "final-outcome.json"
    rec = inputs.record(outcome_path, optional=True)
    if rec is None:
        return "final pending (Claude review required)", None
    if rec.get("status") in ("blocked", "failed", "exhausted"):
        if rec.get("maintenance_hold") and re.fullmatch(restore.DIGEST, str(rec.get("identity", ""))):
            return f"final {rec['status']} (recorded maintenance hold; see {run}/final-review-peer.md)", None
        return "final " + rec["status"], None
    restore.require(rec.get("status") == "passed" and rec.get("base") == start and rec.get("checks") == []
                    and rec.get("missing") == [] and all(isinstance(rec.get(k), str) and
                    re.fullmatch(restore.DIGEST, rec[k]) for k in ("policy", "criteria", "identity")))
    # Pin all Git reads to one HEAD. The verdict predates its bookkeeping commit.
    history = git(root, "rev-list", "--first-parent", "--max-count=64", "HEAD").splitlines()
    restore.require(isinstance(rec.get("head"), str))
    head = history[0]
    committed = blob(root, head, str(outcome_path))
    restore.require(committed and json.loads(committed, object_pairs_hook=unique) == rec)
    committed_task = blob(root, head, task_file)
    working_task = inputs.read(task, plain=True).decode()
    # Bound whitespace runs before applying the driver's multiline task/fence expressions.
    restore.require(committed_task and all(t.count("\n") <= 4096 and not re.search(r"\s{257}", t)
                                           for t in (original, committed_task, working_task)))
    restore.require(review_policy._criterion_text(original) == review_policy._criterion_text(committed_task)
                    == review_policy._criterion_text(working_task))
    report = "final-review-peer.md"
    restore.require(isinstance(rec.get("reports"), dict) and list(rec["reports"]) == [report])
    recorded = restore.final_review(inputs, run, history, base, committed_task.splitlines(), record=rec, packaged=True)
    restore.require(recorded.get("recorded_status") == "passed" and recorded["recorded_base"] == base)
    reviewed = recorded["recorded_head"]

    parsed = parse_task(rid, task, lines=original.splitlines())
    restore.require(parsed.meta.get("Task ID") == rid and 0 < len(parsed.phases) <= MAX_CHECKED_FILES)
    names = set()
    for n in range(1, len(parsed.phases) + 1):
        paths = task_lanes.fence(parsed, n)
        restore.require(paths and all(len(p) <= 255 and profile.eligible_name(selected.startswith("documentation"), p)
                                      for p in paths))
        names.update(paths)
        restore.require(len(names) <= MAX_CHECKED_FILES)
    policy_path = {review_policy.POLICY}
    restore.require(content_entries(root, base, policy_path) == content_entries(root, head, policy_path))
    old = content_entries(root, base, names)
    current = content_entries(root, head, names)
    reviewed_files = content_entries(root, reviewed, names)
    tree = None
    if rebuild:
        # Validate the worktree operands before asking Git to apply repository conversions.
        for name in sorted(names):
            try:
                raw = inputs.read(Path(name), plain=True)
            except FileNotFoundError:
                continue
            restore.require(profile.eligible_content(selected.startswith("documentation"), "100644", raw))
        tree = task_run_final.maintenance_tree(root, head, sorted(names))
    check_index = names | {task_file}
    present = set()
    changed = current != reviewed_files
    items = []
    algo = "sha1" if len(head) == 40 else "sha256"
    for name in sorted(names):
        if tree:
            entry = bounded_blob(root, tree, name)
            restore.require(not entry or profile.eligible_content(selected.startswith("documentation"), *entry))
            data = entry[1] if entry else None
        else:
            try:
                data = inputs.read(Path(name), plain=True)
            except FileNotFoundError:
                data = None
        obj = None
        if data is not None:
            present.add(name)
            obj = hashlib.new(algo, f"blob {len(data)}\0".encode() + data).hexdigest()
        if obj != current.get(name):
            changed = True
            restore.require(current.get(name) == reviewed_files.get(name))
            if data is not None:
                # A previously approved working file may since have been staged. Only exempt
                # a plain stage-zero blob with those exact bytes from the HEAD/index check.
                entry = git(root, "-c", "core.fsmonitor=false", "ls-files", "--stage", "--", name,
                            f":(exclude,glob){name}/**")
                if entry == f"100644 {obj} 0\t{name}":
                    restore.require(int(git(root, "cat-file", "-s", obj)) == len(data)
                                    and git_bytes(root, "cat-file", "blob", obj) == data)
                    check_index.remove(name)
        if obj != old.get(name):
            items.append((name, "absent", "") if obj is None else (name, "100644", hashlib.sha256(data).hexdigest()))
    if not rebuild and not plain_package_inputs(root, present):
        return "final unknown", None
    # The private index starts at HEAD. Refuse a different staged fallback .gitattributes.
    check_index.update((parent / ".gitattributes").as_posix() for name in present for parent in Path(name).parents)
    git(root, "-c", "core.fsmonitor=false", "diff-index", "--cached", "--quiet", "--no-ext-diff",
        "--no-textconv", "--no-renames", "--ignore-submodules=none", head, "--", *sorted(check_index))
    coverage = review_policy.coverage_digest([("code", ".", base, items)], task.name, working_task)
    criteria = evidence.criteria_digest(parse_task(rid, task, lines=working_task.splitlines()))
    identity = task_run_final.identity(coverage, criteria, rec["policy"], [], ["peer"], "codex", "claude", None,
                                       packaged=True)
    restore.require(criteria == rec["criteria"] and head == git(root, "rev-parse", "--verify", "HEAD"))
    if identity != rec["identity"] or coverage != rec.get("package_coverage"):
        return ("final pending (reviewed inputs changed)" if changed else "final unknown"), None
    if tree:
        # A scoped private index omits other live edits. Never close over an unreviewed
        # product change merely because it was left outside that index.
        bookkeeping = {task_file, f"docs/tasks_manager/_reports/{rid}-review-evidence.json"}
        # Porcelain reports the index and worktree separately, including a staged edit
        # whose worktree bytes have already been restored to HEAD. Disabling renames
        # gives one NUL-delimited entry per path on either side of a move.
        status = review_policy.git(root, "--no-optional-locks", "-c", "core.fsmonitor=false", "status",
                                   "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all",
                                   "--ignore-submodules=none")
        for entry in status.split(b"\0")[:-1]:
            path = os.fsdecode(entry[3:])
            if path not in names and path not in bookkeeping and not path.startswith(str(run) + "/"):
                raise ValueError(f"changes outside declared maintenance files: {path}")
        return "", (tree, rec["policy"], coverage)
    return "", None


def scope(root, commit, args, task, common):
    text = blob(root, commit, args.task_file)
    if text is None:
        raise ValueError("missing maintenance declaration")
    metadata = {}
    fields = {key.lower(): key for key in ("Task ID", "Maintenance scope", "Repos")}
    for line in text.splitlines():
        if line.startswith("## "):
            break
        if line.startswith("|"):
            cells = mdtables.split_table_row(line)
            key = fields.get(cells[0].lower()) if cells else None
            if key:
                if len(cells) != 2 or cells[0] != key or key in metadata:
                    raise ValueError("ambiguous maintenance declaration")
                metadata[key] = cells[1]
    repo_name = common.parent.name if common.name == ".git" else root.name
    if (metadata.get("Task ID") != task or metadata.get("Maintenance scope") not in ("translation", "documentation")
            or metadata.get("Repos", ".") not in (".", repo_name)):
        raise ValueError("requires one declared local translation or documentation task")
    return declared_checks(text, metadata["Maintenance scope"], args, task)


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


def declared_checks(text, name, args, task):
    from task_brief import parse_task
    # at supplies its installed core library when dispatching the task script.
    lib = str(os.environ.get("AT_CORE_LIB", Path(__file__).resolve().parents[4] / "agents-core" / "lib"))
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import task_lanes
    import task_provider_profile as profile

    try:
        providers = profile.declaration(text)
    except profile.RunError as exc:
        raise ValueError("ambiguous maintenance provider") from exc
    if providers is None:
        return name, ()
    if providers != name + " codex/claude" or text.count("\n") > 4096 or re.search(r"\s{257}", text):
        raise ValueError("unusable maintenance declaration")
    parsed = parse_task(task, Path(args.task_file), lines=text.splitlines())
    paths = task_lanes.fence(parsed, args.phase) if args.phase <= len(parsed.phases) else None
    if (not paths or len(paths) > MAX_CHECKED_FILES
            or not all(profile.eligible_name(name == "documentation", path) for path in paths)):
        raise ValueError("invalid declared maintenance files")
    return name, tuple(sorted(set(paths)))


def verify_checks(root, commit, gate, message, phase_tree, declaration):
    import task_provider_profile as profile

    name, paths = declaration
    trailer = "Maintenance-check-tree-v1: "
    if not paths and "check_proof" not in gate and not any(line.startswith(trailer) for line in message.splitlines()):
        return verify_legacy_check(root, commit, gate)
    expected = "profile-content-v1" if paths else "staged-tree-v1"
    if gate.get("check_proof") != expected or message.splitlines()[-1:] != [trailer + phase_tree]:
        raise ValueError("unverified staged check record")
    if paths:
        doc = name == "documentation"
        kind = "documentation-guide-v1" if doc else "translation-catalog-v1"
        if gate["checks"] != [f"{kind} {path}" for path in paths]:
            raise ValueError("checks differ from declared phase files")
        remaining = MAX_CHECKED_BYTES
        for path in paths:
            entry = bounded_blob(root, gate["reviewed_tree"], path, min(remaining, MAX_BLOB))
            if not entry or not profile.eligible_content(doc, *entry):
                raise ValueError("invalid reviewed maintenance content")
            remaining -= len(entry[1])
        return kind


def verify_legacy_check(root, commit, gate):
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


def observe(root, args, task, common, commit, base_scope):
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
    if not re.match(rf"[a-z]+: {re.escape(task)} phase {args.phase} — ", subject):
        raise ValueError("unrecognized phase commit")
    message = git(root, "show", "-s", "--format=%b", "--no-show-signature", commit)
    expected = f"\nWhy:\n- {args.task_file}\n\nChecks:\n- {', '.join(checks)}: pass\n- reviews: "
    if expected not in message:
        raise ValueError("phase commit does not confirm the requested checks")
    phase_tree = git(root, "rev-parse", "--verify", commit + "^{tree}")
    for revision in (gate["reviewed_tree"], commit):
        if scope(root, revision, args, task, common) != base_scope:
            raise ValueError("maintenance declaration changed")
    kind = verify_checks(root, commit, gate, message, phase_tree, base_scope)
    verified_tree(root, args, task, commit, gate["reviewed_tree"])
    # The receipt is identified by its immutable blob, even after the branch moves.
    oid = git(root, "rev-parse", "--verify", f"{commit}:{path}")
    return dict(task=task, phase=args.phase, gate=args.gate, base=args.base, repository=str(common), task_file=args.task_file,
                source_commit=commit, source_path=path, receipt_blob=oid, checked_tree=gate["reviewed_tree"],
                phase_tree=phase_tree, checks_passed=len(checks), **({"check_kind": kind} if kind else {}))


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
        base_scope = scope(root, args.base, args, task, common)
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
                    record = observe(root, args, task, common, previous["source_commit"], base_scope)
                    if record and "phase_tree" not in previous and "checked_tree" not in previous:
                        previous.update(phase_tree=record["phase_tree"], checked_tree=record["checked_tree"])
                    if record != previous:
                        raise ValueError("observation differs from committed evidence")
                    disposition, record = "already_observed", previous
                    break
                head = git(root, "rev-parse", "--verify", "HEAD^{commit}")
                record = observe(root, args, task, common, head, base_scope)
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
