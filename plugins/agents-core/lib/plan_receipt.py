"""Bind a standalone plan's final verification to the plan and its phase ledger."""
from datetime import datetime, timezone
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

REQUIRED = {"task", "task_file", "runtime", "base_rev", "branch", "work_mode", "autonomy", "current_phase", "updated"}
STAMP = re.compile(r"^Verified: PASS (\S+) sha256:([a-f0-9]{64})( committed)?$")


def read(path: Path) -> bytes:
    if not path.is_file():
        raise ValueError(f"missing regular file: {path}")
    with path.open("rb") as stream:
        data = stream.read(1024 * 1024 + 1)
    if len(data) > 1024 * 1024:
        raise ValueError(f"file exceeds the run guard's 1 MiB limit: {path}")
    return data


def inputs(state: Path):
    data = read(state)
    lines = data.decode().splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("state.md needs the documented run-state frontmatter")
    end = lines.index("---", 1)
    fields = dict(line.split(":", 1) for line in lines[1:end] if ":" in line)
    missing = sorted(key for key in REQUIRED if not fields.get(key, "").strip())
    if missing:
        raise ValueError("missing run-state fields: " + ", ".join(missing))
    body = lines[end + 1:]
    header = next((i for i, line in enumerate(body) if re.match(r"^\|\s*Phase\s*\|\s*Status\s*\|", line)), None)
    if header is None:
        raise ValueError("state.md needs a Phase | Status table")
    phases = set()
    for line in body[header + 1:]:
        if not line.startswith("|"):
            break
        if re.fullmatch(r"[|:\s-]+", line):
            continue
        row = re.match(r"^\|\s*(\d+[a-z]?)\s*\|\s*committed\s*\|", line)
        if not row or row[1] in phases:
            raise ValueError("every phase must have its own committed row")
        phases.add(row[1])
    if not phases:
        raise ValueError("no committed phases in state.md")
    ref = Path(fields["task_file"].strip())
    plan = ref if ref.is_absolute() else next((d / ref for d in state.resolve().parents if (d / ref).is_file()), None)
    if plan is None or plan.resolve() == state.resolve():
        raise ValueError("task_file must name the source plan")
    # Excluding prior receipts makes the operation repeatable on resume. Include all
    # phase and evidence lines and the exact source plan, even outside a Git repo.
    content = "\n".join(line for line in lines if not line.startswith("Verified: ")).encode()
    digest = hashlib.sha256(len(content).to_bytes(8, "big") + content + read(plan)).hexdigest()
    return digest, next((line for line in reversed(body) if line.startswith("Verified: ")), ""), data


def committed(state: Path, data: bytes) -> bool:
    # Resolve both revisions without invoking filters, diff helpers or hooks.
    # A launcher may itself be in a commit hook with a different GIT_INDEX_FILE.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    def git(*args):
        return subprocess.run(["git", "--no-replace-objects", "--literal-pathspecs", "-C", str(state.parent), *args],
                              capture_output=True, env=env, timeout=5).stdout

    objects = git("rev-parse", "--revs-only", "HEAD:./" + state.name, ":./" + state.name).splitlines()
    if len(objects) != 2 or objects[0] != objects[1]:
        return False
    hash_fn = hashlib.sha256 if len(objects[0]) == 64 else hashlib.sha1
    def matches(content):
        blob = b"blob %d\0" % len(content) + content
        return hash_fn(blob).hexdigest().encode() == objects[0]

    if matches(data):
        return True
    # A clean text checkout can have CRLF while Git stores LF. Consult its EOL
    # metadata directly; running a repository's clean filter inside Stop is unsafe.
    eol = git("ls-files", "--eol", "-z", "--", state.name).partition(b"\t")[0].split()
    if len(eol) < 3 or eol[0] != b"i/lf" or eol[1] not in (b"w/crlf", b"w/mixed"):
        return False
    normalized_text = eol[2] in (b"attr/text", b"attr/text=auto")
    if eol[2] == b"attr/":
        normalized_text = git("config", "--get", "core.autocrlf").strip().lower() in (b"true", b"yes", b"on", b"1", b"input")
    return normalized_text and matches(data.replace(b"\r\n", b"\n"))


def confirmed(state: Path) -> bool:
    try:
        digest, line, data = inputs(state)
        match = STAMP.fullmatch(line)
        return bool(match and match[2] == digest and
                    datetime.fromisoformat(match[1].replace("Z", "+00:00")).tzinfo is not None and
                    (not match[3] or committed(state, data)))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False


def receipt(state: Path, expect_commit: bool = False) -> str:
    digest, _, _ = inputs(state)
    disposition = " committed" if expect_commit else ""
    return f"Verified: PASS {datetime.now(timezone.utc).isoformat(timespec='seconds')} sha256:{digest}{disposition}"


if __name__ == "__main__":
    sys.exit(0 if len(sys.argv) == 2 and confirmed(Path(sys.argv[1])) else 1)
