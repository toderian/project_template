Peer: codex (model gpt-6.2-sol, effort medium), role reviewer, 2026-12-22T17:03:12

## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 13 (C:0 I:13 M:0)
1. [I] (diff) plugins/agents-core/hooks/block-dangerous-git.sh:714 — P1 literal command resolution was withdrawn. In an armed run, `tool=printf; $tool '%s\n' hello` still hits the variable-command refusal.
2. [I] (diff) plugins/agents-core/hooks/block-dangerous-git.sh:685 — P1 still refuses the read `x=$(gh api repos/o/r/pulls/5)` and treats `/merge` in a `gh api` header value as an endpoint.
3. [I] (diff) plugins/agents-core/hooks/block-dangerous-git.sh:592 — P1 still refuses quoted prose such as `python3 -c 'print("Example: import grants for setup")'`.
4. [I] (diff) plugins/agents-core/hooks/context-guard.sh:123 — In strict mode past budget, `git commit -m "Handoff: at task phase start TST-001 2"` falls through to the raw scan and is refused.
5. [I] (diff) plugins/agents-core/hooks/run-guard.sh:548 — A supervised run accepts `Run: BLOCKED owner-only: token budget: 2M spent` without asking once for `| reply:`. The test at hooks/tests/test-hooks.sh:2063 expects acceptance.
6. [I] (diff) plugins/agents-core/lib/pr_merge.py:634 — If push succeeds and PR creation fails, rerunning `at pr ready` runs a non-idempotent bump such as `echo x >> v.txt` again. The first push moved the bump commit into the excluded remote refs.
7. [I] (diff) plugins/agents-core/lib/pr_merge.py:455 — `at pr status --task TST-001 --wait 1` can spend 60 seconds per PR in `gh` before checking its deadline.
8. [I] (diff) plugins/agents-core/lib/peer.py:368 — Push and final reviews share an automatic-gate counter. Spending the push allowance can exhaust final’s allowance for the same task and repo.
9. [I] (diff) plugins/agents-core/lib/peer.py:374 — With default policy and an unchanged base, an exhausted gate refuses further dispatch without writing the cap note that the stop guard requires.
10. [I] (diff) plugins/agents-core/lib/at.py:748 — `at doctor` misses a direct contradiction such as `All pushes require owner approval.` under `## Autonomy and git`.
11. [I] (diff) plugins/agents-core/lib/lease.py:563 — A service with `"serve":"false"` returns success from `at lease take preview --for TST-001 --serve` and leaves a hold for a dead process. The trailing `:` masks failure. The `exit 7` fixture skips that tail.
12. [I] (diff) plugins/agents-core/lib/task_report.py:827 — Two armed sessions in one checkout both show the same `at job run` job. The lookup keys on repo alone.
13. [I] (diff) plugins/agents-core/lib/peer.py:828 — The generic reviewer severity prompt changes unrelated peer reviews. The final review brief already supplies its own severity rule.

## Evidence

- P1 replay explicitly fails the plan’s completion criterion. Plan line 251 and the run ledger record 4 of 175 Git refusals and 2 of 11 shell refusals recovered.
- P2 and P3 source includes coordinator readers, question-only Codex registration, scratch isolation, live waits and merge-only closeout. Live Codex question delivery remains unverified as specified.
- P4–P8 wiring includes ship validation and the push hook, review budgets, rulings and settings adoption, lease and landing changes, cross-ref reservations, and documented ready, wait, preview and handoff flows. Findings above identify where execution diverges.
- Traceability `delete` — The bump-preservation assertion at scripts/tests/test_pr_flow.py:456 repeats the same-layer refused-push retry check at line 360. Keep the partial-flow assertions for merge and existing PR wiring.
- `python3 -B scripts/build.py --check` and `git diff --check 6b7dd619..cac66cf3` passed. The head commit records pre-commit checks. No containing remote-tracking ref or open PR evidence was present.
- Execution worker — Run `bash scripts/tests/run-all.sh` at `cac66cf3`. Expected evidence is exit 0 with every listed suite passing.
- Consequence 1 — n/a: Stage 1 failed, so Stage 2 did not run.
- Consequence 2 — n/a: Stage 2 did not run.
- Consequence 3 — n/a: Stage 2 did not run.
- Consequence 4 — n/a: Stage 2 did not run.
- Consequence 5 — n/a: Stage 2 did not run.
- Consequence 6 — n/a: Stage 2 did not run.
