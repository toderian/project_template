---
task: codex-task-continuity
task_file: docs/_plans/review-convergence.md
runtime: codex
mode: large
base_rev: 46d0158
work_mode: default-branch
---
# Codex task continuity on redmesh-dev

| Phase | Status | Work | Evidence |
|---|---|---|---|
| 1 | committed | Coordinator lifecycle, guard and worker routing | Native trace regressions, generated Stop hook fixtures and scripted role checks |
| 2 | committed | Interactive and headless CLI pilot evidence | [Pilot results, including failed and inconclusive runs](pilot.md) |
| 3 | blocked | Interactive VS Code extension pilot | This host exposes a bridge to the owner's VS Code client. An isolated extension host is required to send the test assignment and timed status question. |

This run covers the local follow-up introduced by `73a9769` plus an assignment-only pilot with zero status prompts. The additions in `46d0158` belong to the other machine. The integration baseline is template 1.23.1. Pilot scope is two harmless, independently verifiable files in temporary checkouts from RedMesh Hub `7802a58c2` and Infra `ac865e8a`.

The deadline was 240 seconds per interactive scenario. Status scenarios allowed one question after dispatch and before either worker finished. Assignment-only scenarios allowed zero follow-ups. The checker required two returned results, a separate verification worker, and a final response after its completion.

Independent review caught premature review of partial edits, false-positive pilot evidence and a misleading missing-session diagnostic. The revised checks cover exact output bytes, committed fixture state, status timing, terminal worker completion and in-turn waiting. A two-task guard fixture covers an owner-blocked task, its runnable sibling, explicit pause, resume and the outstanding owner decision. Existing scripted fixtures verify role permissions, required-peer preflight and resume from committed phases. Automatic recovery after a credit outage remains unverified.

The implementation and initial pilot landed locally in `c1ab6df`. Its complete repository gate passed 608 Python tests, 696 hook assertions, 670 CLI assertions and 33 release assertions. The installed Codex CLI smoke test passed on 0.172.0.

A separate disposable checkout ran the diagnostic commands against that CLI without a model call. The marketplace inventory listed the working plugin as installed and enabled. `at doctor --codex` found all seven role files. Moving the fixture's reviewer file away produced exit 1 and named `reviewer.toml`. Configuring Codex as the only required peer made `at peer status --from codex` exit 3 and identify the unavailable opposite provider. See the [interactive routing and capacity trials](pilot.md) for what the running clients actually exercised.

Pre-release review reproduced a premature stop when the coordinator declared one task blocked while a sibling phase was recorded as implementing, reviewing or fixing. The unsupervised Codex guard now returns the coordinator to the active phase. Pending phases can still depend on the same owner decision, and the guard retains its bounded fail-open behavior.

The guard reads phase records. A closeout worker can commit the final row before delivering its terminal result, so the coordinator must wait for that result before answering the owner. The continuity verifier rejects a trace that ends in this interval even when the files and committed row are correct. Hosted CI now runs the same deterministic continuity suite as the release gate.
