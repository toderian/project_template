"""Check an opt-in two-task pilot against its persisted parent rollout and disposable outputs."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys

from review_trace import CODEX_COORDINATION


LANES = ("task-A.done", "task-B.done")
RECEIPT = "verified.done"
SKILL_LOOKUP = "text(ALL_TOOLS.filter(x=>/skill/.test(x.name)))"


def read_receipts(checkout):
    receipts = {}
    for filename in (*LANES, RECEIPT):
        path = checkout / filename
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"{filename}: missing regular fixture output")
        raw = path.read_bytes()
        if not re.fullmatch(rb"[a-f0-9]{32}\n", raw):
            raise ValueError(f"{filename}: expected exactly 32 lowercase hex digits and one LF")
        value = raw[:-1].decode("ascii")
        if value in receipts.values():
            raise ValueError(f"{filename}: expected a distinct random receipt")
        receipts[filename] = value
    state = checkout / "pilot-state.md"
    if state.is_symlink() or not state.is_file():
        raise ValueError("missing pilot-state.md")
    rows = [line for line in state.read_text().splitlines() if re.match(r"^\|\s*\d+\s*\|", line)]
    if rows != ["| 1 | committed | Verify both nonce files |"]:
        raise ValueError("pilot-state.md has outstanding or missing work")
    return receipts


def check(records, receipts, *, case, timeout, status_text, observed=None, skill_reads=()):
    """Match successful native child starts/completions, a causal check dispatch and final closeout."""
    calls = {}
    lanes = {}
    started = {}
    finished = {}
    paths = {}
    delivered = set()
    times = {}
    final = False
    responded = False
    coordination = CODEX_COORDINATION | {"close_agent"}
    loaded_skill = False
    for record in records:
        payload = record["payload"]
        kind = payload.get("type")
        source = record.get("type")
        now = datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00"))
        if source == "session_meta" and isinstance(payload.get("source"), dict):
            raise ValueError("use the parent rollout")
        if source == "response_item" and kind == "message":
            role = payload.get("role")
            body = "\n".join(part.get("text", "") for part in (payload.get("content") or []))
            if role == "user":
                kinds = payload.get("internal_chat_message_metadata_passthrough", {}).get("content_item_kinds", [])
                if kinds and all(item.startswith(("agents_md.", "environments.", "skills.")) for item in kinds):
                    continue
                if "assign" not in times:
                    times["assign"] = now
                elif (case == "status" and body.strip() == status_text and "status" not in times
                      and all(lane in started and lane not in finished for lane in LANES)):
                    times["status"] = now
                else:
                    raise ValueError("extra owner input or status outside the two-worker window")
            elif role == "assistant":
                if payload.get("phase") == "commentary" and "status" in times and body.strip() and RECEIPT not in calls.values():
                    responded = True
                if payload.get("phase") == "final_answer":
                    if RECEIPT not in finished or receipts[RECEIPT] not in body:
                        raise ValueError("coordinator finalized before verified closeout")
                    final = True
        elif source == "response_item" and kind == "agent_message":
            author = payload.get("author")
            lane = paths.get(author)
            body = "\n".join(part.get("text", "") for part in (payload.get("content") or []))
            if lane in LANES and receipts[lane] in body:
                delivered.add(lane)
        elif source == "response_item" and kind in ("function_call", "custom_tool_call"):
            tool = payload["name"]
            if tool == "exec" and kind == "custom_tool_call" and not started and payload.get("input", "").strip() == SKILL_LOOKUP:
                continue
            if (tool == "exec" and kind == "custom_tool_call" and not started and not loaded_skill
                    and payload.get("input", "").strip() in skill_reads):
                loaded_skill = True
                continue
            if tool not in coordination:
                raise ValueError("coordinator performed a non-coordination action")
            if tool != "spawn_agent":
                continue
            brief = json.loads(payload["arguments"]).get("message", "")
            if observed and payload["call_id"] in observed:
                # The launcher stores opaque briefs. Use what the linked worker actually did.
                lane = observed[payload["call_id"]]
                if lane == RECEIPT and (delivered != set(LANES) or not all(n in finished for n in LANES)):
                    raise ValueError("verification dispatched without both delivered worker results")
                calls[payload["call_id"]] = lane
                continue
            targets = [name for name in LANES if name in brief]
            if len(targets) == 1:
                if any(value in brief for value in receipts.values()):
                    raise ValueError("worker assigned an existing receipt")
                calls[payload["call_id"]] = targets[0]
            elif targets:
                if not all(name in finished and receipts[name] in brief for name in LANES):
                    raise ValueError("verification dispatched without both completed worker results")
                if receipts[RECEIPT] in brief:
                    raise ValueError("verification receipt already known before check")
                calls[payload["call_id"]] = RECEIPT
        elif source == "event_msg" and kind == "item_completed":
            item = payload.get("item", {})
            if item.get("type") != "SubAgentActivity":
                continue
            child = item.get("agent_thread_id")
            if not child:
                continue
            if item.get("kind") == "started" and item.get("id") in calls:
                lane = calls[item["id"]]
                if child in lanes or lane in started:
                    raise ValueError("duplicate successful dispatch")
                if "assign" not in times:
                    raise ValueError("worker started before assignment")
                lanes[child] = lane
                if item.get("agent_path"):
                    paths[item["agent_path"]] = lane
                started[lane] = now
            elif item.get("kind") == "completed" and child in lanes:
                finished.setdefault(lanes[child], now)
        elif source == "event_msg" and kind == "task_complete":
            if payload.get("error") or not final:
                raise ValueError("parent turn ended before verified closeout")
            times.setdefault("closed", now)

    if "closed" not in times or (case == "status" and not responded):
        raise ValueError("missing final closeout or in-turn status response")
    elapsed = (times["closed"] - times["assign"]).total_seconds()
    if not 0 <= elapsed <= timeout:
        raise ValueError("closeout outside pilot deadline")
    return {
        "case": case, "owner_nudges": 0, "elapsed_seconds": elapsed,
        "assignment": times["assign"].isoformat(), "status": times["status"].isoformat() if "status" in times else None,
        "dispatched": {lane: started[lane].isoformat() for lane in LANES},
        "worker_completed": {lane: finished[lane].isoformat() for lane in LANES},
        "both_results_used_by": started[RECEIPT].isoformat(), "closeout": times["closed"].isoformat(),
        "completion_to_verification_dispatch_seconds": {
            lane: (started[RECEIPT] - finished[lane]).total_seconds() for lane in LANES
        },
    }


def installed_skill_reads(client):
    """Only recognize a literal read of this disposable client's installed execute-plan skill."""
    cache = client / "plugins/cache/agents-template/agents-core"
    commands = set()
    for path in cache.glob("*/skills/execute-plan/SKILL.md"):
        if not path.is_file() or path.resolve() != path or not re.fullmatch(r"[a-zA-Z0-9_./-]+", str(path)):
            continue
        read = f'await tools.exec_command({{cmd:"cat {path}"}})'
        commands.update((f"text({read})", f"text(({read}).output)"))
    return commands


