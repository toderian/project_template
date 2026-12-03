"""Driver receipts and validated evidence. The run owner records the result of each actual dispatch."""
import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timezone

from task_objective import read_json, write_json


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat()


def peer_usage(record, repo, started, finished):
    """Select transport observations safe to persist for this checkout."""
    from task_usage import THREAD, timestamp
    session = record.get("claude_session_id")
    start, end = timestamp(started), timestamp(finished)
    if (not isinstance(session, str) or not THREAD.fullmatch(session) or
            record.get("dispatch_cwd") != str(repo.resolve()) or start is None or end is None or start > end):
        return {}
    model = record.get("effective_model")
    clean = {"claude_session_id": session, "dispatch_cwd": str(repo.resolve()),
             "provider_started": start.isoformat(), "provider_finished": end.isoformat()}
    if isinstance(model, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}", model):
        clean["effective_model"] = model
    return clean


def read_peer_usage(channel, repo):
    channel.seek(0)
    raw = channel.read(8193)
    if not raw or len(raw) > 8192:
        return {}
    try:
        record = json.loads(raw)
    except (ValueError, RecursionError):
        return {}
    if not isinstance(record, dict):
        return {}
    return peer_usage(record, repo, record.get("provider_started"), record.get("provider_finished"))


def dispatch(directory, identity, invoke, *, role, provider, stage, phase, session=None, model=None, effort=None, metadata=None, save=write_json):
    """Reuse only an identical completed reservation. Ambiguous side effects require reconciliation."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (digest(identity) + ".json")
    old = read_json(path)
    if old:
        if old.get("status") == "completed":
            return old["reply"], old.get("session")
        raise ValueError(f"{role} dispatch {old['id']} is {old.get('status')}; inspect {path} and its worktree before retry")
    event = {"id": uuid.uuid4().hex, "stage": stage, "phase": phase, "role": role, "provider": provider,
             "actor": "execution-worker/driver", "requested_model": model, "requested_effort": effort,
             "gate": "final" if not phase else "phase", "scope_revision": digest(identity),
             "requested_role": role, "effective_role": role, "cost_usd": None,
             "effective_model": None, "effective_effort": None, "context": "resumed" if session else "fresh",
             "status": "reserved", "started": stamp()}
    save(path, event)
    def observations():
        reported = (metadata() or {}) if metadata else {}
        link = {"codex": "codex_thread_id", "claude": "claude_session_id"}.get(provider)
        if link and reported.get(link) and reported.get("dispatch_cwd"):
            event.update({link: reported[link], "dispatch_cwd": reported["dispatch_cwd"]})
            if "provider_started" in reported and "provider_finished" in reported:
                event.update(provider_started=reported["provider_started"], provider_finished=reported["provider_finished"])
            if provider == "claude" and session:
                event["requested_session"] = session
        return reported

    start = time.monotonic()
    try:
        reply, new_session = invoke()
    except Exception as exc:
        observations()
        event.update(status="failed", error=str(exc), elapsed_seconds=time.monotonic() - start, finished=stamp())
        save(path, event)
        raise
    if metadata:
        reported = observations()
        for field in ("effective_model", "effective_effort", "cost_usd"):
            event[field] = reported.get(field)
    event.update(status="completed", reply=reply, session=new_session, elapsed_seconds=time.monotonic() - start, finished=stamp())
    save(path, event)
    return reply, new_session


def criteria(task):
    return {"title": task.title, "sections": task.sections, "phases": [[p.heading, p.body] for p in task.phases]}


def criteria_digest(task):
    normalized = re.sub(r"\[[xX]\]", "[ ]", json.dumps(criteria(task), sort_keys=True))
    return digest(normalized)


def finding_key(text):
    """Stable path plus stated behavior. A changed failure on the same path remains distinct."""
    text = re.sub(r":\d+(?::\d+)?\b", "", text)
    return re.sub(r"\s+", " ", text.strip().casefold())


def finding_id(text):
    existing = re.search(r"\{(F-[0-9a-f]{12})\}", text)
    return existing[1] if existing else "F-" + digest(finding_key(text))[:12]
