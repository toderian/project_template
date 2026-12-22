## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
Spec: FAIL (push send-back catches stops it must not).
Quality: FAIL.
## Findings: 6 (C:1 I:2 M:3)

1. [C] (diff) `plugins/agents-core/hooks/run-guard.sh:512-519`
   - Cause: any "push", "pushed" or "open PR" text triggers it, and only the current branch is checked. It runs before the owner-item check.
   - Inputs on `feat/x`, all sent back with `git push -u origin feat/x`:
     - `owner-only: external: push to main needs approval | reply: ok` (protected branch)
     - `...push in the hub repo...` (another repository)
     - `release: push v1.2` (tag)
     - `credentials: APNs key for push notifications`
     - `external: CI secret missing on the pushed branch`
     - `release: approve the open PR`
   - Effect: a valid owner stop is refused up to five times, with a wrong instruction.
   - Fix: run the owner-item check first. Offer the push only for a non-accepted reason, or one that is just "push/open PR" of the current branch. Do not offer it when another branch, repository or version is named.
2. [I] (diff) `run-guard.sh:595-601`
   - Key: `SEND_BACK` plus the first open row line only. `SEND_BACK` is empty for every stop with no `Run:` line.
   - Input: rows `1 parked, 2 pending, 3 pending`. Six summaries give up. Row 2 is then committed and the turn ends "Phase 2 done."
   - Effect: the first open row is still `1 (parked)`, so this and every later such stop passes, although row 3 is runnable. The constant "every phase is committed; … closeout remain" line behaves the same way.
   - Reset only by an accepted stop, a refusal with another key, re-arm, disarm or DONE.
   - Fix: add all guarded state rows to the `cksum`.
3. [I] (diff) `plugins/agents-core/hooks/context-guard.sh:89-93`. These passed strict mode refusal before and now run:
   - `bash -c 'at task phase start X 3'`, `eval "at task brief …"`
   - `echo "$(at task brief X --phase 3)"`
   - `bash <<EOF` with the command in the body
   - Codex `apply_patch <<'EOF'` adding `brief.md` (the `*** Add File` line is now stripped)
   - `# don't forget⏎at task phase start X 3⏎echo 'ok'` (the apostrophes pair across lines)
   - `read a <<< yes⏎at task phase start X 3` (taken as a heredoc)

   Fix: keep `$(…)` inside double quotes, and bodies or strings fed to `bash`, `sh`, `eval` or `apply_patch`. Drop comments first and ignore `<<<`.
4. [M] (diff) `plugins/agents-core/hooks/lib/run-open.sh:38`. `- Awaiting merge: [#12](https://…/pull/12)`, or a backticked URL, with no `Merge pending:` line holds a closed-out run. Fix: extract the URL with `match()`.
5. [M] (adjacent) `plugins/agents-core/lib/sup_ask.py:495-498`. At `decide` or `full`, `at sup ask "new gate: …"`, or `review cap` without the note, still escalates. The guard refuses the same item and points the worker to `at sup ask`. The criterion names BLOCKED items, so I do not count it unmet. Fix: apply `owner_acts` here, as a follow-up.
6. [M] (diff) `plugins/agents-core/hooks/tests/test-hooks.sh`. No test accepts `review cap` with the note at `decide` or `full`; the acceptance test uses level `strict`.

## Evidence
- **Live wait:** only running or pending subagents from this session's payload count. A finished one does not, and an unnamed shell job does not. A named live shell id still passes, as before.
- **Merge-only:** an open row is checked first and holds the run. An open PR without the closeout line holds it. A line with no URL holds it.
- **Owner items:** `grants.py` is the one list, and `sup_ask.py` imports its default line. Unknown class is refused. A missing `reply:` is asked once, then the repeat passes.
- **Review cap and new gate:** `^Note: review cap reached:` matches P5's planned format. Until P5 lands, nothing writes it. `new gate` is refused at `decide` in the guard.
- **Handoff and `needs=`:** no defect found.
- **Changed tests:** all groups follow from the plan.
- **Tests:** each criterion has a test that should fail without the change (by reading; I ran nothing). Findings 1-3 have no deny test.
- **Consequences:**
  1. `pending_merge_urls` and `owner_only_match` callers are compatible.
  2. `git_rules.check` was read; it judges only the branch passed to it (finding 1).
  3. The newly accepted stops write status and notify.
  4. Supervisor escalation is finding 5.
  5. A matcher failure fails open.
  6. Missing inputs are listed in findings 1-3 and 6.
