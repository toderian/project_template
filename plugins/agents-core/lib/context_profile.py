"""`at context`: what filled the context of one Claude Code session, read from its transcript.

Main chain only. Tokens come from the usage of the API calls; what grew between two calls is split over the sources
that wrote text in between, by their character count. The output names tools, commands, extensions and skills and
never quotes the transcript.
"""
from __future__ import annotations

import collections
import json
import os
import re
import statistics
import subprocess
import sys
from pathlib import Path

from sup_digest import _context_of  # lib/sup_digest.py: the context of one API call
from task_usage_compaction import counter  # lib/task_usage_compaction.py: a non-negative int, else None

IMAGE_CHARS = 9000  # an image weighed as this much text
# Record types that can matter. A line that opens with any other "type" is skipped unparsed: request blobs run to
# megabytes each. Conversation lines open with "parentUuid" and are always parsed.
WANTED = {b"user", b"assistant", b"attachment", b"system"}
LEADING_TYPE = re.compile(rb'\{\s*"type"\s*:\s*"([^"]*)"')
HIDDEN_ATTACHMENTS = {"prompt_snapshot", "deferred_tools_record", "thinking_drop", "credential_org",
                      "command_permissions"}  # recorded in the transcript, not sent as context
WITH_SUBCOMMAND = {"at", "cargo", "claude", "codex", "docker", "gh", "git", "kubectl", "npm", "pnpm", "systemctl", "uv"}
SAFE_WORD = re.compile(r"[A-Za-z0-9_.+-]{1,40}")
# The only shell text the command word is read from: blanks, separators, comments and words whose quoting is plain.
# Anything else (backslash, backtick, `$(`, a redirect, an open quote) ends the reading as "(other)".
SHELL = re.compile(r"""(?P<blank>[ \t\r]+|\#[^\n]*)
                      |(?P<end>&&|;|\n)
                      |(?P<word>(?:[^\s;&|<>()"'`\\$\#]|'[^']*'|"[^"`\\$]*"|\$\w+|\$\{\w+\})+)""", re.X)
ENDS_WORD = re.compile(r"[\s;&|<>)]|$")


def _words(command: str):
    """The plain words of a command and None at each separator; stops at the first thing it cannot read."""
    at = 0
    while m := SHELL.match(command, at):
        at = m.end()
        if m["word"]:
            if not ENDS_WORD.match(command, at):
                return  # part of a longer word that cannot be read
            yield m["word"]
        elif m["end"]:
            yield None


def command_word(command: str) -> str:
    """`git log`, `pytest`, `python3 -m`: the program of a shell command, never an argument or a value."""
    words = _words(command)
    for word in words:
        if word is None or re.match(r"[A-Za-z_]\w*\+?=", word):
            continue
        if word in ("cd", "set", "source", "export"):
            while next(words, None) is not None:
                pass
        elif word == "timeout" and re.fullmatch(r"\d+[smh]?", next(words, None) or ""):
            continue
        else:
            break
    else:
        return "(other)"
    name = word.rsplit("/", 1)[-1]
    if not (re.fullmatch(r"[A-Za-z0-9_.+/~-]+", word) and SAFE_WORD.fullmatch(name)):
        return "(other)"
    second = next(words, None) or ""
    if name in WITH_SUBCOMMAND and re.fullmatch(r"[a-z][a-z-]{0,20}", second):
        return f"{name} {second}"
    if name in ("python", "python3") and second in ("-m", "-c"):
        return f"{name} {second}"
    return name


def _label(name: str, args: dict) -> str:
    if name == "Skill":
        return f"Skill:{args.get('skill')}"
    if name in ("Agent", "Task"):
        return f"Agent:{args.get('subagent_type') or 'general'}"
    if name.startswith("mcp__"):
        return "mcp:" + name.split("__")[1]
    return name


def _result_size(content) -> tuple[int, int]:
    """(characters, images) of a tool result."""
    if isinstance(content, str):
        return len(content), 0
    blocks = [b for b in content or [] if isinstance(b, dict)]
    chars = sum(len(b.get("text") or "") for b in blocks) + 200 * sum(b.get("type") == "tool_reference" for b in blocks)
    return chars, sum(b.get("type") == "image" for b in blocks)


def _records(path):
    with open(path, "rb") as fh:
        for line in fh:
            kind = LEADING_TYPE.match(line)
            if kind and kind.group(1) not in WANTED:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue  # a line cut by a live writer
            if isinstance(record, dict) and not record.get("isSidechain"):
                yield record


def _segment(trigger=None, pre=None, post=None) -> dict:
    return {"trigger": trigger, "pre": pre, "post": post, "first": None, "max": 0, "prompts": 0, "notifications": 0,
            "calls": 0, "images": 0, "sources": collections.Counter()}


