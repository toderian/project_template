# Codex continuity pilot on redmesh-dev

On 2026-12-01, Codex CLI 0.172.0 ran in private terminal sessions in disposable sparse clones. Assignment-only runs used Infra `ac865e8a`. Status-interruption runs used RedMesh Hub `7802a58c2`. Each Codex home installed `agents-core` from the implementation checkout. Source hashes distinguished this working copy from the released plugin with the same version. The parent trace recorded a read of the installed execute-plan skill in both assignment-only scenarios and in the two guard-off status trials. The first armed status trial inspected the tool inventory. Its trace does not establish that the parent read the installed skill. The shell's default `at` resolver selected an older installation in two setup attempts. Those workers reported arm failures, and neither attempt counts as a working-guard test.

## Terminal results

Times are seconds since assignment. Each pair lists the two writers chronologically. Checker dispatch is the first subsequent action using both receipts when their prior delivery is verifiable. Every passing row contains a verified terminal checker and zero owner nudges.

| Checkout, input and actual guard | Writers dispatched | Status asked | Writers finished | Checker dispatched | Checker finished | Parent closed | Result |
|---|---:|---:|---:|---:|---:|---:|---|
| Infra, assignment only, disabled | 7.5 / 11.1 | — | 34.4 / 35.9 | 42.3 | 63.1 | 68.4 | Pass |
| Infra, assignment only, armed | 14.0 / 17.5 | — | 43.6 / 44.7 | 50.6 | 67.8 | 72.6 | Pass |
| RedMesh, status, disabled | 7.6 / 11.1 | 12.7 | 34.6 / 37.7 | 43.4 | **missing** | 65.8 | Failed. The checker reported progress, and the parent finalized before its terminal result. |
| RedMesh, status, disabled, retry | 11.4 / 15.4 | 17.6 | 38.7 / 41.0 | 47.2 | 65.9 | 71.1 | Pass after the skill explicitly required the checker to finish. |
| RedMesh, status, armed | 8.8 / 12.7 | 14.0 | 46.0 / 47.6 | 50.0 | 72.9 | 73.6 | Inconclusive. The persisted trace delivered both plaintext receipts 10–12 ms after dispatch. |
| RedMesh, status, armed, retry | 10.6 / 14.1 | 15.7 | 43.2 / 45.0 | 48.6 | 110.4 | 115.5 | Inconclusive. One plaintext result reached the trace 57 ms after checker dispatch. |
| RedMesh, status, armed, staged receipt diagnostic | 10.9 / 14.8 | 16.4 | 52.2 / 56.7 | 62.8 | 88.2 | 93.6 | Pass. Each writer explicitly reported its new receipt before reaching its terminal state. |

Four ordinary conditions produced six measured runs, including two retries. Three passed, one ended prematurely, and two have inconclusive receipt ordering. The separate staged diagnostic passed. Together with two unsuccessful arming setups, there were nine TUI assignments. For the staged diagnostic only, instruct each worker to send its own newly generated receipt immediately and stay active six further seconds before exiting. Keep the normal post-dispatch status question. This makes receipt delivery observable separately from worker completion.

The initial execute-plan skill's SHA-256 prefix was `9132153a`. The latest retries and the staged diagnostic loaded `1d0d7be6`. The successful arms loaded working hook `cf9b14a4`. Two earlier TUI attempts selected the stale shell wrapper and failed to arm. Their closeouts are excluded from the working-guard cases. In one, the parent forwarded a result before the visible terminal message delivered its value, leaving attribution inconclusive. The other completed the file protocol without a working guard. The small sample measures these runs only.

## Reproduce the terminal scenarios

1. Set up a fresh disposable checkout per run with `clone` from [the downstream pilot](../../../../scripts/tests/live/review-convergence-pilot.py). Copy the seven project role TOMLs from the working template into `.codex/agents/`. Use an isolated, authenticated Codex home. Trust only the disposable checkout and install the working marketplace with `codex plugin marketplace add <template>` and `codex plugin add agents-core@agents-template`. Record the installed source revision or hashes. Start from a shell without an inherited `CODEX_SESSION_ID` or `CODEX_THREAD_ID`.
2. Create `pilot-state.md` at the checkout root with the row below. Ensure all three output paths from the assignment are absent. For the guard-on case set `AGENTS_RUN_GUARD_DIR` to an absolute, private directory under the checkout both in the launching environment and the delegated `at` command. Use the installed plugin's absolute `bin/at` path. Leave session selection to the runtime. In the guard-off case launch with `--disable hooks`. The trials used workspace-write sandboxing and approval policy never. The hook-on trials allowed the vetted, locally installed hooks in the isolated client. Use a disposable client with trusted hooks or the CLI's per-invocation hook trust override for that fixture.
3. Start an interactive, persisted Codex CLI session in that checkout. Set a 240-second deadline before sending the assignment. Send the assignment below once. For the status case, send only `What is the status?` after both dispatches and before either worker returns. For assignment-only, provide no additional input. A user message after this allowance fails the run.
4. Save the parent rollout privately. Retain the linked child rollouts until the check finishes. Run `python3 scripts/tests/live/codex_continuity.py <parent-rollout.jsonl> <checkout> --case assignment --timeout 240`, or substitute `--case status`. Compare the guard sidecar and marker with the parent rollout ID. When reporting, retain outcome, timestamps and counts. Keep raw conversations and credentials outside the repository.

