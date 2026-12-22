# Final repair, findings merged by site

Sources, in this directory: `final-review-2.md` (unanchored, U), `final-review-peer.md` (peer, P),
`final-review-security.md` (security, S), `final-review-prose.md` (prose, D). One repair fixes all of the
"fix" rows. Paths are under `plugins/agents-core/` unless a path starts with another directory.

## Fix

| # | Site | Finding | Source | Owner lane |
|---|---|---|---|---|
| 1 | `seed/settings.json:27`, `lib/at.py` (`RETIRED_RULES`), `scripts/tests/test-at.sh:3042` | The seed allow rule `Bash(at pr ready:*)` pre-approves the shell commands of `.agents/checks.json` (`ship` and `commands[].run`), which no hook sees. Remove the rule from the seed and retire it from existing settings on `at init` | S1 (High) | settings |
| 2 | `lib/rulings.py:48` | The refused stems (release, deploy, data loss, credentials, merge) are matched on the class only; match them on the ruling text too | S2 | settings |
| 3 | `hooks/owner-grant.sh:34` | Python without `-I` | S6, D5 | settings |
| 4 | `hooks/lib/run-open.sh:38,52`, `lib/pr_merge.py` (`Run.pending`, `parse_pending`), `lib/sup_workers.py:467` | `Awaiting merge: <url>` ends the run, but the URL is not checked against a recorded `PR:` line, and `at pr status` and `pending_merges` do not count it, so a dependent task gets no stack hint | U1, S3 | pr |
| 5 | `lib/pr_merge.py:634` | When the push succeeded and opening the pull request failed, a rerun of `at pr ready` runs the bump command again | P6 | pr |
| 6 | `lib/pr_merge.py:455` | `at pr status --wait 1` can spend 60 s per pull request in `gh` before it checks its deadline | P7 | pr |
| 7 | `lib/maintenance_handoff.py:120` | The action pattern reads only a bare `owner: deploy|publish`; the typed form `deploy: <item> | reply: …` sets no action | U7 | pr |
| 8 | `lib/peer.py:368` | Push and final gates share one automatic-gate counter; it is meant to be one per task and gate kind | P8 | review |
| 9 | `lib/peer.py:374-375`, `hooks/run-guard.sh:690` | A spent gate that cannot open an automatic one (base not moved, strict run, old row without `base`) writes no `Note: review cap reached:`, so the `review cap` stop is refused and the send-back says "Open it" | U2, P9, D6 | review |
| 10 | `lib/peer.py:326` | `_note_cap` rewrites `state.md` without the lock `run-state set` holds | U5 | review |
| 11 | `lib/task_run.py:1173` | The driver writes `autonomy: L3` for a repository or task whose `Autonomy max` is lower | U3 | review |
| 12 | `lib/lease.py:563` | `at lease take <res> --for ID --serve` with a serve command that fails returns success and leaves a hold | P11 | lease |
| 13 | `lib/lease.py:589-596` | A health URL that answers non-HTTP raises `http.client.BadStatusLine` and `at lease resources --health` tracebacks | U4 | lease |
| 14 | `skills/unattended-run/SKILL.md:233-238` | Says a supervised worker at `decide` may stop on "code-repo merge" (always sent back) and must prefix a class (refused at supervised `decide` and `full`, where the part before the bar is a whole item of the task's `Owner only:` line) | D1 (critical), D2 | prose |
| 15 | `skills/execute-plan/SKILL.md` step 8, `skills/subagent-protocol/SKILL.md:146-147`, `skills/execute-plan/references/briefs.md:16,71-72` | Extra fix rounds past the cap are promised for every run; only the scripted driver records the history they need | D3, D4 | prose |
| 16 | `CHANGELOG.md` Unreleased | Claims to correct after this repair: every hook's Python runs with `-I`; when the cap note is written; the seed no longer allows `at pr ready`; the narrower force-push deny leaves `--force-with-lease` to the plugin hook only (S4) | D5, D6, S1, S4 | prose |

## Ruled, not fixed (follow-ups)

| Finding | Source | Why |
|---|---|---|
| The git hook still refuses a variable as a command word, a `gh api` read in `$( )`, a merge word in a header, quoted prose naming the grant modules | P1, P2, P3 | Ruling: P1 (state.md): each relaxation that an audit broke went back to the base rule |
| Strict context mode refuses a double-quoted commit message that names an `at task phase` command | P4 | the exempt forms are single-quoted by design; a double-quoted string can execute a substitution |
| A supervised `token budget` stop is accepted without `| reply:` | P5 | a tool item, written by the supervisor's tools; tested as designed |
| `at doctor` misses a sentence such as "All pushes require owner approval." | P10 | the drift check is a list of known old lines; a wider match is a follow-up |
| `at task status --all`: two sessions in one checkout show the same job | P12 | display only |
| The generic reviewer severity prompt changes unrelated peer reviews | P13 | intended by phase 5; revisit with data |
| `at grant check owner-only` has no caller left | U6 | removal is a follow-up |
| `git symbolic-ref refs/remotes/origin/HEAD …` is not refused | S5 | pre-existing; belongs to the hook parser follow-up |
| `bin/at` runs Python without `-I` | S6 | pre-existing; needs the library path inserted explicitly |
| A Codex project `.codex/config.toml` may override the reviewer profile | S (remaining risk) | needs a live test |
