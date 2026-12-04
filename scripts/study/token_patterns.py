#!/usr/bin/env python3
"""Count the token-economy patterns in Claude Code and Codex transcripts.

Reads transcript folders (defaults: ~/.claude/projects and ~/.codex/sessions) and prints, per period
and per task run, the counts behind the metrics S-1a, S-1b, S-2, S-3, S-4 and S-5:

  S-1a  wait or poll calls in a main thread
  S-1b  wait or poll calls per subagent that runs a check or job
  S-2   hand-saved subagent replies (a shell write or Write call into a `_runs/` folder)
  S-3   hand edits of `state.md` (strict: sed -i, redirect, inline python, Edit or Write; loose: any mention)
  S-4   characters of subagent reply entering the main context, split by verdict
  S-5   bytes loaded from `execute-plan` docs (skill body and files read from its folder)

Usage: token_patterns.py [--claude DIR] [--codex DIR] [--since YYYY-MM-DD] [--until YYYY-MM-DD]
                         [--only claude|codex] [--period day|week|month|all] [--runs] [--json]

Per-run rates use only run-attributed calls. A task run is the id in `_runs/<ID>/` paths. An event belongs to the last run id its thread named; a
subagent starts with the run id its parent had when it launched it. Events before any id sit under "-".
Heuristics, so counts are approximate; the regexes below are the definitions.
"""
import argparse
import datetime
import json
import os
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

RUN_ID = re.compile(r"_runs/([A-Za-z][A-Za-z0-9_.-]*\d[A-Za-z0-9_.-]*)/")
WAIT_CMD = re.compile(
    r"\bsleep\s+\d|\buntil\b[^\n]*\bdo\b|\bwhile\b[^\n]*\bsleep\b|\btail\s+(?:-\w*f|--follow)"
    r"|\b(?:wait|waitn|poll|next|step)\.sh\b|\bat\s+(?:run-guard|sup|task|job)\s+(?:watch|wait|wait-check)\b"
    r"|\bat\s+wait\b|\bgh\s+run\s+watch\b|\bgh\s+pr\s+checks\b[^\n]*--watch|\binotifywait\b"
)
WAIT_TOOLS = {"ScheduleWakeup", "Monitor", "TaskOutput", "wait", "sleep", "wait_agent"}
CHECK_CMD = re.compile(
    r"\b(?:pytest|unittest|jest|vitest|tsc|run-all\.sh|test-[\w-]+\.sh|npm\s+(?:run\s+)?test|make\s+test"
    r"|cargo\s+test|go\s+test|at\s+ledger\s+check)\b"
)
TARGET = re.compile(r"(?:cat\s*>>?|tee\s+(?:-a\s+)?|(?<![>\d&])>>?)\s*([^\s<|;&)]+)")
REPLY_NAME = re.compile(r"review|verdict|report|findings", re.I)
REPLY_BODY = re.compile(r"^\s*#*\s*(?:Status|Verdict)\s*:", re.I | re.M)
VERDICT = re.compile(r"^[\s#*>-]*Verdict\s*:\s*\**\s*([A-Za-z_]+)", re.I | re.M)
VERDICT_BUCKET = {"PASS": "PASS", "PASS_WITH_NITS": "PASS", "FAIL": "FAIL"}
INLINE_WRITE = re.compile(r"\bpython3?\b[\s\S]*(?:write_text|\.write\(|open\([^)]*['\"][wa]b?['\"])")
READ_DOC = re.compile(r"(?:^|[;&|(]\s*)(?:cat|head|tail|nl|sed\s+-n\s+\S+)\s+(?:-\S+\s+)*\S*execute-plan/[\w./-]+")
SKILL_BODY = "Base directory for this skill:"
HANDBACK = "<agent-message from="
STUB = "was delivered to you as a message"


def day_of(ts):
    return (ts or "")[:10] or "unknown"


def bucket(day, period):
    if period == "all" or day == "unknown":
        return "all"
    if period == "day":
        return day
    d = datetime.date.fromisoformat(day)
    if period == "month":
        return day[:7]
    iso = d.isocalendar()
    return "%d-W%02d" % (iso[0], iso[1])


