#!/usr/bin/env python3
"""`at ruling add|list`: the owner's standing answers, kept in the repository's `.agents/rulings.md`.

One ruling per line, appended only, so a merge conflict is resolved by keeping both lines. Where two rulings of a
class conflict, the later line wins. Not `Ruling:` lines (one run's state.md) nor the supervisor's instructions.md
(one machine's profile): neither lasts per repository."""
from __future__ import annotations

import argparse
import datetime
import re
import sys
from pathlib import Path

RELATIVE = Path(".agents") / "rulings.md"
HEADER = ("# Rulings\n\nStanding answers of the owner. Read with `at ruling list`, add with `at ruling add`; "
          "one per line, append only. Where two of a class conflict, the later one wins.\n\n")
KNOWN_CLASSES = ("fix-or-defer", "review-cap", "implementer", "branch", "lab", "preview", "speed", "run-order",
                 "push")
# The owner decides these each time: a recorded answer would let a later run authorise itself.
REFUSED_CLASSES = ("release", "deploy", "data-loss", "credentials", "merge")
NEVER_COVERED = ("Rulings never cover release, deploy, data loss, credentials or merge, and no tool reads a ruling "
                 "as permission.")
# the same subjects as stems, matched anywhere in the class or the text ("redeploy", "pr-merge", "emergency"):
# refusing a harmless ruling is cheaper than recording one of these
REFUSED_RE = re.compile(r"releas|deploy|data[ _-]?loss|delet|drop|wipe|destroy|purge|credential|secret|token|password|"
                        r"merg|force[ _-]?push", re.IGNORECASE)
CLASS_RE = re.compile(r"[a-z0-9-]+")
LINE_RE = re.compile(r'- \d{4}-\d\d-\d\d \[([a-z0-9-]+)\] (.*?)(?: \(from: [^()]*\))? — owner: "(.*)"')
ORIGIN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def _refused(cls: str, text: str) -> bool:
    return bool(REFUSED_RE.search(cls) or REFUSED_RE.search(text))


def read(root: Path) -> list[tuple[str, str, str]]:
    """(class, text, line) of every ruling in the file, in file order."""
    path = root / RELATIVE
    if not path.is_file():
        return []
    found = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = LINE_RE.fullmatch(line.rstrip())
        if match and not _refused(match[1], match[2]):
            found.append((match[1], match[2], line))
    return found


def add(root: Path, cls: str, text: str, quote: str, origin: str) -> int:
    text, quote = " ".join(text.split()), " ".join(quote.split())
    if not text or not quote or not CLASS_RE.fullmatch(cls) or cls != cls.strip("-"):
        print("at ruling add: needs a non-empty TEXT, a --class slug ([a-z0-9-]+) and --quote with the owner's words",
              file=sys.stderr)
        return 2
    if "— owner:" in text:
        print("at ruling add: TEXT must not contain `— owner:`; the owner's words go in --quote", file=sys.stderr)
        return 2
    if _refused(cls, text):
        print(f"at ruling add: a ruling never covers this class or text; the owner decides {', '.join(REFUSED_CLASSES)} "
              "each time and can grant such a thing with `at grant`", file=sys.stderr)
        return 2
    if not ORIGIN_RE.fullmatch(origin):
        print("at ruling add: --task is a task ID or run name", file=sys.stderr)
        return 2
    # only the latest of the class: saying an older answer again, after a different one, makes it win again
    if [t for c, t, _ in read(root) if c == cls][-1:] == [text]:
        print("already recorded")
        return 0
    line = f'- {datetime.date.today().isoformat()} [{cls}] {text} (from: {origin}) — owner: "{quote}"'
    path = root / RELATIVE
    if not path.resolve().is_relative_to(root.resolve()):
        print(f"at ruling add: {RELATIVE} links outside the repository; nothing written", file=sys.stderr)
        return 2
    path.parent.mkdir(parents=True, exist_ok=True)
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    with path.open("a", encoding="utf-8") as out:
        out.write((HEADER if not old else "" if old.endswith("\n") else "\n") + line + "\n")
    print(line)
    return 0


def configure(parser: argparse.ArgumentParser) -> None:
    parser.description = "Known classes: " + ", ".join(KNOWN_CLASSES) + " (any [a-z0-9-]+ slug is accepted)."
    sub = parser.add_subparsers(dest="action", required=True)
    p_add = sub.add_parser("add", help="record a ruling")
    p_add.add_argument("--class", dest="cls", required=True, help=", ".join(KNOWN_CLASSES))
    p_add.add_argument("--quote", required=True, help="the owner's own words")
    p_add.add_argument("--task", default="chat", help="the task or run the ruling came from (default: chat)")
    p_add.add_argument("text")
    p_list = sub.add_parser("list", help="print the rulings")
    p_list.add_argument("--class", dest="cls")


def main(args: argparse.Namespace, root: Path) -> int:
    if args.action == "add":
        return add(root, args.cls, args.text, args.quote, args.task)
    for cls, _, line in read(root):
        if args.cls in (None, cls):
            print(line)
    print(NEVER_COVERED)
    return 0
