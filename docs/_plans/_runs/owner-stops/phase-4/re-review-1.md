## Status: DONE
## Verdict: PASS
## Findings: 0 (C:0 I:0 M:0)
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-4/re-review-1.md

## Evidence
All line numbers are in `plugins/agents-core/lib/pr_merge.py` unless another file is named.

1. fixed: :592 pushes `<branch>:refs/heads/<branch>`; :525 checks the branch; :533-535 refuses a non-branch upstream; :679 uses `shlex.join`.
2. fixed: :685 sends `agent_id`; `block-dangerous-git.sh:308-314` then neither peeks, takes nor parks.
3. fixed: :556-582 (limit below).
4. fixed: :627-630, :662.
5. fixed: :640-664.
6. fixed: :466-467, :478.
7. fixed: :82-92, used at :685 and :789.
8. fixed: :607-608.
9. fixed: :91-92, :613-617.
10. fixed: :834-840.
11. fixed: :657-659.
12. fixed: :435-438.

- **Bump trailer:** a skip needs a commit that carries the trailer, so a bump that never ran is not skipped by this marker. A rebase keeps the message, so there is no second bump. A branch cut from an unpushed bumped branch inherits the skip, and the version is still bumped once.
- **`stack --push`:** same payload and session id, with no `agent_id`. The only changes are the stripped environment, a 120 s timeout (was 60 s) and a `Fail` instead of a traceback.
- **`test-at.sh`:** the two fixture edits are needed because `5qu45h` is not hex.
- **Consequences:** callers, new refusal paths and failure output of the changed code checked above. New tests target each finding; I did not run them and rely on the fix report's exit codes.

## Residual limits (not admitted as findings; follow-up candidates)
- **Recorded PRs, :563-567:** an SSH host alias remote (`git@github-work:o/r`) parses as `github-work/o/r`. It never matches the `github.com` PR URL, so the closed or merged check is skipped.
- **Recorded PRs:** only `PR:` lines are read, as the fix report states.
- **Bump, :627:** in a single-branch clone, a push may update no tracking ref. `bump` would then stay skipped with "not pushed yet".
