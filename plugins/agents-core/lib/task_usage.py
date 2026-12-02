"""On-demand Codex usage from per-response records owned by a recorded dispatch."""
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

THREAD = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
FIELDS = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens")


def timestamp(value):
    if isinstance(value, str):
        try:
            stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if stamp.tzinfo is not None:
                return stamp.astimezone(timezone.utc)
        except (OverflowError, ValueError):
            pass
    return None


def rollout(home, thread, start):
    # Fresh exec threads live under their start date in the client's local time.
    # Check adjacent UTC dates for timezone offsets, and the flat archive.
    home = home.resolve()
    directories = [home / "archived_sessions"]
    for offset in (-1, 0, 1):
        day = start + timedelta(days=offset)
        directories.append(home / "sessions" / day.strftime("%Y/%m/%d"))
    files = []
    for directory in directories:
        if directory.resolve() == directory:
            files.extend(directory.glob(f"rollout-*-{thread}.jsonl"))
    if len(files) == 1 and files[0].resolve() == files[0] and files[0].is_file():
        return files[0]
    return None


def responses(home, event):
    """Read only records inside the linked dispatch window. Old snapshots have no response ID."""
    thread = event.get("codex_thread_id")
    checkout = event.get("dispatch_cwd")
    start, end = (timestamp(event.get(key)) for key in ("started", "finished"))
    if (event.get("context") != "fresh" or not isinstance(thread, str) or not THREAD.fullmatch(thread)
            or not isinstance(checkout, str) or not Path(checkout).is_absolute()
            or start is None or end is None or start > end):
        return {}, False
    result, unidentified = {}, False
    try:
        path = rollout(home, thread, start)
        if path is None:
            return {}, False
        with path.open("rb") as stream:
            meta = json.loads(next(stream, b""))
            if (not isinstance(meta, dict) or meta.get("type") != "session_meta"
                    or not isinstance(meta.get("payload"), dict)):
                return {}, False
            session = meta["payload"]
            cwd = session.get("cwd")
            if (session.get("id") != thread or session.get("source") != "exec"
                    or session.get("thread_source") != "user" or session.get("parent_thread_id") is not None
                    or session.get("forked_from_id") is not None or not isinstance(cwd, str)
                    or not Path(cwd).is_absolute() or str(Path(cwd).resolve()) != checkout):
                return {}, False
            for line in stream:
                if b'"token_usage_record"' not in line:
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    unidentified = True
                    continue
                if not isinstance(record, dict) or record.get("type") != "token_usage_record":
                    continue
                when = timestamp(record.get("timestamp"))
                if when is not None and not start <= when <= end:
                    continue  # later resume or earlier dispatch
                payload = record.get("payload")
                if not isinstance(payload, dict) or not payload.get("thread_id"):
                    unidentified = True
                    continue
                if payload["thread_id"] != thread:
                    continue  # copied parent history
                key = payload.get("response_id")
                if when is None or not isinstance(key, str) or not key.strip():
                    unidentified = True
                    continue
                usage = payload.get("usage")
                values = [usage.get(field) if isinstance(usage, dict) else None for field in FIELDS]
                values = [value if type(value) is int and value >= 0 else None for value in values]
                if values[0] is not None and values[1] is not None and values[1] > values[0]:
                    values[1] = None
                if key in result:
                    values = [a if a == b else None for a, b in zip(values, result[key])]
                result[key] = values
    except (OSError, ValueError, OverflowError, RuntimeError):
        return {}, False
    return result, unidentified


def codex_usage(events, coverage_unknown):
    events = [event for event in events if event.get("provider") == "codex"]
    if not events:
        reason = "no verifiable Codex dispatch receipts" if coverage_unknown else "no recorded Codex dispatches"
        return [f"Codex usage unknown ({reason})."]
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    roles = Counter()
    claims = defaultdict(dict)
    incomplete = set()
    for event in events:
        role = event.get("role") or "unknown"
        roles[role] += 1
        found, unidentified = responses(home, event)
        if unidentified:
            incomplete.add((role, event["id"]))
        for key, counts in found.items():
            claims[key][role, event["id"]] = counts

    by_role = defaultdict(list)
    measured = defaultdict(set)
    for owners in claims.values():
        if len(owners) != 1:
            incomplete.update(owners)
            continue  # overlapping receipts or conflicting ownership
        (role, dispatch), counts = next(iter(owners.items()))
        by_role[role].append(counts)
        measured[role].add(dispatch)
    lines = []
    for role, count in sorted(roles.items()):
        records = by_role[role]
        totals = [sum(column) if None not in column else "unknown" for column in zip(*records)]
        inputs, cached, writes, outputs = totals or ["unknown"] * 4
        coverage = (f"{len(measured[role])} verified dispatch(es) with identified responses; total coverage unknown"
                    if coverage_unknown else f"{len(measured[role])}/{count} recorded dispatches with identified responses")
        lines.append(f"Observed Codex usage ({role}): responses {len(records) or 'unknown'}, "
                     f"input {inputs} (cached subset {cached}), cache writes {writes}, output {outputs}; "
                     f"{coverage}.")
        if ambiguous := sum(r == role for r, _ in incomplete):
            lines.append(f"Codex usage incomplete for {ambiguous} {role} dispatch(es) with ambiguous response records.")
    return lines
