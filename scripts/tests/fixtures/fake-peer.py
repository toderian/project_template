#!/usr/bin/env python3
"""Stand-in for `claude` / `codex` in the `at peer` tests (test-at.sh copies it under both names).

Recognises the argv shapes `at peer run` produces (codex: the permission-profile probe
`sandbox ... -P NAME`, then `exec ... -o FILE -` with a read-only profile, brief on stdin; claude: `-p <brief> --output-format json ...`). Each call appends
`<cli>|depth=<AT_PEER_DEPTH>|<argv>[|fenced]` to FAKE_PEER_CALLS. FAKE_PEER picks the behaviour:
  ok         a review with a FAIL verdict, one critical finding listed twice and one minor
  pass       a clean review: `## Verdict: PASS`, no findings
  ptags      P1/P2 tagged findings (bold) under a `## Findings: 2 (C:1 I:1)` header
  mismatch   header says 3 (C:2 I:1), the list holds one parsable line
  bare       a reply with no status block and no verdict, even when reminded
  movehead   an `ok` review, after committing in the repo (HEAD moves during the review)
  critic     a plan-critic reply (`## Plan verdict: REVISE`)
  no-status  no status block until the reminder arrives (second call)
  empty      an empty reply
  error      exit 1 with a login error on stderr
  hang       sleep 5 s (use with --timeout 1)
  implement  writes impl.txt in the repo, replies with a DONE status block
  implcommit as implement, then commits (HEAD moves)
  implneeds  an implementer reply with `## Status: NEEDS_CONTEXT`, no edits
"""
import json, os, pathlib, sys, time
argv = sys.argv[1:]
if argv[:3] == ["mcp", "list", "--json"]:
    print("[]"); sys.exit(0)
if argv[:1] == ["sandbox"] and "-P" in argv:  # the permission-profile probe: its command writes `probe` in the cwd
    pathlib.Path("probe").write_text("ok"); sys.exit(0)
if argv[-2:] == ["sandbox", "status"]:
    print('{"enabled":true,"strictMode":true}'); sys.exit(0)

codex = argv[:1] == ["exec"]
prompt = sys.stdin.read() if codex else argv[argv.index("-p") + 1]
checkout = next(("|" + ln.split(",")[0] for ln in prompt.splitlines() if ln.startswith("Code checkout: ")), "")
with pathlib.Path(os.environ["FAKE_PEER_CALLS"]).open("a") as fh:
    fh.write(f"{'codex' if codex else 'claude'}|depth={os.environ.get('AT_PEER_DEPTH', '')}|{' '.join(a.splitlines()[0] if a else a for a in argv)}{'|fenced' if 'Scope fence: read-only' in prompt else ''}{'|implfenced' if 'do not commit, push' in prompt else ''}{checkout}\n")
scenario = os.environ.get("FAKE_PEER", "ok")
if scenario == "hang":
    time.sleep(5)
if scenario == "error":
    sys.stderr.write("error: not logged in\nrun the login command first\n"); sys.exit(1)
if scenario == "movehead" and codex:
    import subprocess
    subprocess.run(["git", "-C", argv[argv.index("-C") + 1], "-c", "user.name=t", "-c", "user.email=t@t",
                    "commit", "-q", "--allow-empty", "-m", "moved"], check=True)
if scenario in ("implement", "implcommit"):
    import subprocess
    repo = pathlib.Path(argv[argv.index("-C") + 1]) if codex else pathlib.Path.cwd()
    (repo / "impl.txt").write_text("done\n")
    if scenario == "implcommit":
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "add", "impl.txt"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t",
                        "commit", "-q", "-m", "peer commit"], check=True)
finding = "1. [C] src/a.py:3 — unchecked input reaches the shell"
if scenario == "empty":
    reply = ""
elif scenario == "bare":
    reply = "looks fine"
elif scenario == "no-status" and "missing the report block" not in prompt:
    reply = "Looks wrong to me."
elif scenario == "pass":
    reply = "## Status: DONE\n## Verdict: PASS\n## Findings: 0"
elif scenario == "ptags":
    reply = ("## Status: DONE_WITH_CONCERNS\n## Verdict: FAIL\n## Findings: 2 (C:1 I:1)\n"
             "1. **[P1]** [file:590](a.py#L590) — unchecked input\n2. **[P2]** [file:9](a.py#L9) — missing guard")
elif scenario == "mismatch":
    reply = ("## Status: DONE_WITH_CONCERNS\n## Verdict: FAIL\n## Findings: 3 (C:2 I:1)\n"
             "1. [C] a.py:1 — one\nthe other two are in prose")
elif scenario in ("implement", "implcommit"):
    reply = "## Status: DONE\n## Summary: wrote impl.txt"
elif scenario == "implneeds":
    reply = "## Status: NEEDS_CONTEXT\n## Summary: which file?"
elif scenario == "critic":
    reply = "## Status: DONE_WITH_CONCERNS\n## Plan verdict: REVISE\n## Findings\n1. [I] plan.md:9 — phase 2 has no check"
else:
    reply = (f"{finding}\n\n## Status: DONE_WITH_CONCERNS\n## Verdict: FAIL\n## Findings\n{finding}\n"
             "2. [M] src/a.py:9 — name shadows a builtin")
if codex:
    pathlib.Path(argv[argv.index("-o") + 1]).write_text(reply)
else:
    print(json.dumps({"type": "result", "result": reply, "session_id": "s-1", "total_cost_usd": 0.01}))
