"""Claude transcript boundary metrics for an already verified scripted dispatch."""
from collections import defaultdict
from dataclasses import dataclass
from itertools import groupby


def counter(value):
    return value if type(value) is int and value >= 0 else None


def identifier(value):
    return value if isinstance(value, str) and value.strip() else None


@dataclass(frozen=True)
class Entry:
    when: object
    uuid: str
    parent: str | None
    kind: str
    request: tuple | None = None
    trigger: str | None = None
    before: int | None = None
    after: int | None = None


class ClaudeCompactions:
    """Keep structural metadata only. The caller verifies the transcript location and response owners."""

    def __init__(self):
        self.entries = defaultdict(dict)
        self.excluded = defaultdict(set)
        self.uncertain = set()
        self.roles = {}
        self.inputs = {}

    def invalidate(self, event):
        self.uncertain.add(event["id"])

    def confirm(self, dispatch, key, input_tokens):
        self.inputs[dispatch, key] = counter(input_tokens)

    def observe(self, event, row, when, start, end, on_branch=True):
        kind = row.get("type")
        if kind not in ("system", "assistant", "user", "attachment", "progress"):
            return
        boundary = kind == "system" and row.get("subtype") == "compact_boundary"
        uuid = identifier(row.get("uuid"))
        dispatch = event["id"]
        if when is not None and not start <= when <= end:
            if when < start and uuid:
                self.excluded[dispatch].add(uuid)
            return
        if (boundary or kind == "assistant") and (
                not row.get("sessionId") or not row.get("cwd") or row.get("isSidechain") is None):
            self.invalidate(event)
        if (not on_branch or row.get("sessionId") != event["claude_session_id"] or row.get("cwd") != event["dispatch_cwd"]
                or row.get("isSidechain") is not False or row.get("agentId")):
            if uuid:
                self.excluded[dispatch].add(uuid)
            return
        if when is None or uuid is None:
            if boundary or kind == "assistant":
                self.invalidate(event)
            return
        parent = identifier(row.get("parentUuid"))
        if boundary:
            meta = row.get("compactMetadata")
            meta = meta if isinstance(meta, dict) else {}
            trigger = meta.get("trigger")
            trigger = trigger if trigger in ("auto", "manual") else None
            entry = Entry(when, uuid, parent, "boundary", trigger=trigger,
                          before=counter(meta.get("preTokens")), after=counter(meta.get("postTokens")))
        else:
            request = None
            message = row.get("message")
            api_error = row.get("isApiErrorMessage") is True
            if kind == "assistant" and isinstance(message, dict) and message.get("model") == "<synthetic>" and not api_error:
                kind = "structural"
            if kind == "assistant" and not api_error and isinstance(message, dict) and message.get("role") == "assistant":
                mid, rid = identifier(message.get("id")), identifier(row.get("requestId"))
                if mid and rid:
                    request = (mid, rid)
            entry = Entry(when, uuid, parent, kind, request=request)
        self.roles[dispatch] = event.get("role") or "unknown"
        old = self.entries[dispatch].setdefault(uuid, entry)
        if old != entry:
            if boundary:
                self.entries[dispatch][uuid] = entry
            self.excluded[dispatch].add(uuid)
            self.invalidate(event)

    def _samples(self, dispatch, entries):
        # A timestamp alone cannot establish that a restored response descends from
        # this boundary. Follow only explicit parentUuid edges through owned rows.
        excluded = self.excluded[dispatch]
        active = None
        descendants = set()
        seen_requests = set()
        next_inputs = {}
        for _, group in groupby(sorted(entries, key=lambda e: e.when), key=lambda e: e.when):
            batch = list(group)
            boundaries = [e for e in batch if e.kind == "boundary"]
            assistants = [e for e in batch if e.kind == "assistant"]
            if boundaries:
                active = boundaries[0] if len(boundaries) == 1 and not assistants else None
                descendants = {active.uuid} if active else set()
            elif active and assistants:
                first = assistants[0]
                if (first.request and first.request not in seen_requests
                        and all(e.request == first.request and e.uuid not in excluded for e in assistants)
                        and any(e.parent in descendants for e in assistants)):
                    next_inputs[active.uuid] = self.inputs.get((dispatch, first.request))
                active = None  # An unverified first response cannot be replaced by a later one.
            if active:
                # Same-time peer rows can have ambiguous order; accept edges whose
                # parent was already established before this batch.
                descendants.update({e.uuid for e in batch if e.parent in descendants and e.uuid not in excluded})
            seen_requests.update(e.request for e in assistants if e.request)
        return next_inputs

    def lines(self):
        claims = defaultdict(list)
        for dispatch, rows in self.entries.items():
            markers = [entry for entry in rows.values() if entry.kind == "boundary"]
            if not markers:
                continue
            ambiguous_markers = any(entry.uuid in self.excluded[dispatch] for entry in markers)
            samples = {} if dispatch in self.uncertain or ambiguous_markers else self._samples(
                dispatch, rows.values())
            for entry in markers:
                claims[entry.uuid].append((dispatch, entry, samples.get(entry.uuid)))
        lines = []
        ambiguous = 0
        for owners in sorted(claims.values(), key=lambda owners: (owners[0][1].when, owners[0][1].uuid)):
            dispatch, entry, next_input = owners[0]
            if len(owners) != 1 or entry.uuid in self.excluded[dispatch]:
                ambiguous += 1
                continue
            before, after, actual = ("unknown" if x is None else str(x) for x in
                                     (entry.before, entry.after, next_input))
            lines.append(f"Claude compaction ({self.roles[dispatch]}, {entry.trigger or 'unknown trigger'}): "
                         f"boundary-reported context {before} tokens before, {after} tokens after; "
                         f"next request input {actual} tokens.")
        if ambiguous:
            lines.append(f"Claude compaction measurements unknown for {ambiguous} ambiguous boundary ID(s).")
        if not claims:
            lines.append("Claude compaction measurements unknown (no verified boundary).")
        return lines
