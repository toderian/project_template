#!/usr/bin/env python3
"""Stand-in for `oc-glm run --format json` used by test_oc_glm.py; it never calls a provider.

FAKE_GLM picks the outcome: ok (default), empty (no text), reject (a denied tool call on stderr), quota (a 429
error event, exit 1). Each call appends one JSON line (argv and the env keys the driver sets) to FAKE_GLM_CALLS.
An implementer (`--agent implementer`) writes src/phase<AT_TASK_PHASE>.py under --dir.
"""
import json, os, pathlib, sys

argv = sys.argv[1:]
scenario = os.environ.get("FAKE_GLM", "ok")
with open(os.environ["FAKE_GLM_CALLS"], "a") as fh:
    fh.write(json.dumps({"argv": argv, "disable_project": os.environ.get("OPENCODE_DISABLE_PROJECT_CONFIG"),
                         "permission": os.environ.get("OPENCODE_PERMISSION"),
                         "key": "ZHIPU_API_KEY" in os.environ}) + "\n")
agent = argv[argv.index("--agent") + 1]
session = "ses_fake0123456789abcdef"


def emit(kind, **part):
    print(json.dumps({"type": kind, "timestamp": 1, "sessionID": session, "part": dict(type=kind, **part)}))


def step(text=None, tokens=(100, 10, 5, 50)):
    emit("step_start")
    if text:
        emit("text", text=text)
    i, o, r, c = tokens
    emit("step_finish", reason="stop", cost=0,
         tokens={"total": i + o + r, "input": i, "output": o, "reasoning": r, "cache": {"read": c, "write": 0}})


if scenario == "quota":
    print(json.dumps({"type": "error", "sessionID": session,
                      "error": {"name": "APIError", "data": {"message": "Rate limit reached", "statusCode": 429}}}))
    sys.exit(1)
if agent == "implementer" and scenario != "empty":
    src = pathlib.Path(argv[argv.index("--dir") + 1]) / "src"
    src.mkdir(exist_ok=True)
    with (src / f"phase{os.environ.get('AT_TASK_PHASE', '0')}.py").open("a") as fh:
        fh.write("glm work\n")
if scenario == "reject":
    print("! permission requested: bash (git push origin main); auto-rejecting", file=sys.stderr)
step("Let me look at the brief first.")
if scenario == "empty":
    step()
elif agent == "implementer":
    step("Done.\n\n## Status: DONE\n## Summary: wrote src/phase.py")
else:
    step("## Status: DONE\n## Verdict: PASS\n## Findings: 0 (C:0 I:0 M:0)")
