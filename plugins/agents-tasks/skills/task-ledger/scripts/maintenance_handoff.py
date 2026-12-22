"""Local as-of observations for up to six explicitly selected maintenance checkpoints."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys

from maintenance_check import receipt_directory
import maintenance_restore as restore

MAX_RECEIPT = 48 * 1024
MAX_SOURCES = 160
FORMAT = 1


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


class Sources(restore.Inputs):
    """Save only relative source addresses. Hash file bytes, directory names and missing inputs."""
    def __init__(self, root):
        super().__init__(root)
        self.witness = {}

    def remember(self, method, path, value):
        key = (method, str(path))
        digest = hashlib.sha256(value).hexdigest() if value is not None else None
        if key in self.witness and self.witness[key] != digest:
            raise ValueError("changed input")
        self.witness[key] = digest
        restore.require(len(self.witness) <= MAX_SOURCES)

    def read(self, path):
        try:
            raw = super().read(path)
        except FileNotFoundError:
            self.remember("read", path, None)
            raise
        self.remember("read", path, raw)
        return raw

    def names(self, path):
        names = super().names(path)
        self.remember("names", path, None if names is None else encode(names))
        return names

    def confirm_task_file(self, todo, task):
        # The named ledger references exactly this file. The projection then checks its embedded task ID and scope.
        self.pointer(todo)

    def pointer(self, path):
        value = super().pointer(path)
        self.remember("pointer", path, b"regular")
        return value

    def rows(self):
        return [list(key) + [digest] for key, digest in sorted(self.witness.items())]


def permitted(task, method, name):
    """Cached addresses can select only inputs available to this task's original projection."""
    if not isinstance(name, str) or len(name) > 1024:
        return False
    path = Path(name)
    if str(path) != name or path.is_absolute() or ".." in path.parts or "." in path.parts:
        return False
    tm = restore.TM
    run = tm / "_runs" / task
    if method == "names":
        return (path.is_relative_to(run) and
                re.fullmatch(r"(?:final|phase-[1-9][0-9]?)(?:/dispatches)?", str(path.relative_to(run))))
    if method not in ("read", "pointer"):
        return False
    if path.is_relative_to(run):
        return (all(re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,100}", p) for p in path.relative_to(run).parts)
                and path.suffix in (".md", ".json"))
    if path.parent == tm / "_todos":
        return re.fullmatch(task + "-" + restore.PART + r"\.md", path.name)
    return method == "read" and (
        path.parent == tm / "_objectives" and re.fullmatch(restore.TASK + r"\.json", path.name)
        or path.parts[:2] in (("docs", "resources"), ("docs", "specs"))
        and path.suffix == ".md" and all(re.fullmatch(restore.PART, p) for p in path.parts))


def matches(root, task, rows):
    restore.require(isinstance(rows, list) and 0 < len(rows) <= MAX_SOURCES)
    inputs = Sources(root)
    for method, name, digest in rows:
        restore.require(permitted(task, method, name) and
                        (digest is None or re.fullmatch(restore.DIGEST, digest)))
        try:
            getattr(inputs, method)(Path(name))
        except FileNotFoundError:
            if digest is not None:
                return False
        if inputs.witness.get((method, name)) != digest:
            return False
    return True


# A hold that names its action: the bare `owner: deploy`, or the typed stop `owner-only: deploy: <item> | reply: <words>`
ACTION = re.compile(r" *(?:[-*] +)?(?:Phase [0-9]+: |Note: (?:parked |blocked )?(?:phase [0-9]+: )?|Run: BLOCKED )?"
                    r"owner(?:-only| only)?: *(deploy|publish)(?:[.]? *|: *[^|]+\| *reply: *\S.*)", re.I)


