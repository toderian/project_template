"""Verify actor attribution from native tool events or the scripted driver journal."""
from collections import Counter

CLAUDE_COORDINATION = {"Agent", "Task", "SendMessage", "TaskOutput", "TaskStop", "AskUserQuestion"}
CODEX_COORDINATION = {"spawn_agent", "wait_agent", "send_message", "list_agents", "followup_task", "interrupt_agent"}


class Trace:
    def __init__(self, parent, workers):
        self.parent = parent
        self.workers = workers

    def check(self, runtime, *, blocked=False, minimum_actions=1, expected_roles=()):
        """A missing-capability trace may end before a worker starts. Every root call is checked."""
        allowed = CLAUDE_COORDINATION if runtime == "claude" else CODEX_COORDINATION
        unexpected = set(self.parent) - allowed
        if unexpected:
            raise ValueError(f"{runtime}: requesting thread used {', '.join(sorted(unexpected))}")
        if blocked:
            if any(w["tools"] for w in self.workers.values()):
                raise ValueError("unavailable-dispatch fixture unexpectedly ran a worker")
            return
        spawn = {"Agent", "Task"} if runtime == "claude" else {"spawn_agent"}
        if not spawn.intersection(self.parent):
            raise ValueError("missing parent dispatch")
        observed = Counter(worker["role"] for worker in self.workers.values() if worker["tools"])
        missing = Counter(expected_roles) - observed
        if missing:
            raise ValueError(f"missing active delegated roles: {dict(missing)}")
        if sum(len(w["tools"]) for w in self.workers.values()) < minimum_actions:
            raise ValueError("linked child tool evidence unavailable")


def claude_trace(events):
    parent, workers = [], {}
    for event in events:
        if event.get("type") != "assistant":
            continue
        owner = event.get("parent_tool_use_id")
        for item in event.get("message", {}).get("content", []):
            if item.get("type") != "tool_use":
                continue
            tool = item["name"]
            if owner:
                if owner not in workers:
                    raise ValueError("orphaned Claude child tool call")
                workers[owner]["tools"].append(tool)
            else:
                parent.append(tool)
                if tool in ("Agent", "Task") and item.get("id"):
                    workers[item["id"]] = {"role": item.get("input", {}).get("subagent_type"), "tools": []}
    return Trace(parent, workers)


def _codex_calls(records):
    for record in records:
        payload = record.get("payload", {})
        if record.get("type") == "response_item" and payload.get("type") in ("function_call", "custom_tool_call"):
            yield payload["name"]


def codex_rollout(parent_id, parent_records, children):
    parent = list(_codex_calls(parent_records))
    workers = {}
    for child in children:
        records = iter(child)
        first = next(records, {})
        meta = first.get("payload", {})
        source = meta.get("source", {})
        spawn = source.get("subagent", {}).get("thread_spawn", {}) if isinstance(source, dict) else {}
        if first.get("type") != "session_meta" or spawn.get("parent_thread_id") != parent_id:
            continue
        identity = meta.get("id")
        if not identity or identity in workers:
            raise ValueError("invalid or duplicate Codex worker identity")
        workers[identity] = {"role": spawn.get("agent_role") or meta.get("agent_role"), "tools": list(_codex_calls(records))}
    return Trace(parent, workers)


def driver_trace(receipts):
    """Check execution-worker ownership of the durable dispatches in a delegated scripted run."""
    seen = set()
    for rec in receipts:
        if not rec.get("id") or rec["id"] in seen or rec.get("actor") != "execution-worker/driver":
            raise ValueError("missing, duplicate or parent-owned driver dispatch")
        # Older drivers used an explicit empty stage for initial phase implementations.
        legacy = (rec.get("role") == "implementer" and rec.get("stage") == ""
                  and type(rec.get("phase")) is int and rec["phase"] >= 1)
        if rec.get("role") != rec.get("effective_role") or not rec.get("role") or not (rec.get("stage") or legacy):
            raise ValueError("driver dispatch lacks role or stage")
        seen.add(rec["id"])
    if not seen:
        raise ValueError("missing driver dispatch evidence")
    return seen
