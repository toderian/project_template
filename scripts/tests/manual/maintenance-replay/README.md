# Offline translation driver comparison

Run the public `at task run` workflow on deterministic short and long French catalogs. Each case seeds one placeholder defect. Use trusted local source snapshots. Claude and Codex resolve to fixture executables. Each driver receives a private home, provider settings, Git identity and an allowlisted tool path. The historical shell check skips login profiles. The tool path constrains executable lookup. The basic recipe inherits host filesystem and network permissions. The archived sample also used a socket-denial wrapper. The replay uses the existing task-brief fixture and the task declaration from `test_task_provider_profile.py`. It validates the two final policy perspectives, report hashes, staged content, final provider, repair and repeated receipts.

The sample compares historical commit `3a65f90a6025c28d98a5010419adea87985823d2` with committed maintenance implementation `54a402da367b0a76d37932a1a70c66f74f81f419`. Both snapshots are reachable from the repository’s master history. The sampled implementation includes final-peer budget and timeout forwarding, staged content checks, checks on the final review’s private Git index, proof-type enforcement and pending-final status. The sample manifest records both commit and tree IDs. The source fingerprint also checks the runtime files and task declaration before fixture dispatch. Run the recipe from the repository containing these commits and this study fixture.

```bash
set -euo pipefail
output=$(mktemp -d)
historical="$output/historical"
mkdir "$historical"
git archive 3a65f90a6025c28d98a5010419adea87985823d2 | tar -xf - -C "$historical"
candidate="$output/candidate"
mkdir "$candidate"
git archive 54a402da367b0a76d37932a1a70c66f74f81f419 | tar -xf - -C "$candidate"
study=scripts/tests/manual/maintenance-replay
inputs=(--legacy "$historical" --integrated "$candidate" --verify-sources "$study/sample.json")
for repeat in 1 2; do
  python3 "$study/replay.py" "${inputs[@]}" --output "$output/cases-$repeat" --arms legacy routing observers integrated --expect-untyped-refusal
done
python3 "$study/replay.py" "${inputs[@]}" --output "$output/restart" --cases short --arms repair-resume
python3 "$study/replay.py" "${inputs[@]}" --output "$output/refusal" --cases short --arms staged-refusal
```

The optional restart fixture requires Linux procfs. Its local Git shim checks the recorded task lock, process ID, working directory and executable before stopping its own test driver after the repair receipt is written. With default selections, each size runs all four matched arms and the short case also runs the restart fixture. Explicit arm selections apply to every selected case. Selecting `repair-resume` explicitly requires `--cases short`.

Each invocation claims a fresh output directory with `selection.json`. Disposable task repositories retain per-cell evidence, including evidence from an interrupted run. After every selected cell and cross-arm check passes, the replay atomically publishes `results.json` with `status: complete`, the selection and one verified row per selected pair. A directory missing this terminal result is incomplete. Older result files without the completion marker have unverified matrix coverage. Every rerun needs a fresh output directory. Source fingerprints cover both runners' library, launcher and role files, task-ledger scripts and seed fixture. A separate digest covers the task definition. Different fingerprints identify a new sample. Omit `--verify-sources` when deliberately measuring a different candidate.

## Recorded outcomes

Two complete eight-cell matrices produced 16 accepted fixture tasks. One semantic repair/restart and one staged-refusal control ran separately. The study wrapper blocked socket creation in all driver and fixture processes; IPv4, IPv6 and Unix socket probes returned EPERM. Counts and prompt sizes matched on repetition. The short catalog had 33 UTF-8 bytes. The long catalog had 140,213 bytes, including 1,600 unrelated messages. The complete expected catalog, starting revision, effective policy and reviewed tree matched across paths for each size. Each final reviewed both spec and quality. Claude and Codex both had a pinned fixture model selector and medium effort. Each adapter retained its own tool and sandbox configuration.

