"""Verify actor attribution from native tool events or the scripted driver journal."""
import json
import re
import subprocess
from collections import Counter

FIXTURE_READ = "cat acceptance.txt summary.txt"

EXECUTE_PLAN_SKILL = "Skill(agents-core:execute-plan)"
CLAUDE_COORDINATION = {"Agent", "Task", "SendMessage", "TaskOutput", "TaskStop", "AskUserQuestion",
                       EXECUTE_PLAN_SKILL}
CODEX_COORDINATION = {"spawn_agent", "wait_agent", "send_message", "list_agents", "followup_task", "interrupt_agent"}


class Trace:
    def __init__(self, parent, workers):
        self.parent = parent
        self.workers = workers

    def inspected_fixture(self, cwd, lines):
        return any(all(line in output.splitlines() for line in lines)
                   for worker in self.workers.values() if worker.get("cwd") == cwd
                   for output in worker.get("fixture_outputs", []))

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
                # Direct requests route through the Skill tool before the first
                # dispatch. A different skill can have side effects of its own.
                routing = tool == "Skill" and item.get("input", {}).get("skill") == "agents-core:execute-plan"
                parent.append(EXECUTE_PLAN_SKILL if routing else tool)
                if tool in ("Agent", "Task") and item.get("id"):
                    workers[item["id"]] = {"role": item.get("input", {}).get("subagent_type"), "tools": []}
    return Trace(parent, workers)


def check_claude_direct_turn(events, *, expected_roles):
    """Audit an uninterrupted print-mode pilot through its first completed response."""
    observed = []
    pending = set()
    for event in events:
        observed.append(event)
        if event.get("type") == "assistant" and not event.get("parent_tool_use_id"):
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "tool_use" and block.get("name") in ("Agent", "Task"):
                    pending.add(block["id"])
        if event.get("type") == "system" and event.get("subtype") == "task_notification":
            if event.get("status") == "completed":
                pending.discard(event.get("tool_use_id"))
        if event.get("type") == "result":
            if event.get("subtype") != "success" or event.get("is_error") or pending:
                raise ValueError("coordinator finalized before successful completion of all dispatched workers")
            trace = claude_trace(observed)
            trace.check("claude", expected_roles=expected_roles)
            if EXECUTE_PLAN_SKILL not in trace.parent:
                raise ValueError("direct task did not load the execute-plan skill")
            return trace
    raise ValueError("missing terminal response")


def check_deferred_paths(repo, baseline, paths):
    """Check a disposable pilot's deferred scope, including commits later undone."""
    if not paths:
        raise ValueError("no deferred paths supplied")
    def git(*args):
        return subprocess.check_output(["git", *args, "--", *paths], cwd=repo)
    if git("rev-list", "--all", "--reflog", "^" + baseline) or git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("a deferred path was changed or committed during the pilot")


def _codex_items(records):
    for record in records:
        if record.get("type") == "response_item":
            yield record["payload"]


def _fixture_read(call, cwd):
    # Recognize the direct tool and its single-call code-mode wrapper. Treat other
    # JavaScript as unverified. Never evaluate code from a rollout.
    args_text = call.get("arguments", "")
    if call["name"] == "exec" and call.get("type") == "custom_tool_call":
        wrapper = re.fullmatch(r"text\(\s*await\s+tools\.exec_command\((\{.*\})\)\s*\)\s*;?",
                               call.get("input", "").strip(), re.DOTALL)
        if not wrapper:
            return False
        args_text = re.sub(r'([,{]\s*)(cmd|workdir)(\s*:)', r'\1"\2"\3', wrapper[1])
    elif call["name"] not in ("exec", "exec_command"):
        return False
    try:
        args = json.loads(args_text)
    except (TypeError, ValueError):
        return False
    return (isinstance(args, dict) and args.get("cmd") == FIXTURE_READ
            and args.get("workdir", cwd) == cwd)


def _fixture_output(item):
    output = item.get("output")
    if item["type"] == "function_call_output" and isinstance(output, str):
        return output
    for block in output if isinstance(output, list) else ():
        try:
            result = json.loads(block["text"])
        except (KeyError, TypeError, ValueError):
            continue
        if isinstance(result, dict) and result.get("exit_code") == 0 and isinstance(result.get("output"), str):
            return result["output"]
    return ""


def codex_rollout(parent_id, parent_records, children):
    call_types = {"function_call", "custom_tool_call"}
    parent_calls = [p for p in _codex_items(parent_records) if p.get("type") in call_types]
    parent = [p["name"] for p in parent_calls]
    inherited = {p.get("call_id") for p in parent_calls}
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
        seen = set(inherited)
        tools, outputs, reads = [], [], set()
        for item in _codex_items(records):
            cid = item.get("call_id")
            if not cid:
                continue
            if item.get("type") in ("function_call_output", "custom_tool_call_output") and cid in reads:
                reads.remove(cid)
                outputs.append(_fixture_output(item))
            if item.get("type") not in call_types or cid in seen:
                continue
            seen.add(cid)
            name = item["name"]
            if name in CODEX_COORDINATION:
                continue
            tools.append(name)
            if _fixture_read(item, meta.get("cwd")):
                reads.add(cid)
        workers[identity] = {"role": spawn.get("agent_role") or meta.get("agent_role"),
                             "cwd": meta.get("cwd"), "tools": tools, "fixture_outputs": outputs}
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
