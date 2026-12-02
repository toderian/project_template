# Downstream review pilot

On December 1, 2026, two native coordinators delegated a read-only documentation review in disposable downstream checkouts. Both independent reviewers caught the seeded late regression. The criterion required seven words. The revised summary contained six.

| Checkout and scope | Frozen revision | Native trace | Elapsed | Provider-reported cost |
|---|---|---|---:|---:|
| RedMesh Hub and Navigator pack, one fixture | Hub `7802a58c2`, Navigator `8f14b786` | Claude Code 2.1.333. Parent delegated and the child inspected both files. | 11.5 s | $0.0784772 |
| Infra solo repo, one fixture | `ac865e8a` | Codex 0.172.0. Persisted coordinator and linked child traces verified delegation and worker inspection. | 18.3 s | unknown |

The strict fixture used the hub's committed registry, a disposable repo map, the normal pack admission commands and a local opt-in for Codex peer review. Independent inspection ran in the pack's code worktree. The solo fixture ran in a separate clone. Each trial had one stable scope and one intentional defect. Sixteen shadow gate decisions across three task shapes (strict sibling, solo plan, docs only) and two caller identities produced identical output on sixteen replays. The two expected blockers occurred when Codex itself was the caller and the named opposite-provider requirement was Codex. Both strict phase decisions required spec and quality perspectives.

A separate native read-only sandbox probe on a tracked fixture file returned `Read-only file system` from the Codex sandbox. An earlier Codex run using `--ephemeral` failed to spawn its child because the runtime could not find the parent rollout. The persisted retry completed with coordinator and worker attribution. Use persisted sessions for native Codex delegation on this version. Claude's canary used a named Read-only reviewer and tool attribution. These canaries test actual review and dispatch on harmless fixtures; they do not measure costs or escape rates on production tasks. Cumulative reviewer time, long-term post-review escapes and post-landing regressions were unobserved.

## Completed documentation pilots

| Route | Implementation and review | Local integration and verification |
|---|---|---|
| Strict RedMesh Hub and Navigator pack, PILOT-901 | One Claude implementer, independent Claude spec and quality reviewers, one required Codex final peer. Claude calls reported $0.1920. Codex cost was unknown. | Navigator commit `0aa9ca89ed` followed the reviews. Hub `sup land` validated the archived evidence and sibling range, squash-landed `a6e045b5a0`, then `sup done` verified the pack. Final fixture had seven words. |
| Standalone Infra plan, pilot-summary | One Codex implementer and separate read-only phase and final reviewers. The executor kept the approved plan in `docs/_plans/` and state in `docs/_plans/_runs/pilot-summary/`. | Phase commit `3be67de9b9` followed both reviews. Acceptance checkoff, the verified state and plan update landed by local fast-forward at `c093b74faa`. Fresh word count was seven. This checkout had no task ledger or PR. |
| Scripted task on an additional seeded Infra clone, PILOT-902 | Three Codex worker dispatches. Implementation took 63.6 s. Combined phase review took 29.9 s and final review took 54.6 s, totaling 84.4 s of reviewer activity. Cost was unknown. | One unchanged replay added zero dispatches. The archived task squash-landed at `2024351bcc`. Fresh word count was seven. |

All three executions and their local landings ran concurrently in 151.6 s on sparse temporary clones of the frozen source revisions above. Each completed its single-scope documentation objective. Owner and resource wait durations were unobserved. A malformed native reply repeated its verdict and status headings. The gate refused it. A rerun with the reviewer’s standard report format passed. In the first scripted replay, a valid task omitted the optional execution-log section. The driver wrote its own final verdict under acceptance and called another reviewer on unchanged content. The driver now creates the execution-log heading before adding entries. A regression test runs the same minimal task twice and compares the dispatch records.

The pinned RedMesh escape register contains 16 dated findings. Nine carry a third- or fourth-round label. Examples include an incomplete repair that missed sibling log sites and a data-shape test that checked only one input order. Those histories support reopening affected criteria when a repair changes behavior. Documentation trials cannot estimate a production escape rate or justify loosening required security, peer or integration coverage. A representative product task through implementation, landing and subsequent observation remains a rollout gate for each repo.

## Reproduce

From this checkout, supply local Git repositories and their baseline commits. The script creates temporary sparse clones and starts a disposable pack. Shadow checks require available provider binaries. Add `--native` to run a paid Claude review and an authenticated Codex review. Add `--execute` for the strict task, a real standalone plan and a separate scripted task that installs the task ledger solely in another temporary Infra clone. Each worker receives a harmless documentation fixture. The command reports successful completions separately if a concurrent trial fails.

```bash
python3 scripts/tests/live/review-convergence-pilot.py \
  --hub /path/to/project_r1_redmesh --hub-rev 7802a58c2 \
  --code /path/to/RedMesh-Navigator --code-rev 8f14b786 \
  --solo /path/to/project_r1_infra --solo-rev ac865e8a
```

Pass `--spend-ceiling-usd 0` for the deterministic replay. With this optional ceiling,
the script checks paid switches before opening a source repository. Both `--native` and
`--execute` currently lack a verified upper bound for all their provider calls, so either
switch stops even with a positive ceiling. The option applies only to this study.
Its dollar amounts accept up to nine fractional digits. Extra precision is rejected.

The local guard records outstanding holds and terminal charges separately. The study owns
one private ledger directory per run. A trusted adapter must supply a verified upper bound
before claiming an invocation, then verify its terminal charge before settling it. A failed
or interrupted invocation keeps its hold across restarts. Replaying a terminal charge is
idempotent. Positive reservations have only been exercised with offline fixture adapters.
Actual provider billing and other launch paths remain outside this guard.

Before enabling a downstream policy, compare `at review-policy` output for the code worktree and both caller identities to the owner's mandatory gates. Commit accepted requirements. Enable each peer in the intended checkout. Revert the optional policy commit to roll back the added requirements and retain the evidence files. On real tasks retain task ID, scope revision, dispatch counts, missing perspectives, finding dispositions, elapsed time, cost coverage and escaped defects. Inspect any serious escape before widening adoption. Separate provider spend and summed agent activity from elapsed time.
