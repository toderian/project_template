## Status: DONE

Report: docs/_plans/_runs/codex-run-guard/architecture-review.md

## Verdict: PROCEED

The fixes below must go into the phase 1 and 2 briefs. Fix 1 is a real defect in the plan's own execution path.

### Scores
| Axis | Score | Delta | Evidence |
|---|---|---|---|
| Assumption audit | 2 | — | The helper's precedence ("Claude, else Codex") breaks when a Codex peer runs under Claude. `task_run.py:216` builds `run_env = dict(os.environ, …)` and scrubs nothing. A Codex peer started from this Claude session sees the parent's `CLAUDE_CODE_SESSION_ID` and `CODEX_SESSION_ID`. The helper would pick Claude's id, and `arm` would write the parent's marker. The plan's other facts check out against the code (see below). |
| Scope creep | 4 | — | The out list is tight. The `sup_ask.py` and `sup_workers.py` Claude-only reads stay out, which is right because their workers are Claude sessions. |
| Existing solutions | 4 | — | `--session ID` exists (`at.py:1510`). The hooks read the payload only (`run-guard.sh:44`, `context-guard.sh:30`). A Codex rollout fixture already exists, but the plan misses it (fix 3). |
| Minimalism | 4 | — | The helper is ≤ 10 lines and needs no new file. The `--watch` refusal is ≤ 5 lines. |
| Uncertainty | 3 | — | The undocumented `CODEX_SESSION_ID` risk is named. The null-`info` risk and the inherited-env risk are not. |
| **Composite** | **3.4** | — | |

### Answers to the brief
- **Plan facts about the code: right.**
  - `at.py:1509` reads `CLAUDE_CODE_SESSION_ID`.
  - `lease.py:70` and `:153` and `sup.py:295` read the same variable, as the plan says.
  - `last_context` calls `_usage_of`, which needs `"usage"` and `message`, so a rollout returns None.
  - `hooks.codex.json` already wires `run-guard.sh` on Stop and `context-guard.sh` on Pre/Post tool use.
- **Missed call sites.**
  - `sup_ask.py:73,93,115,134` and `sup_workers.py:1362` read `CLAUDE_CODE_SESSION_ID`. Leaving them out is correct.
  - `run_watch.py:59` `SESSION_ENV` and `peer.py:163` `CLAUDECODE` are fine as they are.
  - The `lease.py:153` effect is new: `lease clear` is refused inside any Codex session. That is intended, but the plan should say so.
  - The test scrub lists need `CODEX_SESSION_ID` added: `test_lease.py:14`, `test_sup_ask.py:24`, `test_sup_topics.py:60`, `test_sup_watch.py:49`, `test_sup_tick.py:54`, and the env cleanup in `test-at.sh`. Otherwise the suite fails when it runs inside Codex. That includes the peer implementer.
- **Helper home.** Put `session_id()` in `lease.py`, the leaf module with only stdlib imports. `at.py` and `sup.py` import it lazily. Do not put it in `at.py` or `sup_state`.
- **`--watch` refusal: right boundary.** Base the test on which variable supplied the id. After fix 1, "id came from `CODEX_SESSION_ID`" is a sound test.
- **Phase 2 parsing: correct for the quoted shape.**
  - The existing fixture's `token_count` event has `info.last_token_usage.input_tokens` = 240000 with `cached_input_tokens` 200000, so Codex `input_tokens` already includes the cached part. Do not add the cached figure.
  - The plan misses that real Codex emits `token_count` events with `info: null` (rate-limit-only). Skip those and keep reading backwards.
  - Add a cheap pre-filter on `'"token_count"'`, as `_usage_of` does with `'"usage"'`.
  - Autocompact can lower the figure. The plan already calls that harmless.

### Issues found
- The inherited-env collision from Assumption audit, which is the plan's own path. A Claude session dispatches `at peer run`, and the Codex peer arms with the wrong key.
- `scripts/tests/fixtures/transcripts/codex-rollout.jsonl` already exists (4 lines, valid shape). It is used at `test_sup_digest.py:220`, which asserts None, and at `test-hooks.sh:1236-1238`, which asserts fail-open. Both assertions flip in phase 2. The plan says "one fixture rollout of ≤ 10 lines" and does not mention either assertion.
- The stale prose is not in the plan's scope: the `last_context` docstring ("is in another format (a Codex rollout)"), the `context-guard.sh:17-18` header ("a Codex rollout"), and the `at.py:1522` message.
- `runtime-codex.md:51` also says "never `Run: HANDOFF`". The plan's "drops 'exits 3 here'" must cover that clause. `SKILL.md:221-229` already describes the budget generically.

### Required changes
1. Make the harness decision unambiguous. Either scrub the other harness's vars in `task_run.py` `run_env` (strip `CLAUDE_CODE_SESSION_ID` and `CLAUDECODE` for a Codex peer, `CODEX_SESSION_ID` and `CODEX_THREAD_ID` for a Claude one), or choose by `CODEX_THREAD_ID` first. Add `lib/task_run.py` to the phase 1 scope fence and a test of the Codex peer env. Do not rely on precedence alone.
2. Put the helper in `lease.py`, and name that in the plan.
3. Phase 2 must reuse the existing fixture and flip the two assertions: `test_sup_digest.py:220` becomes 240000, and `test-hooks.sh:1237` becomes "note written". Add one fixture line with `"info":null` after the real one, and a rollout with only null-`info` events gives None.
4. Add `CODEX_SESSION_ID` to every test env-scrub list named above, in the phase 1 scope fence.
5. Add the stale prose to the fences: the `last_context` docstring, the `context-guard.sh` header, the `at.py` usage and message, and `runtime-codex.md` "never HANDOFF".
6. In the risks, add: `lease clear` is now refused in Codex sessions; `AGENTS_LEASE_OWNER=1` remains the owner's escape.

Files read: `/home/vi/work/vitalii/repos/project_template/docs/_plans/codex-run-guard.md` and `/home/vi/work/vitalii/repos/project_template/plugins/agents-core/lib/{at,lease,sup,sup_digest,task_run,run_watch,peer}.py`.