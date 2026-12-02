"""On-demand token counts from local provider records linked to scripted dispatches."""
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from task_usage_compaction import ClaudeCompactions
from task_usage_distribution import request_input_distribution

THREAD = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
FIELDS = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens")
CLAUDE_FIELDS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")


def token_fields(usage, fields):
    values = [usage.get(field) if isinstance(usage, dict) else None for field in fields]
    return [v if type(v) is int and v >= 0 else None for v in values]


def add_response(found, key, values):
    if key in found:
        values = [v if v == prior else None for v, prior in zip(values, found[key])]
    found[key] = values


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


def responses(home, launch, event):
    """Read only records inside the linked dispatch window. Old snapshots have no response ID."""
    if launch is None:
        return {}, False
    checkout, branch = launch
    thread = event.get("codex_thread_id")
    start, end = (timestamp(event.get(key)) for key in ("started", "finished"))
    if (event.get("context") != "fresh" or not isinstance(thread, str) or not THREAD.fullmatch(thread)
            or event.get("dispatch_cwd") != str(checkout)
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
            git_info = session.get("git")
            if branch and isinstance(git_info, dict) and git_info.get("branch") not in (None, branch):
                return {}, False
            if (session.get("id") != thread or session.get("source") != "exec"
                    or session.get("thread_source") != "user" or session.get("parent_thread_id") is not None
                    or session.get("forked_from_id") is not None or not isinstance(cwd, str)
                    or cwd != str(checkout)):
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
                values = token_fields(payload.get("usage"), FIELDS)
                if values[0] is not None and values[1] is not None and values[1] > values[0]:
                    values[1] = None
                add_response(result, key, values)
    except (OSError, ValueError, OverflowError, RuntimeError):
        return {}, False
    return result, unidentified


def claude_counts(snapshots):
    """Fixed input fields must agree. Streamed output may grow up to the terminal count."""
    finals = [counts for state, counts in snapshots if state == "terminal"]
    if not finals:
        agreed = [v[0] if len(set(v)) == 1 else None for v in zip(*(counts for _, counts in snapshots))]
        if any(state == "provisional" for state, _ in snapshots):
            agreed[3] = None  # The observed output can still grow.
        return agreed
    settled = []
    for index, values in enumerate(zip(*finals)):
        value = values[0]
        observed = {counts[index] for _, counts in snapshots if counts[index] is not None}
        compatible = (value is not None and
                      (max(observed) <= value if index == 3 else observed == {value}))
        settled.append(value if len(set(values)) == 1 and compatible else None)
    return settled


def claude_responses(home, launch, event, compactions):
    """Match the root transcript of this checkout. Reject copied identities and earlier resume history."""
    if launch is None:
        return {}, False
    checkout, branch = launch
    session = event.get("claude_session_id")
    start, end = (timestamp(event.get(key)) for key in ("started", "finished"))
    context = event.get("context")
    if (event.get("dispatch_cwd") != str(checkout)
            or not isinstance(session, str) or not THREAD.fullmatch(session)
            or context not in ("fresh", "resumed")
            or (context == "resumed" and event.get("requested_session") != session)
            or (event.get("session") is not None and event["session"] != session)
            or start is None or end is None or start > end):
        return {}, False

    found, excluded_messages, excluded_requests = defaultdict(set), set(), set()
    unidentified = False
    try:
        # Only the trusted checkout and a validated UUID can select a file.
        directory = home.resolve() / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(checkout))
        path = directory / f"{session}.jsonl"
        if path.resolve() != path or not path.is_file():
            return {}, False
        with path.open("rb") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                except (ValueError, RecursionError):
                    unidentified = True
                    compactions.invalidate(event)
                    continue
                if not isinstance(row, dict):
                    continue
                when = timestamp(row.get("timestamp"))
                on_branch = branch is None or row.get("gitBranch") in (None, branch)
                compactions.observe(event, row, when, start, end, on_branch)
                if row.get("type") != "assistant" or row.get("isApiErrorMessage") is True:
                    continue
                if when is not None and when > end:
                    continue
                message = row.get("message")
                if not isinstance(message, dict):
                    unidentified = True
                    continue
                if message.get("model") == "<synthetic>":
                    continue
                mid, rid = message.get("id"), row.get("requestId")
                has_mid = isinstance(mid, str) and bool(mid.strip())
                has_rid = isinstance(rid, str) and bool(rid.strip())
                if (not on_branch or row.get("sessionId") != session or row.get("cwd") != str(checkout)
                        or row.get("isSidechain") is not False or row.get("agentId")
                        or when is None or when < start or message.get("role") != "assistant"):
                    if has_mid:
                        excluded_messages.add(mid)
                    if has_rid:
                        excluded_requests.add(rid)
                    if (when is None or when >= start) and (
                            not row.get("sessionId") or not row.get("cwd") or row.get("isSidechain") is None
                            or when is None or message.get("role") is None):
                        unidentified = True
                    continue
                if not has_mid or not has_rid:
                    unidentified = True
                    continue
                state = "legacy"
                if "stop_reason" in message:
                    reason = message["stop_reason"]
                    state = "terminal" if isinstance(reason, str) and reason.strip() else "provisional"
                counts = token_fields(message.get("usage"), CLAUDE_FIELDS)
                found[mid, rid].add((state, tuple(counts)))
    except (OSError, ValueError, RuntimeError):
        compactions.invalidate(event)
        return {}, False
    owned = {key: claude_counts(snapshots) for key, snapshots in found.items()
             if key[0] not in excluded_messages and key[1] not in excluded_requests}
    return owned, unidentified or len(owned) != len(found)


