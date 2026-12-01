# Local execution plan for subagent dispatch

Status: implemented locally. Baseline: `46d0158`, template 1.23.1. Implement in the marketplace checkout on this machine using disposable fixture repos. The parent roadmap retains the downstream pilots and their acceptance criteria. [Parent roadmap](review-convergence.md) · [Findings and provenance](../meta/2026-12-01-agent-orchestration-profile.md)

## 1. Fix Codex review attribution first

The local trace verifier accepted a child whose sole tool event was the parent’s replayed spawn. The live canary makes a separate check for an exec call, so the synthetic result establishes a verifier defect but does not invalidate the historical pilot verdict.

- Add a failing replay to the existing trace tests. Cover a parent call copied into the child, a child with only coordination events, an unrelated child, and a genuine child-owned fixture inspection repeated in the log.
- Preserve call identity and child ownership through parsing. Credit each attributable inspection once. Where the format gives insufficient evidence, report the inspection as unverified. Keep checks for unexpected parent actions and preserve Claude and scripted trace support.
- Exercise the live canary’s attribution decision with recorded synthetic inputs. An unrelated shell command cannot establish that the reviewer read the fixture. The positive case must tie the child’s action to the fixture and retain the expected and observed word counts.

**Accept when** replay alone fails, a genuine inspection passes, and replaying the input gives the same count. Run `python3 scripts/tests/test_review_trace.py`. [Trace reader](../../scripts/tests/live/review_trace.py) · [Pilot consumer](../../scripts/tests/live/review-convergence-pilot.py)

## 2. Diagnose stale Codex role permissions in a disposable checkout

Extend the existing role check in `at doctor`. Compare the sandbox declaration needed for each shipped role against the project TOML. Use the generated roles as the reference and preserve the existing warning, strict-mode and exit-code conventions. Keep this check read-only.

**Accept when** fixtures distinguish a missing execution worker, a present reviewer with an absent or writable sandbox declaration, a malformed declaration, and a customized reviewer that retains read-only permissions. Each finding names the role, path and discrepancy. A clean fixture passes. Describe this result as an on-disk check; a running client’s effective sandbox requires a runtime probe. Run the existing doctor CLI cases and the local Codex installation smoke test. [Doctor implementation](../../plugins/agents-core/lib/at.py) · [CLI fixtures](../../scripts/tests/test-at.sh) · [Installation smoke test](../../scripts/tests/test-codex-live.sh)

## 3. Correct role selection and context in the execution instructions

Update the build and review call sites in `agents-core:spec-workflow` and the Claude and Codex runtime references. Use the role identifier exposed by the active launcher. Show a Claude plugin reviewer and a Codex reviewer with fresh context where the launcher supports it. Keep the existing seven-role contract.

- Give an implementer the writable slice and checks. Give an independent reviewer the criteria, diff and observable evidence. Give a blind validator only the public interface, criteria and isolated test area. Route preparation, checks, recording and authorized commits to the execution worker.
- Exercise the missing-reviewer path after implementation succeeds. Use a compatible authorized adapter if available. Otherwise retain the implementation checkpoint and leave review open. On recovery dispatch only the outstanding reviewer. Preserve the existing review-cycle limit.
- Apply phase 1’s attribution check to the review fixture. Verify that a missing reviewer cannot yield a self-approved pass or a repeated implementation. Check the written examples against the locally available launchers. Record requested and observed context separately when running a native canary.

**Accept when** both entry points give consistent instructions, the disposable fixture retains its checkpoint on failure, and the recovered review uses an independent worker. [Spec workflow](../../plugins/agents-core/skills/spec-workflow/SKILL.md) · [Claude runtime](../../plugins/agents-core/skills/execute-plan/references/runtime-claude.md) · [Codex runtime](../../plugins/agents-core/skills/execute-plan/references/runtime-codex.md)

## 4. Investigate the two local gate failures separately

The parallel pre-commit run for `46d0158` saw two notifications where three were expected and read the earlier worker model after a second wake. The full serial gate passed. Those observations establish intermittent failures; their causes still need verification.