def text_of(content):
    """Plain text of a message or tool_result content (string or list of blocks)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") in ("text", "input_text"))
    return ""


def is_state_path(path):
    return bool(path) and os.path.basename(path) == "state.md"


def reply_save(name, command):
    """True when a command or Write call hand-saves a subagent reply into a run folder."""
    targets = TARGET.findall(command) if name != "Write" else [command_path(command)]
    for t in targets:
        base = os.path.basename(t)
        if not base.endswith((".md", ".txt", ".json")) or base == "state.md":
            continue
        if "_runs/" not in command and "_runs/" not in t:
            continue
        if REPLY_NAME.search(base) or REPLY_BODY.search(command):
            return True
    return False


def command_path(blob):
    return blob.split("\n", 1)[0] if blob else ""


def state_edit(command):
    """Return (strict, redirect, loose) for one command string.

    strict = sed -i or inline python writing (the plan's definition); redirect = shell append or
    overwrite of state.md; loose = any mention."""
    if "state.md" not in command:
        return False, False, False
    strict = bool(re.search(r"sed\s+(?:-\w*i|--in-place)", command)) or bool(INLINE_WRITE.search(command))
    redirect = any(is_state_path(t) for t in TARGET.findall(command))
    return strict, redirect, True


class Counts:
    """Counters for one (period, run) cell."""

    def __init__(self):
        self.c = defaultdict(int)
        self.reply_chars = defaultdict(list)  # verdict -> [chars]
        self.check_subagents = set()
        self.docs = defaultdict(int)  # path -> bytes

    def add(self, key, n=1):
        self.c[key] += n


class Study:
    def __init__(self, period):
        self.period = period
        self.cells = defaultdict(Counts)  # (bucket, run) -> Counts
        self.sub_waits = defaultdict(lambda: [0, 0])  # (bucket, run, thread) -> [waits, check_calls]

    def cell(self, day, run):
        return self.cells[(bucket(day, self.period), run)]

    # ---- shared event handlers ----
    def tool_call(self, th, day, name, inp):
        """Count one tool call. th = dict(sub, run, last_wait, id). Returns the run id after this call."""
        text = ""
        if name in ("Bash", "exec"):
            text = inp.get("command") or inp.get("cmd") or inp.get("_raw") or ""
        elif name in ("Edit", "Write", "MultiEdit"):
            text = (inp.get("file_path") or "") + "\n" + (inp.get("content") or inp.get("new_string") or "")
        m = RUN_ID.findall(text)
        if m:
            th["run"] = m[-1]
        cell = self.cell(day, th["run"])
        is_wait = name in WAIT_TOOLS or bool(name in ("Bash", "exec") and WAIT_CMD.search(text))
        side = "sub" if th["sub"] else "main"
        if is_wait:
            cell.add("wait_calls_" + side)
            if name not in ("Bash", "exec"):
                cell.add("wait_tool_calls_" + side)
            if not th["last_wait"]:
                cell.add("wait_episodes_" + side)
        th["last_wait"] = is_wait
        if th["sub"]:
            key = (bucket(day, self.period), th["run"], th["id"])
            if is_wait:
                self.sub_waits[key][0] += 1
            if name in ("Bash", "exec") and CHECK_CMD.search(text):
                self.sub_waits[key][1] += 1
            return
        if name in ("Bash", "exec"):
            if reply_save(name, text):
                cell.add("saved_replies")
            strict, redirect, loose = state_edit(text)
            if strict:
                cell.add("state_edit_strict")
            if redirect:
                cell.add("state_edit_redirect")
            if loose:
                cell.add("state_edit_loose")
        elif name in ("Edit", "Write", "MultiEdit"):
            path = inp.get("file_path") or ""
            if is_state_path(path):
                cell.add("state_edit_strict")
                cell.add("state_edit_loose")
            elif name == "Write" and "_runs/" in path and reply_save("Write", text):
                cell.add("saved_replies")

    def reply(self, th, day, text):
        if not text or STUB in text[:400]:
            return
        m = VERDICT.search(text)
        verdict = VERDICT_BUCKET.get(m.group(1).upper(), "OTHER") if m else "NONE"
        self.cell(day, th["run"]).reply_chars[verdict].append(len(text))

    def doc_load(self, th, day, label, nbytes):
        cell = self.cell(day, th["run"])
        cell.docs[label] += nbytes
        cell.add("doc_loads")

    # ---- Claude Code ----
    def claude_file(self, path, sub, run0, agent_id, launches, since, until):
        th = {"sub": sub, "run": run0, "last_wait": False, "id": agent_id}
        pending = {}  # tool_use_id -> (kind, label)
        try:
            fh = open(path, encoding="utf-8", errors="replace")
        except OSError:
            return
        with fh:
            for line in fh:
                head = line[:40].replace(" ", "")
                if head.startswith('{"type":"') and not head.startswith(('{"type":"user"', '{"type":"assistant"')):
                    continue  # api blobs and bookkeeping rows are most of the bytes and carry nothing counted
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                day = day_of(d.get("timestamp"))
                if (since and day < since) or (until and day > until):
                    continue
                typ = d.get("type")
                msg = d.get("message") or {}
                content = msg.get("content")
                if typ == "assistant" and isinstance(content, list):
                    for b in content:
                        if not isinstance(b, dict) or b.get("type") != "tool_use":
                            continue
                        name, inp = b.get("name", ""), b.get("input") or {}
                        self.tool_call(th, day, name, inp)
                        if name == "Read" and "execute-plan/" in (inp.get("file_path") or ""):
                            pending[b.get("id")] = inp["file_path"][inp["file_path"].index("execute-plan/"):]
                        elif name == "Bash" and READ_DOC.search(inp.get("command", "")):
                            pending[b.get("id")] = "bash:execute-plan"
                elif typ == "user":
                    self.claude_user(d, th, day, content, pending, launches, sub)
        return th["run"]

    def claude_user(self, d, th, day, content, pending, launches, sub):
        if isinstance(content, str):
            if not sub and HANDBACK in content[:200]:
                self.reply(th, day, content)
            elif not sub and "<task-notification>" in content:
                m = re.search(r"<result>(.*?)</result>", content, re.S)
                if m:
                    self.reply(th, day, m.group(1))
            return
        if not isinstance(content, list):
            return
        body = text_of(content)
        if SKILL_BODY in body[:200] and "execute-plan" in body[:300]:
            self.doc_load(th, day, "skill:execute-plan", len(body.encode("utf-8")))
        if not sub and "<task-notification>" in body:
            m = re.search(r"<result>(.*?)</result>", body, re.S)
            if m:
                self.reply(th, day, m.group(1))
        for b in content:
            if not isinstance(b, dict) or b.get("type") != "tool_result":
                continue
            tur = d.get("toolUseResult")
            tid = b.get("tool_use_id")
            if isinstance(tur, dict) and tur.get("agentId") and not sub:
                if tur.get("status") == "async_launched":
                    launches[tur["agentId"]] = th["run"]
                elif tur.get("status") == "completed":
                    self.reply(th, day, text_of(b.get("content")))
            if tid in pending:
                label = pending.pop(tid)
                self.doc_load(th, day, label, len(text_of(b.get("content")).encode("utf-8")))

    def claude(self, root, since, until):
        files = sorted(Path(root).glob("*/*.jsonl"))
        launches = {}
        for f in files:  # main sessions first, so launches know their run
            self.claude_file(f, False, "-", f.stem, launches, since, until)
        for f in sorted(Path(root).glob("*/*/subagents/agent-*.jsonl")):
            aid = f.stem[len("agent-"):]
            self.claude_file(f, True, launches.get(aid, "-"), aid, launches, since, until)

    # ---- Codex ----
    def codex(self, root, since, until):
        for f in sorted(Path(root).glob("**/*.jsonl")):
            self.codex_file(f, since, until)

    def codex_file(self, path, since, until):
        th = {"sub": False, "run": "-", "last_wait": False, "id": path.stem}
        calls = {}
        try:
            fh = open(path, encoding="utf-8", errors="replace")
        except OSError:
            return
        with fh:
            for line in fh:
                if re.search(r'"type": ?"(?:token_usage_record|world_state|turn_context)"', line[:160]):
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                day = day_of(d.get("timestamp"))
                if (since and day < since) or (until and day > until):
                    continue
                p = d.get("payload") or {}
                typ = d.get("type")
                if typ == "session_meta":
                    src = p.get("source")
                    th["sub"] = isinstance(src, dict) and "subagent" in src
                elif typ == "response_item" and p.get("type") in ("function_call", "custom_tool_call"):
                    name = p.get("name", "")
                    raw = p.get("arguments") if p.get("type") == "function_call" else p.get("input")
                    if name == "exec":
                        self.tool_call(th, day, "exec", {"_raw": raw or ""})
                        if READ_DOC.search(raw or ""):
                            calls[p.get("call_id")] = True
                    else:
                        self.tool_call(th, day, name, {})
                elif typ == "response_item" and p.get("type") == "custom_tool_call_output":
                    if calls.pop(p.get("call_id"), None):
                        self.doc_load(th, day, "codex:execute-plan", len(text_of(p.get("output")).encode("utf-8")))
                elif typ == "event_msg" and p.get("type") == "task_complete" and th["sub"]:
                    # The reply text the parent receives is not readable in the parent transcript;
                    # the child's final message is the best available stand-in.
                    self.reply(th, day, p.get("last_agent_message") or "")

    # ---- output ----
    def summary(self):
        per = defaultdict(lambda: {"runs": set(), "c": defaultdict(int), "r": defaultdict(list), "docs": defaultdict(int),
                                   "subs": 0, "sub_waits": 0, "c_run": defaultdict(int)})
        for (b, run), c in self.cells.items():
            s = per[b]
            if run != "-":
                s["runs"].add(run)
                for k, v in c.c.items():
                    s["c_run"][k] += v
            for k, v in c.c.items():
                s["c"][k] += v
            for k, v in c.reply_chars.items():
                s["r"][k].extend(v)
            for k, v in c.docs.items():
                s["docs"][k] += v
        for (b, run, th), (waits, checks) in self.sub_waits.items():
            if waits or checks:
                per[b]["subs"] += 1
                per[b]["sub_waits"] += waits
        result = {}
        for b, s in sorted(per.items()):
            n = len(s["runs"]) or 1
            allr = [x for v in s["r"].values() for x in v]
            result[b] = {
                "task_runs": len(s["runs"]),
                "wait_calls_main": s["c"]["wait_calls_main"],
                "wait_calls_main_per_run": round(s["c_run"]["wait_calls_main"] / n, 2),
                "wait_tool_calls_main": s["c"]["wait_tool_calls_main"],
                "wait_episodes_main": s["c"]["wait_episodes_main"],
                "wait_calls_sub": s["c"]["wait_calls_sub"],
                "check_subagents": s["subs"],
                "wait_calls_per_check_subagent": round(s["sub_waits"] / s["subs"], 2) if s["subs"] else 0,
                "saved_replies": s["c"]["saved_replies"],
                "saved_replies_per_run": round(s["c_run"]["saved_replies"] / n, 2),
                "state_edit_strict": s["c"]["state_edit_strict"],
                "state_edit_strict_per_run": round(s["c_run"]["state_edit_strict"] / n, 2),
                "state_edit_redirect": s["c"]["state_edit_redirect"],
                "state_edit_loose": s["c"]["state_edit_loose"],
                "replies": len(allr),
                "reply_chars_by_verdict": {
                    k: {"n": len(v), "mean": round(statistics.mean(v)), "median": round(statistics.median(v))}
                    for k, v in sorted(s["r"].items())
                },
                "doc_loads": s["c"]["doc_loads"],
                "doc_bytes": dict(sorted(s["docs"].items())),
                "doc_bytes_total": sum(s["docs"].values()),
            }
        return result

    def per_run(self):
        runs = defaultdict(lambda: defaultdict(int))
        for (b, run), c in self.cells.items():
            if run == "-":
                continue
            for k in ("wait_calls_main", "saved_replies", "state_edit_strict", "doc_loads"):
                runs[(b, run)][k] += c.c[k]
            runs[(b, run)]["replies"] += sum(len(v) for v in c.reply_chars.values())
        return {"%s/%s" % k: dict(v) for k, v in sorted(runs.items())}


def render(summary, runs, show_runs):
    lines = []
    for b, s in summary.items():
        lines.append("== %s: %d task runs" % (b, s["task_runs"]))
        lines.append("S-1a wait/poll calls main: %d (%.2f per run on run-attributed calls, %d episodes, %d non-Bash tool calls)" % (
            s["wait_calls_main"], s["wait_calls_main_per_run"], s["wait_episodes_main"], s["wait_tool_calls_main"]))
        lines.append("S-1b wait/poll calls per check subagent: %.2f (%d subagents, %d sub calls)" % (
            s["wait_calls_per_check_subagent"], s["check_subagents"], s["wait_calls_sub"]))
        lines.append("S-2  hand-saved replies: %d (%.2f per run)" % (s["saved_replies"], s["saved_replies_per_run"]))
        lines.append("S-3  state.md edits: strict %d (%.2f per run), redirect %d, loose %d" % (
            s["state_edit_strict"], s["state_edit_strict_per_run"], s["state_edit_redirect"], s["state_edit_loose"]))
        lines.append("S-4  replies %d; chars by verdict:" % s["replies"])
        for k, v in s["reply_chars_by_verdict"].items():
            lines.append("       %-10s n=%d mean=%d median=%d" % (k, v["n"], v["mean"], v["median"]))
        lines.append("S-5  execute-plan loads %d, bytes %d %s" % (s["doc_loads"], s["doc_bytes_total"], s["doc_bytes"]))
    if show_runs:
        lines.append("== per run (period/run: counts)")
        lines.extend("%s %s" % (k, v) for k, v in runs.items())
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--claude", default="~/.claude/projects", help="Claude Code projects folder")
    ap.add_argument("--codex", default="~/.codex/sessions", help="Codex sessions folder")
    ap.add_argument("--since", help="first day, YYYY-MM-DD")
    ap.add_argument("--until", help="last day, YYYY-MM-DD")
    ap.add_argument("--only", choices=("claude", "codex"), help="read one harness only")
    ap.add_argument("--period", choices=("day", "week", "month", "all"), default="all")
    ap.add_argument("--runs", action="store_true", help="also print the per task run table")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    st = Study(a.period)
    claude, codex = Path(a.claude).expanduser(), Path(a.codex).expanduser()
    if claude.is_dir() and a.only != "codex":
        st.claude(claude, a.since, a.until)
    if codex.is_dir() and a.only != "claude":
        st.codex(codex, a.since, a.until)
    summary, runs = st.summary(), st.per_run()
    if a.json:
        print(json.dumps({"periods": summary, "runs": runs}, indent=1))
    else:
        print(render(summary, runs, a.runs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