def analyze(path) -> dict:
    segments = [_segment()]
    sources = collections.Counter()  # label -> context tokens added
    commands, command_chars = collections.Counter(), collections.Counter()
    reads, read_chars = collections.Counter(), collections.Counter()
    tools = {}  # tool_use id -> (label, input)
    pending = collections.Counter()  # label -> characters added since the last API call
    seen, skills = set(), []
    last_context = None
    last_output = 0

    def arrived(content, kind: str):
        """A prompt or task notification (text or content blocks): count it and weigh it."""
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        text = content if isinstance(content, str) else "".join(str(b.get("text") or "") for b in blocks)
        label = "prompts"
        if kind == "task-notification":
            segments[-1]["notifications"] += 1
            used = re.search(r"<tool-use-id>([^<]+)</tool-use-id>", text)
            label = tools.get(used.group(1), ("task notifications",))[0] if used else "task notifications"
        elif kind == "human":
            segments[-1]["prompts"] += 1
        pending[label] += len(text) + IMAGE_CHARS * sum(b.get("type") == "image" for b in blocks)

    for record in _records(path):
        kind = record.get("type")
        message = record.get("message") or {}
        if kind == "system" and record.get("subtype") == "compact_boundary":
            meta = record.get("compactMetadata") or {}
            segments.append(_segment(meta.get("trigger"), counter(meta.get("preTokens")), counter(meta.get("postTokens"))))
            last_context, skills = None, []
            pending.clear()
        elif kind == "attachment":
            item = record.get("attachment") or {}
            what = item.get("type")
            if what == "queued_command":
                origin = (item.get("origin") or {}).get("kind") or item.get("commandMode")
                arrived(item.get("prompt") or "", "human" if origin == "prompt" else origin)
                continue
            if what == "invoked_skills" and item.get("skills"):  # an empty one may follow the list
                skills = [(str(s.get("name")), len(s.get("content") or ""),
                           "for compaction; use Read" in (s.get("content") or "")[-200:])
                          for s in item["skills"]]
            body = item.get("content")
            if what == "file" and isinstance(body, dict) and body.get("type") == "image":
                pending["attachments"] += IMAGE_CHARS
            elif what == "hook_success":
                pending["attachments"] += len(str(item.get("content") or ""))
            elif what not in HIDDEN_ATTACHMENTS:
                pending["attachments"] += len(json.dumps(item))
        elif kind == "assistant":
            for block in message.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    args = block.get("input") or {}
                    tools[block.get("id")] = (_label(str(block.get("name")), args), args)
            usage, key = message.get("usage") or {}, message.get("id")
            context = _context_of(usage)
            if not context or key in seen:
                continue  # one line per content block, all with the same usage
            seen.add(key)
            segment = segments[-1]
            segment["calls"] += 1
            segment["first"] = segment["first"] or context
            segment["max"] = max(segment["max"], context)
            total = sum(pending.values())
            if last_context is not None and total and (grown := context - last_context - last_output) > 0:
                for label, chars in pending.items():
                    sources[label] += grown * chars / total
                    segment["sources"][label] += grown * chars / total
            pending.clear()
            last_context, last_output = context, usage.get("output_tokens") or 0
        elif kind == "user":
            content = message.get("content")
            blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
            results = [b for b in blocks if b.get("type") == "tool_result"]
            for block in results:
                label, args = tools.get(block.get("tool_use_id"), ("(unknown tool)", {}))
                chars, images = _result_size(block.get("content"))
                pending[label] += chars + images * IMAGE_CHARS
                segments[-1]["images"] += images
                if label == "Bash":
                    word = command_word(str(args.get("command") or ""))
                    commands[word] += 1
                    command_chars[word] += chars
                elif label == "Read":
                    suffix = Path(str(args.get("file_path") or "")).suffix[1:].lower()
                    suffix = suffix if re.fullmatch(r"[a-z0-9]{1,8}", suffix) else "(other)"
                    reads[suffix] += 1
                    read_chars[suffix] += chars + images * IMAGE_CHARS
            if results or record.get("isCompactSummary"):
                continue
            text = content if isinstance(content, str) else "".join(str(b.get("text") or "") for b in blocks)
            if record.get("isMeta"):
                # a loaded skill's text arrives as a meta message that names its tool call
                pending[tools.get(record.get("sourceToolUseID"), ("attachments",))[0]] += len(text)
                continue
            origin = (record.get("origin") or {}).get("kind")
            if not origin:  # older transcripts carry no origin
                start = text.lstrip()
                if start.startswith("<task-notification"):
                    origin = "task-notification"
                elif start and not start.startswith(("<", "[Request interrupted", "This session is being continued")):
                    origin = "human"
            arrived(content if isinstance(content, str) else blocks, origin)

    return {"segments": segments, "sources": sources, "commands": commands, "command_chars": command_chars,
            "reads": reads, "read_chars": read_chars, "skills": skills}


