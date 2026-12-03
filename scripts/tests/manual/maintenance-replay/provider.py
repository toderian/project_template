#!/usr/bin/env python3
"""Offline fixture for a single greeting task. Reject any unexpected role, prompt or provider."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

root = Path.cwd()
trace = Path(os.environ["BENCH_TRACE"])
role = os.environ["AT_TASK_ROLE"]
provider = Path(sys.argv[0]).name
args = sys.argv[1:]


def log(**fields):
    with trace.open("a") as out:
        print(json.dumps(dict(provider=provider, role=role, **fields), sort_keys=True), file=out)
if role == "capability-check":
    if provider == "codex" and args == ["mcp", "list", "--json"]:
        log(kind="capability")
        print("[]")
    elif provider == "claude" and args[0] == "--restricted" and args[-2:] == ["sandbox", "status"]:
        log(kind="capability")
        print('{"enabled":false}')
    else:
        sys.exit("unexpected capability query")
    sys.exit(0)
if provider == "codex":
    assert args[0] == "exec" and args[-1] == "-"
    prompt = sys.stdin.read()
    assert args[args.index("-m") + 1] == "fixture-codex" and 'model_reasoning_effort="medium"' in args
elif provider == "claude":
    assert args[0] == "-p" and args[args.index("--model") + 1] == "fixture-claude" and args[args.index("--effort") + 1] == "medium"
    prompt = args[args.index("--append-system-prompt") + 1] + args[1]
else:
    sys.exit("unexpected provider")
file = root / "locales/fr.json"
phase = root / "docs/tasks_manager/_runs/TST-003/phase-1"


def sha(data):
    return hashlib.sha256(data).hexdigest()
raw = file.read_bytes()
catalog = json.loads(raw)
source = json.loads(subprocess.check_output(["git", "show", os.environ["BENCH_BASE"] + ":locales/fr.json"]))
expected = source | {"greeting": "Salut {name}"}
typed_staged = os.environ.get("BENCH_STAGED_CHECK") == "1"
finding = ("locales/fr.json:1 — unmet criterion: translation-catalog-v1 rejects non-string greeting in the staged catalog"
           if typed_staged else "locales/fr.json:1 — unmet criterion: placeholder-preservation-v1 greeting lost {name}")
stage = "final" if "Review the completed execution" in prompt else "phase"
assert provider == ("claude" if stage == "final" else os.environ["BENCH_NATIVE"])
event = dict(kind="dispatch", input_argument_utf8_bytes=len(prompt.encode()), source_blob_sha256=sha(raw), stage=stage)
if role == "implementer":
    assert stage == "phase" and "Brief:" in prompt
    brief = (phase/"brief.md").read_bytes()
    event["brief_file_bytes_read"] = len(brief)
    if "Fix round" in prompt:
        match = re.search(r"Open findings: ([^ ]+/findings-1.md) —", prompt)
        assert match
        wave = (root/match[1]).read_bytes()
        line = re.search(r"^1\. \[C\] \{(F-[0-9a-f]{12})\} (.*)  \(from both\)$", wave.decode(), re.M)
        assert line and line[2] == finding and catalog == (source | {"greeting": "Salut"})
        event.update(kind_of_work="repair", finding_id=line[1], finding_sha256=sha(wave))
        file.write_text(json.dumps(expected, ensure_ascii=False, indent=2) + "\n")
    else:
        assert catalog == source
        event.update(kind_of_work="initial")
        file.write_text(json.dumps(source | {"greeting": "Salut"}, ensure_ascii=False, indent=2) + "\n")
    reply = "## Status: DONE\n## Summary: Updated French greeting."
elif role == "reviewer":
    if stage == "final":
        # Capture the actual final candidate in Git and verify it against the acceptance oracle.
        assert "committed" in (phase.parent/"state.md").read_text()
        assert json.loads(subprocess.check_output(["git", "show", "HEAD:locales/fr.json"])) == expected
        event.update(reviewed_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                     kind_of_work="final")
    else:
        assert "Stage: both" in prompt
        # The phase reviewer sees the actual staged candidate, independently of the writer.
        staged = subprocess.check_output(["git", "show", ":locales/fr.json"])
        if typed_staged:
            sys.path.insert(0, os.environ["BENCH_LIB"])
            from task_provider_profile import eligible_content
            mode = subprocess.check_output(["git", "ls-files", "--stage", "--", "locales/fr.json"], text=True).split()[0]
            assert mode == "100644"
            typed_pass = eligible_content(False, mode, staged)
            event.update(observed_check_kind="translation-catalog-v1", staged_check_pass=typed_pass)
            if not typed_pass:
                assert json.loads(staged)["greeting"] == 42 and json.loads(raw)["greeting"] == "Salut"
            else:
                assert staged == raw and json.loads(staged) == expected
        else:
            assert staged == raw
        event.update(kind_of_work="review", reviewed_blob=subprocess.check_output(["git", "rev-parse", ":locales/fr.json"], text=True).strip())
    passed = typed_pass if typed_staged and stage == "phase" else catalog == expected
    assert passed or (catalog == (source | {"greeting": "Salut"}) and stage == "phase")
    reply = "## Status: DONE\n" + ("## Verdict: PASS\n## Findings: 0" if passed else "## Verdict: FAIL\n## Findings: 1 (C:1 I:0 M:0)\n1. [C] " + finding)
    event["verdict"] = "pass" if passed else "fail"
else:
    sys.exit("unexpected role")
log(**event)
session = args[args.index("--resume") + 1] if "--resume" in args else str(uuid.uuid4())
if provider == "claude":
    print(json.dumps(dict(type="result", session_id=session, result=reply, modelUsage={"fixture-claude": {}}, effort="medium")))
else:
    Path(args[args.index("-o") + 1]).write_text(reply)
    print("OpenAI Codex v0.0.0\n--------\nmodel: fixture-codex\nreasoning effort: medium\nsession id: " + session + "\n--------\n", file=sys.stderr)
