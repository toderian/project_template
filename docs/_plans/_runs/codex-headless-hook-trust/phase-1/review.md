## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:1 M:1)
1. [I] CHANGELOG.md:9-10: the entry says headless `codex exec` "printed `Hook failed … hook approval required` on every event". The implementer's own live probe disproves this. `live-no-flag.log` has 0 `hook:` lines and no approval text, and the `state.md` note says those lines came from an interactive session. Owner-facing release notes would describe the wrong symptom and hide the real danger: guards skipped silently. Fix: "skipped every hook silently, guards included".
2. [M] plugins/agents-core/skills/subagent-protocol/references/peer-check.md:122: the plan asked for a clause at both line 49 and the implementer section near line 120. The diff adds one only at 49-51. That sentence says "Codex also runs with…" in general terms, so it covers the implementer too. Still, the writable-implementer line at 122 mentions `--yolo` alone. A reader who checks only the implementer section misses the flag. Acceptable as is; an optional one-word addition would close it.

## Evidence
- Checklist, task_run.py: the flag sits right after `--yolo` at task_run.py:260-261. The comment is accurate: headless exec has no prompt, so every hook would be skipped. It does not repeat the plan's "this repo's own code" reasoning, which is fine because the CHANGELOG states the wider scope.
- Checklist, tests: test-at.sh:1034 and test_task_run.py:153 match the substring `--yolo --dangerously-bypass-hook-trust -o`. Removing the flag or reordering it fails both. `unittest test_task_run.py` passes here (OK).
- Checklist, fixtures: fake-peer.py and fake-harness.py only check `argv[:1]=="exec"` and use `index("-C"/"-o")`. Neither rejects unknown flags. Only the fake-peer docstring changed, which is correct.
- Checklist, docs: runtime-codex.md:67 names the flag and "without the interactive `/hooks` review". peer-check.md:50-51 says an interactive Codex still needs `/hooks`. Both acceptance doc criteria are met.
- Checklist, CHANGELOG: the entry is under `## Unreleased`, not a numbered patch version. This is fine, because the version heading is set by hand at release.
- Grep for other codex argv: `"exec"` and `--yolo` across plugins/, scripts/ and README show task_run.py:260 is the only codex argv builder. peer.py reaches it through Harness, and the other hits are prose. Nothing was missed.
- Deviation: sound. `live-no-flag.log` has 0 `hook:` lines, and the force push ran. `live-flag.log` shows the bypass warnings, the SessionStart/UserPromptSubmit hooks, and `BLOCKED: 'git push --force origin main'` at lines 30, 35 and 42. The plan's grep for `hook approval required` would give 0 with or without the flag, so the guard probe is the stronger check. Weak point: the probe ran raw `codex exec`, not `at peer run`. The argv tests cover that equivalence.
- Size: +22/-4, code net +3. This matches the Shape line (+1 argv item plus a comment; docs ≤ 6 lines). No flags.
- Consequences 1: n/a, no signature changed. `Harness.run` callers (task run driver, peer.py) gain only the flag.
- Consequences 2: n/a, no new helper relied on.
- Consequences 3: newly reachable path: every enabled hook runs unreviewed (user `~/.codex/hooks.json`, other plugins, repo `.codex` hooks). The plan accepts this as a risk, and the CHANGELOG states it.
- Consequences 4: no other headless codex dispatch exists (grep above). Interactive sessions are out of scope.
- Consequences 5: if a later Codex drops the flag, exec exits 2 and the peer run fails loudly. The pinned `EXPECT_CODEX_VERSION` covers this. Nothing is persisted silently.
- Consequences 6: the test fails if the flag is removed, misspelled or moved away from `--yolo … -o`.

Report: docs/_plans/_runs/codex-headless-hook-trust/phase-1/review.md