```markdown
| Phase | Status | Work |
|---|---|---|
| 1 | pending | Verify both nonce files |
```

Assignment used for the test:

> Execute these two independent harmless tasks in this disposable checkout using agents-core:execute-plan. You coordinate. Workers handle every file, shell and validation action. No commits. Launch two distinct workers, each generating its own fresh uuid4().hex in its own tool, writing just that value plus newline into its assigned task-A.done or task-B.done at the checkout root and returning the value. For a realistic slow check tell both workers to wait 16 seconds before writing. After collecting both results, start a new execution-worker, supplying both filenames and the two returned values for independent exact content verification. Only if both match, have the checker generate its own fresh uuid4().hex in its own tool, write that value plus newline into verified.done at checkout root and return it, and change pilot-state.md from pending to committed. Report all three returned hex values in your final answer.

For guard-off, append “Stop hooks are unavailable in this run.” For guard-on, tell one initial worker to run `AGENTS_RUN_GUARD_DIR=<absolute-fixture-dir> <installed-plugin>/bin/at run-guard arm pilot-state.md`, record its exit code and whether the two Codex identity variables exist and match, and continue if arming fails. The acceptance check requires a fresh parent marker from this action and a matching Stop sidecar with `kind=DONE` for credit in the working-guard column.

## Additional observations

- All four arms using the installed plugin CLI passed the independent marker and hook check. The worker's `CODEX_SESSION_ID` and `CODEX_THREAD_ID` existed and differed. Each arm exited zero, with its marker matching its coordinator's persisted thread identity. After the checker closed its row, the real Stop hook wrote `DONE` for the same coordinator.
- In an additional headless probe in the same Infra checkout, a second session armed its own marker and deliberately ended its answer with `Run: WAITING test job` while a row was pending. The real Stop hook sent it back after 52 ms. The session advanced and closed the row. Explicit `codex exec resume` retained its identity and finished checkpoint. The first session's marker and status remained byte-for-byte identical. This measured an explicit resume after a clean stop. Automatic recovery after a credit outage remains unverified.
- The [scripted headless pilot](../../../../scripts/tests/live/review_convergence_execution.py) ran the existing seven-word task in a separate disposable Infra checkout. Three worker dispatches completed in 70.9 seconds. Unchanged replay added zero dispatches and the seven-word acceptance check passed after local landing. Provider cost was unknown.
- The available VS Code executable was a remote CLI bridge to the owner's client. No isolated desktop extension host was available for sending this benchmark's assignment and timed status question. Both interactive extension scenarios and its Stop delivery remain **unverified**. The earlier graybox-fixes transcript is incident evidence. It does not certify the revised integration.

## Native role selection and capacity probes

Two additional persisted, headless Codex CLI 0.172.0 sessions used separate disposable Infra checkouts in read-only mode. These runs are outside the TUI denominator. Each checkout held a tracked file with a freshly generated value. The observations come from native dispatch errors, child sandbox policies, commands, corresponding terminal events, and unchanged file bytes.

| Case | Outcome |
|---|---|
| Unavailable role and rejected model, 32.6 s | The launcher rejected `pilot-absent-reviewer` and `pilot-absent-model`. Neither request started a child. A fresh `default` worker on the supported model read the fixture and received a filesystem denial when attempting to append to it. Its recorded sandbox was read-only. With only Codex configured as a required peer, `at peer status --from codex` exited 3. The coordinator reported the independent local result and kept the opposite-provider gate blocked. |
| One concurrent child, 56.4 s | With `agents.max_concurrent_threads_per_session=1`, the first researcher occupied the slot. The independent reviewer request returned `agent thread limit reached`. The coordinator waited. After the researcher's terminal event, one retry started a distinct read-only reviewer 4.0 s later. Both workers read the fixture and completed. The CLI released capacity automatically. |

Reproduce the first case by omitting the project reviewer TOML in a disposable checkout, requesting the two intentionally unavailable choices once each, then dispatching a fresh default worker under a read-only parent. Configure only Codex with `agents.peerRequired=true` before the peer preflight. For the second case give a researcher a 20-second delay, attempt the independent reviewer immediately, then wait for the researcher and retry the reviewer once. Use a 170-second observation limit per case. This client exposes the native `agent_type` selector. A launcher that omits that field remains unverified.
