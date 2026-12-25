## Status: DONE
## Verdict: PASS
## Findings: 3 (C:0 I:1 M:2)
1. [I] (diff) plugins/agents-core/skills/dispatch-first/SKILL.md:72 — brief template says write to a file only above 20 lines, but line 57 now applies the 15-line cap: a thread returning an 18-line result as instructed is refused and asked again; lower the figure to 15.
2. [M] (diff) docs/_plans/_runs/context-growth/phase-5/report.md:20 — "Why a long reply passed before" does not say that no `Report:` path condition played a part, which the plan and brief name as a candidate to settle.
3. [M] (diff) plugins/agents-core/skills/subagent-protocol/SKILL.md:72 — the cap bullet no longer says the short form is status, verdict and `Saved:`, so for role types only the hook message (require-subagent-status.sh:127) lists its parts.

## Evidence
Checklist, numbered as in the prompt. Line numbers without a file are in `plugins/agents-core/hooks/require-subagent-status.sh`.

1. Met, apart from finding 2. The removed `cap_check` lines in the diff confirm it: return on no armed run, warn without saving on `stop_hook_active`, return on no agent id or failed write. No agent type was exempt.
2. Met. The numbers 1500 and 15 are unchanged (line 37). The role-type refusal text is unchanged (lines 127, 121). See finding 3.
3. Met by reading. `reply_dir` (59-74) covers armed runs and dispatch-first (session file or git default). `save_reply` writes with `jq -j` and never overwrites. Unlisted types get "the answer, counts" with no status line (130). The send-back happens once, through the marker (119, 96-101).
4. Met. All second-stop paths (96-101, 117, 176-179) exit 0. An unarmed session with the mode off gets no file and no output (66, 91-92). A short reply returns early (116). No agent id fails at line 80. An id with `/` or `..` now counts as none (34), which no known harness sends.
5. Met. The scope is stated once in `subagent-protocol` (69-74) and once in `dispatch-first` (57). `dispatch-details.md` covers save locations only, and the cap stays defined only in `subagent-protocol`.
6. Met. Both hooks use `hooks/lib/dispatch-on.sh`. The environment list, entrypoint test, session-id pattern, session directory and precedence match the removed `dispatch-mode.sh` code. A missing or broken helper makes `dispatch-mode.sh` exit 0 (line 23-24) and leaves the other hook capping armed sessions only (14, 63).
7. Met. It saves to `.local/threads/` only when `git check-ignore` accepts the file, else to `replies/` in the guard directory (67-73). A failed `mkdir`, write or marker returns 0, so the reply passes whole.
8. Met. `cap_pass` runs on the marker path (98), with a status line (171 to 117) and without one (177).
9. Met. The new block has each mode listed under "Test first". The armed-only mode is covered by the existing `cap:` cases at test-hooks.sh:1261-1281. Tests map to rows of the report's test plan.
10. Met. The seven files are inside the fence. `SKILL.md` sizes are 16574 and 7342 by the implementer's `wc -m`. The size table flags nothing.

- Simplicity: no finding. One helper with two callers, and `save_reply` and `cap_pass` each serve more than one path.
- Not checked: no command was run (read-only tools). The test counts, `build.py --check` and the `wc -m` figures are the implementer's claims. `run-all.sh` is still deferred.

Report: docs/_plans/_runs/context-growth/phase-5/review-spec.md