def project(root, task, revision):
    inputs = Sources(root)
    checkpoint, _ = restore.checkpoint(root, task, inputs=inputs, revision_info=revision)
    record = {key: checkpoint[key] for key in (
        "task", "checkout", "maintenance_scope", "head", "branch", "state", "task_file", "owner_task_line",
        "open_rows", "recorded_owner_holds", "recorded_decisions", "unsettled_dispatches", "objective",
        "final_review", "final_repair", "dirty_outside_checkpoint", "external_owner_and_worker_state")}
    if record["recorded_owner_holds"]:
        lines = inputs.read(Path(record["state"])).decode().splitlines()
        for hold in record["recorded_owner_holds"]:
            line = lines[hold["action_state_line"] - 1]
            named = ACTION.fullmatch(line)
            if named and hold["decision_owner"] == "owner":
                hold["action"] = named[1].lower()
    # An accepted gate is the driver's historical assertion that the named checks returned zero.
    # An empty list means no checks. Missing or older receipts establish no result.
    checks = {}
    for stage in checkpoint["evidence_paths"]:
        if stage == "final":
            continue
        path = Path(record["state"]).parent / stage / "gate.json"
        gate = inputs.record(path, optional=True)
        checks[stage] = None
        if gate and gate.get("status") == "accepted" and re.fullmatch(r"[a-f0-9]{32}", gate.get("id", "")):
            commands = gate.get("checks")
            tree = gate.get("reviewed_tree", "")
            if (isinstance(commands, list) and all(isinstance(s, str) and s.strip() for s in commands)
                    and re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", tree)):
                checks[stage] = dict(source=str(path), gate=gate["id"], recorded_pass_count=len(commands),
                                     recorded_reviewed_tree=tree)
    record.update(recorded_phase_checks=checks, prior_scheduler_wake=None, current_lease=None)
    restore.require(len(encode(record)) <= restore.MAX_OUTPUT)
    return record, inputs.rows()


def read_cache(fd, key):
    try:
        raw = os.open(key, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=fd)
    except FileNotFoundError:
        return None
    with os.fdopen(raw, "rb") as stream:
        info = os.fstat(raw)
        restore.require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                        and stat.S_IMODE(info.st_mode) == 0o600 and info.st_size <= MAX_RECEIPT)
        data = stream.read(MAX_RECEIPT + 1)
    restore.require(len(data) <= MAX_RECEIPT)
    envelope = json.loads(data, object_pairs_hook=restore.unique)
    cache = envelope["observation"]
    restore.require(hashlib.sha256(encode(cache)).hexdigest() == envelope["sha256"])
    return cache


def save_cache(fd, key, payload):
    data = encode(dict(observation=payload, sha256=hashlib.sha256(encode(payload)).hexdigest()))
    restore.require(len(data) <= MAX_RECEIPT)
    tmp = ".pending-" + secrets.token_hex(16)
    raw = os.open(tmp, os.O_WRONLY | os.O_EXCL | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=fd)
    try:
        with os.fdopen(raw, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, key, src_dir_fd=fd, dst_dir_fd=fd)
        os.fsync(fd)
    finally:
        try:
            os.unlink(tmp, dir_fd=fd)
        except FileNotFoundError:
            pass


def named_wake(task, selection, record, root):
    """The headless supervisor writes one provider result to logs/<task>.wake-<n>.json."""
    if selection is None:
        return None
    profile, n = selection
    import sup_state
    logs = sup_state.root() / profile / "logs"
    name = f"{task}.wake-{n}.json"
    try:
        restore.require(logs.is_absolute() and ".." not in logs.parts and not logs.is_relative_to(root))
        with receipt_directory(logs, create=False) as directory:
            if directory is None:
                return None
            raw = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=directory)
            with os.fdopen(raw, "rb") as stream:
                info = os.fstat(raw)
                restore.require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                                and not info.st_mode & 0o022 and info.st_size <= 65536)
                data = stream.read(65537)
        restore.require(len(data) <= 65536)
        event = json.loads(data, object_pairs_hook=restore.unique)
        session = event["session_id"]
        restore.require(event["type"] == "result" and re.fullmatch(restore.UUID, session)
                        and session in {row["worker"] for row in record["open_rows"]})
        if event["subtype"] == "success" and event["is_error"] is False:
            outcome = "completed"
        elif event["is_error"] is True:
            outcome = "error"
        else:
            return None
        return dict(profile=profile, source="logs/" + name, session=session, recorded_result=outcome)
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return None


def common_directory(root, env):
    restore.require(root.resolve(strict=True) == root)
    top, common = restore.git(root, "rev-parse", "--path-format=absolute", "--show-toplevel",
                              "--git-common-dir", env=env).splitlines()
    restore.require(Path(top) == root and Path(common).is_absolute())
    return Path(common).resolve(strict=True)


