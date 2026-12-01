---
task: review-convergence
task_file: docs/_plans/review-convergence.md
runtime: codex
mode: large
mode_reason: eight approved phases across runner, policy, roles and supervisor
base_rev: 5a909b8b6a7391b37cb723316f86a3f2802454f8
branch: master
work_mode: same-branch
autonomy: L1
current_phase: 8
updated: 2026-12-01
---
# Run ledger — downstream agent orchestration and bounded reviews

| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |
|---|---|---|---|---|---|---|---|---|
| 1 | committed | — | PASS | PASS | see review | 0 | c02cdaf6d404 | runner |
| 2 | committed | — | PASS | PASS | see review | 0 | c02cdaf6d404 | runner, roles |
| 3 | committed | — | PASS | PASS | see review | 0 | c02cdaf6d404 | policy, integration |
| 4 | committed | — | PASS | PASS | see review | 0 | c02cdaf6d404 | runner, policy, integration |
| 5 | committed | — | PASS | PASS | see review | 0 | c02cdaf6d404 | roles |
| 6 | committed | — | PASS | PASS | see review | 0 | c02cdaf6d404 | operations |
| 7 | committed | — | PASS | PASS | see review | 0 | c02cdaf6d404 | operations, policy, runner |
| 8 | committed | — | PASS | PASS | see review | 0 | c02cdaf6d404 | operations, integration |

Related phases shared worker assignments. Per-phase dispatch counts were not measured for this template implementation. Counts for isolated pilot cases are reported separately.

## Evidence and decisions

- Phase 1. Baseline fake-harness replay dispatched three extra final reviewers after success, and twelve extra calls at an exhausted gate. Current regression fixtures assert zero additional calls in both cases. Run ownership is exclusive, completed receipts survive restarts, and a final-fix interruption charges one wave across recovery.
- Phase 2. Quality-only changes preserve previously satisfied perspectives. Both fake CLI adapters detect a new security regression introduced in a repair. Required behavior checks remain blocking at the cap.
- Phase 3. Native policy preview and scripted execution resolve checkout and hub rules at pinned revisions. A missing required peer blocks before model dispatch. A fresh scripted task mapped to an external checkout directs the caller to its native worker.
- Phase 4. Phase-only reviews cannot close unrelated whole-task acceptance. A final repair resolves policy over the repaired range. Required push receipts bind passing review to content, provider, target and remote. Native and scripted repair paths share allowances. A successor preserves consumed waves and rulings. Standalone plan slugs use their own run tree without creating a task ledger.
- Phase 5. The execution worker owns checks, recording, authorized commits and closeout. Runtime policy distinguishes Claude tool allowlists, read-only Codex reviewers, and isolated binary validation. Native workflow still relies on the harness exposing worker identity and enforcing its configured permissions. A persisted Codex parent dispatched a child in the pilot. Unsupported isolation produces a preflight blocker. Role selection and effort recommendations are in [the Codex runtime guide](../../../../plugins/agents-core/skills/execute-plan/references/runtime-codex.md).
- Phase 6. Worktree readiness precedes acquisition of scarce resources. Landing requires legacy or project obligations, checks each sibling's receipts, verifies the prospective integration tree and rechecks pins under the landing lease.
- Phase 7. Archive reports preserve repo-qualified commit and evidence references. Dispatch and wait intervals retain their scope, provider usage coverage and duration. Elapsed and cumulative reviewer time have separate denominators.
- Phase 8. Three disposable documentation tasks landed locally. One strict RedMesh pack exercised separate Claude spec and quality reviews and a Codex final peer. Infra exercised both an unseeded plan-only run and a seeded scripted run. Sixteen shadow decisions were stable on replay. Both native parent/child traces attributed inspection to the child and detected the seeded late defect. A scripted replay issued zero extra calls after three initial calls. [Full pilot report](../../../meta/review-convergence-pilot.md)

Independent review found false phase-to-final promotion, missing push enforcement, foreign-checkout routing, interrupted final repair, stale post-repair policy, omitted legacy peer evidence at landing, single-sibling archive loss, stale integration evidence and native reservation/role gaps. Runtime, operations and role reviewers passed their scoped rechecks. Checks included concurrent callers, changed signatures, actual filesystem permissions and worker attribution. No open blocking review findings remained at integration.

Decision: integrate the mutually dependent Python entry points, generated roles, hook configuration and regression fixtures as one tested local code commit. Record its SHA here in a separate documentation commit. The user authorized disposable downstream trials. Original downstream worktrees were outside the write scope.

Verification: build and full repository suite passed, including live Codex role installation and release mechanics in temporary repositories. See the commit verification below. Production cost, elapsed time savings and escape rates require representative downstream workloads and follow-up observation. The disposable doc pilots cover functional convergence. Release, publication and downstream rollout remain with maintainers.

Implementation commit `c02cdaf6d40411cf1a0428aab50fcf35ed7e8aa1` passed the installed pre-commit gate. It ran 591 Python tests, 681 hook assertions, 697 CLI assertions with the historical RedMesh migration enabled, and 33 release assertions in throwaway repositories. Codex 0.172.0 validated 76 skills, 10 policies and seven roles. Six optional migration cases require historical clones absent at the configured paths.