Re-run the two named cases alone and under concurrent suite load. Capture notification attempts and the two wake receipts. If an assertion reads before completion, wait for the observable receipt with a bounded deadline. If the driver loses an event, fix that path and retain the failing regression. Preserve the three-attempt cap and the configured-model assertion. Record reproduction counts if the failure does not recur. [Notification retry case](../../scripts/tests/test_run_watch.py:173) · [Worker wake case](../../scripts/tests/test_sup_workers.py:350)

## Verification and closeout

Deliver phases 1–3 as independently reviewable changes. Phase 2 can proceed independently of phase 1. Keep any phase 4 fix in its own change. Run the targeted checks first, regenerate derived files with `python3 scripts/build.py` when their sources change, and run `bash scripts/tests/run-all.sh` through the normal gate. Record the runtime versions and which native cases actually ran. The earlier serial pass is a baseline for comparison. Release and downstream adoption are separate actions.

### Local verification record

- **Attribution.** The original reader accepted replayed parent coordination as worker activity. The regression test now rejects that trace. The native Codex canary exposed two actual spellings of a tool call, including an explicit work directory. Both recorded calls verified after inspection of the child-owned read and its paired output. A fresh end-to-end canary also passed with Codex CLI 0.172.0. On the explicit fresh-context trial the parent requested `fork_turns="none"`; the linked child trace contained its own fixture inspection.
- **Review and recovery.** Native Claude Code 2.1.333 and Codex both returned the expected FAIL with six observed words versus seven required. In a separate disposable Claude checkout, withholding the reviewer produced a BLOCKED checkpoint with the completed product revision. Restoring it invoked an independent reviewer and an execution worker to record PASS. The summary bytes stayed identical and the recovery trace contained no implementer call.
- **Doctor.** The CLI suite passed fixtures for a missing worker and an absent, malformed or writable reviewer declaration. A customized read-only reviewer passed and its file content was preserved. The local Codex installation smoke test seeded seven role files and checked them with the installed CLI.
- **Repository gate.** The normal parallel suite passed, including 775 CLI assertions, the Codex installation smoke test and 13 release checks. The release-cutting test follows its existing release-file trigger.
- **Timing.** Both original cases passed alone. Six concurrent pairs restricted to one CPU reproduced each failure six times. The revised tests passed six of six pairs under the same restriction. The watchdog test drives five real ticks and checks exactly three delivered notices. The wake test waits for both fake CLI invocations and checks the second model.
- **Scope.** These checks exercised local CLI surfaces and temporary repositories. VS Code continuity, downstream configuration repairs and product pilots belong to their original environments.

## Work for the originating machine or client

Release v1.23.2 (`ac286e8`) covers the Codex coordinator and guard changes. Version 1.23.3 packages the four dispatch commits through `201f338` and fixes Git fixture isolation in the linked-worktree release gate. Use the existing terminal pilot as the CLI baseline. The next client-specific test is the RedMesh extension scenario below. The parent roadmap records the ordinary armed CLI case that still needs conclusive receipt timing. [Continuity pilot](_runs/codex-task-continuity/pilot.md) · [Parent roadmap](review-convergence.md)

| Origin | Work there | Evidence to bring back |
|---|---|---|
| RedMesh Hub and product checkout | Apply the downstream role update, reload the client, verify effective permissions and resolve its required opposite-provider peer. Recheck PO-005 partial completion. | Loaded role and sandbox, caller-aware peer result, verified product commits and remaining criteria. |
| RedMesh VS Code thread | Reproduce the two-task status interruption, guard identity and completion wake with and without the guard. | Timed child completion, parent collection and closeout, including any owner nudge or credit interruption. |
| Edge Node and deeploy-dapp | Exercise the saved-draft user journey across phases on a representative product change. | Before-change input, expected restored value, reviewed revision and independent result. |
| Infra fleet workflow | Replace repeat model polling of deterministic healthy checks in the owning workflow and measure dispatches. | Healthy replay with zero additional polling dispatches and a recorded exception path. |

A shared checkout or copied transcript does not identify a physical host. These handoffs name the repo or client where the symptom was observed. Local fixtures can prove template behavior; each downstream owner verifies the original symptom in that environment.
