Peer: codex (model gpt-6-sol, effort default, cyber daybreak_blue), role plan-critic, 2026-11-30T15:13:39

## Status: DONE_WITH_CONCERNS
## Verdict: REVISE

### Scores

| Axis | Score | Delta | Evidence |
|---|---:|:---:|---|
| Assumption audit | 2 | — | [PreToolUse agent type was observed](docs/meta/2026-11-26-supervisor-facts.md:67); no statusLine `session_id` fixture or observation found. |
| Scope creep | 3 | — | All six phases address stated run costs or owner visibility, though Phase 6 is separable. |
| Existing solutions | 3 | — | [BLOCKED handling](plugins/agents-core/hooks/run-guard.sh:180), [notification tests](plugins/agents-core/hooks/tests/test-hooks.sh:986), and [`lease run`](plugins/agents-core/lib/lease.py:185) exist. |
| Minimalism | 2 | — | Phase 2 adds `task_status.py` without explaining why existing [run-guard status](plugins/agents-core/lib/at.py:1460) cannot serve the read path; no phase has a `Shape:` ceiling. |
| Uncertainty | 1 | — | Phase 3 promises automatic HANDOFF, but [watcher restarts dead sessions](plugins/agents-core/lib/run_watch.py:479); proposed checks omit watcher behavior. |
| **Composite** | **2.2** | **—** | |

### Issues found

- **Blocking:** Phase 3 says `--watch` starts a fresh session after HANDOFF. Current watcher waits while session is alive and resumes the *same* session when dead ([`run_watch.py`](plugins/agents-core/lib/run_watch.py:479), [restart](plugins/agents-core/lib/run_watch.py:515)). Plan specifies neither transition to a fresh session nor a watcher test.
- **Blocking:** Context send-back happens once per session; plan then lets a second `WAITING` stop through without requiring HANDOFF ([Phase 3](docs/_plans/run-cost-and-owner-signal.md:121)). This does not establish goal of staying within budget. Existing [five-send-back escape](plugins/agents-core/hooks/run-guard.sh:192) also needs an explicit outcome.
- **Blocking:** Phase 4 calls reviewer writes “fenced,” but reviewers retain `Bash` ([reviewer.md](plugins/agents-core/agents/reviewer.md:5)); proposed PreToolUse check covers `Write`, and `_runs/**` is broader than designated report path. Prompt fallback cannot enforce that fence.
- [Order](docs/_plans/run-cost-and-owner-signal.md:218) incorrectly says Phases 1, 2, 4, and 5 touch different files: 1/2/4/5 all name `execute-plan/SKILL.md`; 1/2 share `at.py`; 4/6 share review text.
- Phase 4 checks file existence but not that report is substantive or matches its verdict block. “Read only the verdict block” can miss findings in the saved report ([plan](docs/_plans/run-cost-and-owner-signal.md:166)).
- Phase 5 omits lease TTL choice despite [`lease run` defaulting to 30 minutes](plugins/agents-core/lib/lease.py:225) for jobs described as ~1h45.

### Required changes

1. Specify and test HANDOFF transition for watched and unwatched sessions, including live-session behavior and budget enforcement after the first send-back.
2. Make reviewer report boundary enforceable across available write paths; define exact-path validation and substantive report checks.
3. Correct phase overlap and commit order. Add `Shape:` expectations, including files intended to shrink and rough code-line ceilings.
4. Add evidence or a fixture for statusLine `session_id`; test watcher HANDOFF and long-job lease behavior.

## Status: DONE_WITH_CONCERNS
## Architecture verdict: REVISE
## Blocking findings: 3 — watched HANDOFF; budget bypass; reviewer write fence.
## Required plan changes: Resolve four items above before re-review.