def observe(directory, root, task, historical, wake, *, publish, env):
    key = hashlib.sha256(encode([FORMAT, str(root), task, wake])).hexdigest() + ".json"
    with receipt_directory(directory, create=publish) as fd:
        restore.require(fd is not None and os.fstat(fd).st_mode & 0o077 == 0)
        # One short, nonblocking local transaction. A concurrent capture may retry.
        fcntl.flock(fd, (fcntl.LOCK_EX if publish else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        cache = read_cache(fd, key)
        if cache is not None:
            restore.require(cache["format"] == FORMAT and cache["record"]["task"] == task
                            and cache["record"]["checkout"] == str(root)
                            and len(encode(cache["record"])) <= restore.MAX_OUTPUT)
        if historical:
            restore.require(cache is not None)
            disposition = "as_recorded"
        else:
            revision = restore.checkout_revision(root, env=env)
            if (cache and cache["history"] == revision[0] and cache["record"]["branch"] == revision[1]
                    and matches(root, task, cache["sources"])
                    and named_wake(task, wake, cache["record"], root) == cache["record"]["prior_scheduler_wake"]
                    and restore.checkout_revision(root, env=env) == revision):
                disposition = "reused"
            else:
                restore.require(publish)
                record, sources = project(root, task, revision)
                record["prior_scheduler_wake"] = named_wake(task, wake, record, root)
                restore.require(matches(root, task, sources) and restore.checkout_revision(root, env=env) == revision
                                and record["prior_scheduler_wake"] == named_wake(task, wake, record, root))
                restore.require(len(encode(record)) <= restore.MAX_OUTPUT)
                cache = dict(format=FORMAT, record=record, history=revision[0], sources=sources,
                             observed_at=datetime.now(timezone.utc).isoformat())
                save_cache(fd, key, cache)
                disposition = "refreshed"
        return dict(disposition=disposition, observed_at=cache["observed_at"], **cache["record"])


def main(argv):
    parser = argparse.ArgumentParser(prog="at task handoff")
    parser.add_argument("--task", nargs=2, metavar=("TASK-ID", "ABSOLUTE-CHECKOUT"), action="append", required=True)
    parser.add_argument("--as-recorded", action="store_true", help="read saved observations without checking sources")
    parser.add_argument("--wake-record", nargs=3, metavar=("TASK-ID", "PROFILE", "NUMBER"), action="append", default=[],
                        help="include one named headless wake result for its recorded phase worker")
    args = parser.parse_args(argv)
    pairs = [(task, Path(name)) for task, name in args.task]
    if not (1 <= len(pairs) <= 6 and len(set(pairs)) == len(pairs) and all(
            re.fullmatch(restore.TASK, task) and root.is_absolute() and ".." not in root.parts and len(str(root)) <= 1024
            and all(c.isprintable() for c in str(root)) for task, root in pairs)):
        parser.error("select one to six distinct task and absolute checkout pairs")
    wakes = {}
    for task, profile, n in args.wake_record:
        if (task in wakes or sum(selected == task for selected, _ in pairs) != 1
                or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", profile) or not re.fullmatch(r"[1-9][0-9]{0,5}", n)):
            parser.error("wake record must name one selected task, profile and positive record number")
        wakes[task] = (profile, n)
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    directory = state / "agents-template/handoff-observations"
    if (state.anchor != "/" or ".." in state.parts or ".git" in state.parts
            or any(directory.is_relative_to(root) for _, root in pairs)):
        parser.error("select private host storage outside the named checkouts")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    roots = {root for _, root in pairs}
    verified = {}
    if not args.as_recorded:
        for root in roots:
            try:
                verified[root] = common_directory(root, env)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                continue
    # A linked checkout's Git common directory can sit inside a different checkout.
    # Check every selected root before even creating the first cache directory.
    outside = all(not directory.is_relative_to(common.parent if common.name == ".git" else common)
                  for common in verified.values())
    publish = not args.as_recorded and outside and roots == verified.keys()
    result = []
    code = 0
    for task, root in pairs:
        try:
            restore.require(outside and (args.as_recorded or root in verified))
            row = observe(directory, root, task, args.as_recorded, wakes.get(task), publish=publish, env=env)
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError,
                RecursionError, subprocess.SubprocessError):
            row = {"task": task, "checkout": str(root), "disposition": "unavailable"}
            code = 1
        result.append(row)
    print(encode(result).decode())
    return code
