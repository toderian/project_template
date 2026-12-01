# Final review findings (one fix wave)

Sources: final-review-1.md (anchored, PASS), final-review-2.md (unanchored, FAIL, 1 critical). The peer
was unavailable (codex out of credits). Base of the run: 629226f. HEAD before the wave: 26178d4.

## Fix

1. **[C] Hub decision goes stale during the wait** (final-2 #1, pr_merge.py:270-275).
   - After the checks wait, recompute the hub decision from the PR as it is at the head being merged.
   - A head that changed and no longer qualifies (for example a file outside docs/.config) is treated as a code PR, with every code gate.
   - Test: a `5.next` view with `files=[{"path":"src/x.py"}]` and a new head is refused as hub.
2. **[I] Task-file verify is not tied to the head** (final-2 #2, pr_merge.py:196-201).
   - The latest `### … - Verification` PASS counts only when it is newer than the PR head commit, the same rule the state.md `Verified: PASS <iso>` path uses.
   - When the entry has no time, it does not count.
   - Test: a PASS older than the head commit is refused.
3. **[I] Fence false positive: a variable in command position** (final-2 #3, final-1 #3, the carried fence note; block-dangerous-git.sh VAR_TEXT).
   - Deny a segment whose command word is a variable only when that segment also carries a merge-relevant word (`merge`, `pr`, `api`, `graphql`, `gh`).
   - The denial message names the real rule ("a command run from a variable next to a merge word").
   - Find which rule denied the two orchestrator commands below. Add both as tests that must pass, with the run path kept literal:
     - a. `R=docs/_plans/_runs/owner-grants-and-merge/phase-3; F="a b"; git diff 0e8d7d8 -- $F > $R/diff.patch; { echo "# size"; git diff --numstat 0e8d7d8 -- $F | awk '{print $3}'; for f in $F; do echo "- $f: $(git show 0e8d7d8:$f | wc -l) -> $(wc -l < $f)"; done; } > $R/size.md; sed -i 's/^| 3 | implementing |/| 3 | reviewing |/' docs/_plans/_runs/owner-grants-and-merge/state.md`
     - b. `R=docs/_plans/_runs/owner-grants-and-merge; { echo "# Run size"; git diff --numstat 629226f..HEAD -- plugins scripts | awk '{print $3}'; } > $R/size.md`
   - Keep every existing fence test green, including the earlier forgeries: `$X pr merge`, `"$GH" api … /merge`, bash -c, quoting.
4. **[I] `at notify` exit 1 after delivery makes run_watch resend on every tick** (final-2 #4).
   - run_watch retries a failed once-only notice at most 3 times, then marks it sent and logs the failure.
   - Test: a notify command that exits 1 is called at most 3 times.
5. **[M] `at grant hub` on a repo that also holds code** (final-2 #5, grants.set_hub).
   - When the marked repo has tracked files outside `docs/` and `.config/`, the command still records the mark, but prints a warning: every PR in that repo would then merge without a grant.
   - Add one line to autonomy-levels.md under Merges.
   - Test the warning.
6. **[M] A revoke record makes the run strict** (final-2 #6, run-guard strict_scan).
   - Only an in-force merge grant (value true) or a level record makes a run strict. A revoked merge does not.
   - Read the field from `at grant show` output, or add `--json` there if the text is ambiguous.
   - Test: after `revoke merge T`, a `Run: BLOCKED owner: x` stops as today.
7. **[M] Kind-unknown refusal** (final-1 #4, pr_merge.py:330-337).
   - A refusal where `gh pr view` failed for a code PR still writes `Merge pending: <url> <branch or -> <gate>` and notifies once, keyed by the URL.
   - Test it.
8. **[M] Merge-word order differs between run-guard.sh and sup_ask.py** (final-1 #5).
   - Align run-guard with sup_ask: the default line's `code-repo merge` item first, then data-loss, then the Owner-only match, then the general merge word / PR URL.
   - An `Owner only:` item that starts with "merge" then lets the stop through in both places.
   - Test it in test-hooks.
9. **Carried: GraphQL mutation built from a variable** (phase 2 re-review-3 #1, block-dangerous-git.sh:432-436). In an armed run, deny `$` inside a `query=` value of `gh api graphql`. Test it.
10. **Carried: `git remote set-head`** (phase 2 re-review-3 #2, block-dangerous-git.sh:449). In an armed run, allow only the exact `git remote set-head <name> (-a|--auto)`. `--auto --no-auto <b>` and any extra argument are denied. Test it.

## Rulings
- Ruling: final-1 #6 (owner_only_match rules tested at three layers) — accepted as-is; each layer pins its own copy of the rule (python, the hook, escalate) — cost if wrong: a few redundant test lines.