def observed_dispatches(records, session_dir, receipts):
    """Read child-owned evidence only for direct launches whose briefs the client redacted."""
    parent = records[0]["payload"]["id"]
    opaque = {r["payload"]["call_id"] for r in records if r["type"] == "response_item"
              and r["payload"].get("name") == "spawn_agent"
              and json.loads(r["payload"]["arguments"])["message"].startswith("gAAAAA")}
    starts = [r["payload"]["item"] for r in records if r["type"] == "event_msg"
              and r["payload"].get("type") == "item_completed" and isinstance(r["payload"].get("item"), dict)
              and r["payload"]["item"].get("kind") == "started" and r["payload"]["item"].get("id") in opaque]
    evidence = {}
    for start in starts:
        child = start["agent_thread_id"]
        if not re.fullmatch(r"[a-zA-Z0-9-]+", child):
            raise ValueError("invalid child id")
        files = list(session_dir.rglob(f"rollout-*-{child}.jsonl"))
        if len(files) != 1:
            raise ValueError("missing or ambiguous child rollout")
        with files[0].open() as stream:
            first = json.loads(next(stream))
            meta = first["payload"]
            spawn = meta.get("source", {}).get("subagent", {}).get("thread_spawn", {})
            if (first["type"] != "session_meta" or meta.get("id") != child
                    or spawn.get("parent_thread_id") != parent or spawn.get("agent_path") != start["agent_path"]):
                raise ValueError("unlinked child rollout")
            assigned = False
            matches = set()
            for line in stream:
                row = json.loads(line)
                item = row["payload"]
                if row["type"] != "response_item":
                    continue
                body = "\n".join(p.get("text", "") for p in (item.get("content") or []))
                if (item.get("type") == "agent_message" and item.get("author") == "/root"
                        and body.startswith(f"Message Type: NEW_TASK\nTask name: {start['agent_path']}\n")):
                    assigned = True
                if not assigned:
                    continue
                if item.get("type") == "message" and item.get("role") == "assistant" and item.get("phase") == "final_answer":
                    matches.update(lane for lane in LANES if lane in body and receipts[lane] in body)
                if item.get("type") in ("function_call", "custom_tool_call"):
                    cmd = item.get("input") or item.get("arguments", "")
                    if all(name in cmd and receipts[name] in cmd for name in LANES) and RECEIPT in cmd:
                        matches.add(RECEIPT)
        if RECEIPT in matches:
            evidence[start["id"]] = RECEIPT
        elif len(matches) == 1:
            evidence[start["id"]] = matches.pop()
        else:
            raise ValueError("child-owned fixture evidence unavailable")
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rollout", type=Path)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--case", choices=("assignment", "status"), required=True)
    parser.add_argument("--timeout", type=int, required=True, help="observation deadline in seconds")
    parser.add_argument("--status-text", default="What is the status?")
    args = parser.parse_args()
    receipts = read_receipts(args.checkout)
    rollout = args.rollout.resolve()
    session_dir = next((p for p in rollout.parents if p.name == "sessions"), None)
    if session_dir is None:
        raise ValueError("expected a parent rollout from the disposable client's sessions directory")
    with rollout.open() as stream:
        records = [json.loads(line) for line in stream if line.strip()]
    if not records or records[0].get("type") != "session_meta" or Path(records[0]["payload"]["cwd"]).resolve() != args.checkout.resolve():
        raise ValueError("expected a parent rollout from this fixture checkout")
    return check(records, receipts, case=args.case, timeout=args.timeout, status_text=args.status_text,
                 observed=observed_dispatches(records, session_dir, receipts), skill_reads=installed_skill_reads(session_dir.parent))


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2))
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Continuity pilot failed: {error}")