def provider_usage(events, coverage_unknown, provider, read, compactions=None):
    events = [event for event in events if event.get("provider") == provider.lower()]
    if not events:
        reason = f"no verifiable {provider} dispatch receipts" if coverage_unknown else f"no recorded {provider} dispatches"
        return [f"{provider} usage unknown ({reason})."]
    roles = Counter()
    claims = defaultdict(dict)
    incomplete = set()
    for event in events:
        role = event.get("role") or "unknown"
        roles[role] += 1
        found, unidentified = read(event)
        if unidentified:
            incomplete.add((role, event["id"]))
        for key, counts in found.items():
            claims[key][role, event["id"]] = counts

    # A provider request and its response should correspond one-to-one, including
    # across dispatches. A contradictory second ID cannot establish a second call.
    if provider == "Claude":
        messages = Counter(mid for mid, _ in claims)
        requests = Counter(rid for _, rid in claims)
    by_role = defaultdict(list)
    measured = defaultdict(set)
    for key, owners in claims.items():
        ambiguous = provider == "Claude" and (messages[key[0]] > 1 or requests[key[1]] > 1)
        if ambiguous or len(owners) != 1:
            incomplete.update(owners)
            continue
        (role, dispatch), counts = next(iter(owners.items()))
        by_role[role].append(counts)
        measured[role].add(dispatch)
        if compactions is not None:
            compactions.confirm(dispatch, key, sum(counts[:3]) if None not in counts[:3] else None)
    lines = []
    for role, count in sorted(roles.items()):
        records = by_role[role]
        totals = [sum(column) if None not in column else "unknown" for column in zip(*records)]
        inputs, cached, writes, outputs = totals or ["unknown"] * 4
        coverage = (f"{len(measured[role])} verified dispatch(es) with identified responses; total coverage unknown"
                    if coverage_unknown else f"{len(measured[role])}/{count} recorded dispatches with identified responses")
        if provider == "Claude":
            input_fields = f"uncached input {inputs}, cache reads {cached}"
            samples = [sum(counts[:3]) if None not in counts[:3] else None for counts in records]
        else:
            input_fields = f"input {inputs} (cached subset {cached})"
            samples = [counts[0] for counts in records]
        lines.append(f"Observed {provider} usage ({role}): responses {len(records) or 'unknown'}, "
                     f"{input_fields}, cache writes {writes}, output {outputs}; {coverage}.")
        lines.append(request_input_distribution(provider, role, samples))
        if ambiguous := sum(r == role for r, _ in incomplete):
            lines.append(f"{provider} usage incomplete for {ambiguous} {role} dispatch(es) with ambiguous response records.")
        final_reviews = {e["id"] for e in events if e.get("gate") == "final" and e.get("role") == role
                         and role in ("reviewer", "security-auditor", "spec-validator")}
        if final_reviews:
            identified = len(final_reviews & measured[role])
            coverage = (f"{identified} verified dispatch(es) with identified responses; total coverage unknown"
                        if coverage_unknown else f"{identified}/{len(final_reviews)} recorded dispatches with identified responses")
            lines.append(f"{provider} final review ({role}): {coverage}.")
    return lines


def codex_usage(events, coverage_unknown, checkouts):
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    return provider_usage(events, coverage_unknown, "Codex", lambda event: responses(home, checkouts[event["id"]], event))


def claude_usage(events, coverage_unknown, checkouts):
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    compactions = ClaudeCompactions()
    lines = provider_usage(events, coverage_unknown, "Claude",
                           lambda event: claude_responses(home, checkouts[event["id"]], event, compactions), compactions)
    return lines + compactions.lines()