def _k(n) -> str:
    return "-" if n is None else f"{n / 1000:.0f}k" if n >= 1000 else f"{n:.0f}"


def _spread(values: list) -> str:
    values = [v for v in values if v is not None]
    return f"median {_k(statistics.median(values))}, min {_k(min(values))}, max {_k(max(values))}" if values else "-"


def _rows(title: str, rows: list, limit: int) -> list[str]:
    """A titled table cut to `limit` rows, the cut ones counted."""
    shown = rows[:limit]
    more = [f"  (+{len(rows) - limit} more)"] if len(rows) > limit else []
    return [title, *shown, *more] if rows else []


def render(profile: dict, name: str, segments: bool = False, detail: bool = False) -> list[str]:
    segs, sources = profile["segments"], profile["sources"]
    after = segs[1:]
    triggers = collections.Counter(s["trigger"] or "unknown" for s in after)
    prompts = [s["prompts"] for s in segs]
    out = [f"transcript: {name}",
           f"api calls {sum(s['calls'] for s in segs)}, owner prompts {sum(prompts)}, task notifications "
           f"{sum(s['notifications'] for s in segs)}, images read {sum(s['images'] for s in segs)}, "
           f"largest context {_k(max(s['max'] for s in segs))}",
           f"compactions {len(after)}" + (" (" + ", ".join(f"{t} {n}" for t, n in sorted(triggers.items())) + ")"
                                          if after else "")]
    if after:
        out += [f"  tokens before: {_spread([s['pre'] for s in after])}",
                f"  tokens after: {_spread([s['post'] for s in after])}",
                f"  first context after: {_spread([s['first'] for s in after])}"]
    out.append(f"owner prompts per segment ({len(segs)}): " + " ".join(map(str, prompts[-30:]))
               + (" (last 30)" if len(prompts) > 30 else ""))
    total = sum(sources.values())
    out += _rows("context added, by source:",
                 [f"  {_k(v):>6} {100 * v / total:3.0f}%  {label}" for label, v in sources.most_common()], 8)
    skills = sorted(profile["skills"], key=lambda s: -s[1])
    out += _rows("skills re-attached at the last compaction (characters):",
                 [f"  {size:>6}  {skill}{'  CUT at 20,000' if cut else ''}" for skill, size, cut in skills], 6)
    if segments:
        out.append("segments: trigger before>after | first > max context | prompts, notifications, calls, images | top")
        for i, s in enumerate(segs, 1):
            top = ", ".join(f"{label} {_k(v)}" for label, v in s["sources"].most_common(3))
            out.append(f"  {i:3d} {s['trigger'] or 'start'} {_k(s['pre'])}>{_k(s['post'])} | {_k(s['first'])} > "
                       f"{_k(s['max'])} | p{s['prompts']} n{s['notifications']} a{s['calls']} i{s['images']} | {top}")
    if detail:
        for title, counts, chars in (("Bash output by command word (characters, calls):",
                                      profile["commands"], profile["command_chars"]),
                                     ("Read results by extension (characters, calls):",
                                      profile["reads"], profile["read_chars"])):
            out += _rows(title, [f"  {_k(v):>6} {counts[w]:5d}  {w}" for w, v in chars.most_common()], 20)
    return out


def projects_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def newest_transcript() -> Path | None:
    """The newest transcript of this checkout: of the current directory or of the repository root above it."""
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
    found = [p for place in {os.getcwd(), top} if place
             for p in (projects_dir() / re.sub(r"[^A-Za-z0-9]", "-", place)).glob("*.jsonl")]
    return max(found, key=lambda p: p.stat().st_mtime, default=None)


def main(transcript: str | None, session: str | None, segments: bool, detail: bool) -> int:
    if transcript:
        path = Path(transcript)
    elif session:
        import sup_workers  # lib/sup_workers.py, next to this file
        path = sup_workers.transcript(session)  # None for a malformed id
    else:
        path = newest_transcript()
    try:
        profile = analyze(path) if path else None
    except OSError:
        profile = None
    if not profile or not any(s["calls"] for s in profile["segments"]):
        print("at: context: no Claude Code transcript with API calls found", file=sys.stderr)
        return 3
    print("\n".join(render(profile, path.name, segments, detail)))
    return 0
