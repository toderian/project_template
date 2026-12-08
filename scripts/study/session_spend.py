#!/usr/bin/env python3
"""Per agent type cache spend and the 5 min / 1 h cache verdict, from Claude Code transcripts.

Reads ~/.claude/projects (or --claude DIR). Main threads are <project>/<session>.jsonl; subagents are
<project>/<session>/subagents/agent-*.jsonl with the agent type in the sibling agent-*.meta.json.

Per agent type, over its turns (usage counted once per message id):
  N  cache writes on turns that are not gap turns, in tokens
  X  context (cache reads + cache writes) on gap turns: the first turn after a 5-60 min idle gap
  A gap over 60 min costs a full write on either card, so it counts in N.
Cost units: input x1, 5m write x1.25, 1h write x2.0, read x0.1, output x5.
Cost on 5 min is 1.25 (N + X); on 1 h it is 2.0 N + 0.1 X; the 1 h cache wins when X / N > 0.65.

Verdict: the card is on 1 h when at least half its writes are 1 h writes, on 5 min when none are, and
"1h set but writes are 5m" in between. A 5 min card moves to 1 h at X / N >= 0.75 over >= 20 runs;
a 1 h card moves back below 0.5. Agent types with "review" in the name are independent judges
(never resumed) and never qualify.

Usage: session_spend.py [--claude DIR] [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--repo TEXT] [--json]
--since defaults to 30 days ago. --repo keeps project folders whose name contains TEXT.
"""
import argparse
import datetime
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

GAP_MIN, GAP_MAX = 5 * 60, 60 * 60
MIN_RUNS, UP, DOWN = 20, 0.75, 0.5


def parse_ts(ts):
    try:
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def turns(path):
    """One (first_ts, last_ts, usage) per message id, usage from the id's last line, in file order."""
    by_id, order = {}, []
    try:
        fh = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return []
    with fh:
        for line in fh:
            if '"usage"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            msg = d.get("message") or {}
            usage, ts = msg.get("usage"), parse_ts(d.get("timestamp"))
            if d.get("type") != "assistant" or not isinstance(usage, dict) or ts is None:
                continue
            key = msg.get("id") or d.get("uuid")
            if key not in by_id:
                by_id[key] = [ts, ts, usage, d["timestamp"][:10]]
                order.append(key)
            else:
                by_id[key][1:3] = [ts, usage]
    return [by_id[k] for k in order]


def split_usage(u):
    cc = u.get("cache_creation") or {}
    w1, w5 = cc.get("ephemeral_1h_input_tokens") or 0, cc.get("ephemeral_5m_input_tokens") or 0
    if not cc:
        w5 = u.get("cache_creation_input_tokens") or 0
    return u.get("input_tokens") or 0, w5, w1, u.get("cache_read_input_tokens") or 0, u.get("output_tokens") or 0


class Agent:
    def __init__(self):
        self.runs = self.n = self.x = self.w1 = self.w5 = 0
        self.cost = 0.0
        self.ctx, self.days = [], defaultdict(float)

    def add_file(self, rows, since, until):
        prev, used = None, False
        for first, last, usage, day in rows:
            gap = first - prev if prev is not None else 0
            prev = last
            if (since and day < since) or (until and day > until):
                continue
            used = True
            inp, w5, w1, rd, out = split_usage(usage)
            if GAP_MIN <= gap <= GAP_MAX:
                self.x += rd + w5 + w1
            else:
                self.n += w5 + w1
            self.w5, self.w1 = self.w5 + w5, self.w1 + w1
            units = inp + 1.25 * w5 + 2.0 * w1 + 0.1 * rd + 5 * out
            self.cost += units
            self.days[day] += units
            self.ctx.append(inp + rd + w5 + w1)
        self.runs += used

    def ratio(self):
        return self.x / self.n if self.n else (float("inf") if self.x else 0.0)

    def verdict(self, name):
        writes = self.w1 + self.w5
        share = self.w1 / writes if writes else 0.0
        if share >= 0.5:
            return "move to 5m" if self.ratio() < DOWN else "keep 1h"
        if share > 0:
            return "1h set but writes are 5m"
        if "review" not in name and self.runs >= MIN_RUNS and self.ratio() >= UP:
            return "move to 1h"
        return "keep 5m"


def collect(root, since, until, repo):
    agents, main = defaultdict(Agent), Agent()
    for proj in sorted(p for p in Path(root).iterdir() if p.is_dir() and (not repo or repo in p.name)):
        for f in sorted(proj.glob("*.jsonl")):
            main.add_file(turns(f), since, until)
        for f in sorted(proj.glob("*/subagents/agent-*.jsonl")):
            try:
                kind = json.loads(f.with_suffix(".meta.json").read_text()).get("agentType") or "unknown"
            except (OSError, ValueError):
                kind = "unknown"
            agents[kind].add_file(turns(f), since, until)
    return agents, main


def summary(agents, main):
    rows = {}
    for name, a in sorted(agents.items()):
        rows[name] = {"runs": a.runs, "cost": round(a.cost), "N": a.n, "X": a.x,
                      "X/N": None if a.ratio() == float("inf") else round(a.ratio(), 2),
                      "writes_1h": a.w1, "writes_5m": a.w5, "verdict": a.verdict(name)}
    days = main.days or {}
    rows["(main thread)"] = {"sessions": main.runs, "context_median": round(statistics.median(main.ctx)) if main.ctx else 0,
                             "cost_per_active_day": round(sum(days.values()) / len(days)) if days else 0}
    return rows


def render(rows):
    lines = []
    for name, r in rows.items():
        lines.append("%-40s %s" % (name, "  ".join("%s=%s" % kv for kv in r.items())))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--claude", default="~/.claude/projects", help="Claude Code projects folder")
    ap.add_argument("--since", help="first day, YYYY-MM-DD (default: 30 days ago)")
    ap.add_argument("--until", help="last day, YYYY-MM-DD")
    ap.add_argument("--repo", help="keep project folders whose name contains this text")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    since = a.since or (datetime.date.today() - datetime.timedelta(days=30)).isoformat()
    root = Path(a.claude).expanduser()
    if not root.is_dir():
        print("session_spend: no such folder: %s" % root, file=sys.stderr)
        return 1
    rows = summary(*collect(root, since, a.until, a.repo))
    print(json.dumps(rows, indent=1) if a.json else render(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