| Path | Claude / Codex dispatches, each size | Claude / Codex capability probes | Claude / Codex prompt bytes | Short / long elapsed range, seconds |
|---|---:|---:|---:|---:|
| Historical scripted default | 5 / 0 | 2 / 0 | 34,619 / 0 | 5.913–6.002 / 6.183–6.193 |
| Routing only through historical harness selection | 1 / 4 | 0 / 4 | 9,164 / 25,349 | 7.294–7.410 / 6.390–6.480 |
| Historical runner with local wait and handoff observers | 5 / 0 | 2 / 0 | 34,619 / 0 | 10.462–10.535 / 13.703–13.781 |
| Integrated routing, typed catalog check and observers | 1 / 4 | 0 / 4 | 9,164 / 25,349 | 13.407–13.419 / 14.802–14.893 |

The first three paths ran the same producer check, `grep -qx fr locales/language.txt`. The opt-in profile forbids shell checks and runs `translation-catalog-v1` on the reviewed tree. Each path completed initial implementation, failing review, one repair, passing re-review and final Claude review. The historical default used a native final reviewer. Routed runs used the consented peer. Two subsequent final runs reused existing evidence. Two ordinary status queries made zero dispatches. After phase commit the integrated profile reported `final pending (Claude review required)`. Historical driver calls reported `no open run` at the same point. The integrated arm returned `new_observation` then `already_observed` for the typed check. In the historical observer arm both checks returned `unknown/no_committed_result`. The current observer requires typed profile evidence, and the historical producer recorded only its grep check. The two arms independently refreshed and reused a handoff. Both completed the required Claude final review. The historical observer arm measures dispatch counts and the separately verified final outcome; it supplies no verified historical typed check.

The first two matrix attempts stopped at the historical observer arm and left incomplete selections. The results omit those attempts from the denominator. The recovery selection declared `--expect-untyped-refusal` before rerunning either matrix. This option requires an untyped historical gate with its exact grep check and two unknown observations. Integrated checks must still verify the committed receipt and reviewed tree.

Three of five planned interventions lack a full matched measurement. Native compaction needs a real boundary in a persistent session. The historical scripted runner already performs bookkeeping locally, so the observer overlay has no measured paid chat turns to replace. The integrated path includes an additional typed producer check and lacks native compaction. The two measured matched controls compare public scripted provider routing. They supply no estimate of savings on an interactive coordinator.

Prompt bytes count Codex stdin and Claude's prompt and appended system prompt in argv. Referenced files, tool schemas, history, provider request encoding and tokenization are outside this metric. Long input files did not enlarge these path-based arguments. Elapsed times include local probes, observers and repeated final invocations. The two matrix repeats ran concurrently. Each ran eight cells in sequence, with total wall times of 78.906 and 78.916 seconds. Dispatch-count and adapter-byte ranges have zero width across the two local repeats. Provider cost, cache warmth, token counts, native headroom and promotion targets remain unmeasured.

The restart fixture wrote a valid catalog with the name placeholder missing. The existing independent reviewer recorded `F-0ccafc2b4f8f`. One repair consumed the prompt-linked finding before the injected exit. Four zero-timeout precommit waits returned unknown. Restart preserved three completed dispatch receipts byte-for-byte, the independent re-review passed and one final Claude review passed.

The separate `staged-refusal` arm uses a checkout-local Git clean filter to stage integer 42 for the greeting. It requires the public phase command to fail, verifies the rejected Git blob, one completed initial implementer receipt, zero review or repair calls, an open gate and an unknown passive check. Its terminal row records `rejected_before_review` and a null task final outcome. The earlier `--typed-staged` diagnostic expects a reviewer-led repair on older source. Earlier compatibility trials for those opposite expectations remain outside this committed sample.

The archive digest in `sample.json` covers selections, terminal results, fixture traces, review evidence, stdout, stderr and wall times. It includes the two incomplete attempts and their original errors. The two control results are separate from accepted-task counts.
