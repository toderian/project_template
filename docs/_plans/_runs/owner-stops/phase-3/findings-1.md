# P3 fix round 1: merged findings

Sources: `review.md` (reviewer, FAIL), `review-security.md` (security auditor, FAIL). Merged by site.
G is `plugins/agents-core/hooks/run-guard.sh`, C is `plugins/agents-core/hooks/context-guard.sh`,
O is `plugins/agents-core/hooks/lib/run-open.sh`. Every item needs a test. Scoped tests only.

## Blocking

1. G:420, G:440 (and G:161, same cause, older) — the hook runs Python from the session's directory.
   `python3 -c` and `python3 -` put the cwd on `sys.path`; the grants module imports `json`, and :440 imports
   `shlex` and `subprocess` before `lib` is added. A root-level `json.py` holding `raise SystemExit(0)` runs
   inside the hook and makes `Run: BLOCKED owner-only: zzz | reply: ok` accepted. Fix: `python3 -I` at every
   Python call in G, C and O (as `sup-guard.sh:5` does), with `lib` added to `sys.path` inside the script.
   Test: a `json.py` in the session directory changes nothing. Replay first, through a test in
   `test-hooks.sh` (a shell command that names the grants module is refused by the installed git hook): in a
   temporary directory holding that `json.py`, the guard's matcher call must exit 3 for an unknown class; it
   exits 0 before the fix.
2. G:430 — every matcher failure except exit 3 accepts the stop. The base failed open only on 124 and 127 and
   refused an item over 300 characters in bash. `Run: BLOCKED owner-only: ` + 131,072 `=` + ` | reply: ok`
   exceeds the exec limit, exits 126 and is accepted. Fix: length check in bash first (300, as the base),
   accept only exit 0, fail open only on 124 and 127, and restore the base test "an at grant check that fails
   … is no match: sent back" next to the new one.
3. G:512-519 — the push send-back runs before the owner-item check and matches any "push", "pushed" or
   "open PR" text, checking only the current branch. On `feat/x` each of these valid stops is refused with
   `git push -u origin feat/x`:
   - `owner-only: external: push to main needs approval | reply: ok`
   - `owner-only: external: push in the hub repo is refused | reply: ok`
   - `owner-only: release: push v1.2 | reply: ok`
   - `owner-only: credentials: APNs key for push notifications | reply: send it`
   - `owner-only: credentials: API key in commit abc, do not push | reply: rotate` (the answer advises
     publishing a secret)
   - `owner-only: release: approve the open PR | reply: ok`
   Fix: run the owner-item check first; an accepted owner item is never sent back for a push. Offer the push
   only for a stop that is not an accepted owner item and whose text is about pushing or opening the PR of the
   current branch; no offer when the text names another branch, a repository, a version or tag, or the words
   `force`, `secret`, `credential`, `key`, `token`. Deny tests for the six lines, one positive test.

## Important

4. G:595-604 — a given-up refusal stays open. The key is the refusal kind plus the first open row;
   `SEND_BACK` is empty for every stop without a `Run:` line. Rows `1 parked, 2 pending, 3 pending`: six
   summaries give up; row 2 is committed; "Phase 2 done." and every later such stop passes although row 3 is
   runnable. A pre-seeded `6 <cksum>` buys the same. Fix: the key is the refusal reason plus a checksum of all
   guarded state rows (status and attempt columns), so any row change starts a new count; the comment says
   what the key is. Tests: the row case above is refused again; an unchanged state stays given up.
5. C:87-93 — commands that strict mode refused now run:
   - `bash -c 'at task phase start X 3'`, `eval "at task brief …"`, `echo "$(at task brief X --phase 3)"`
   - `bash <<EOF` (also `sh`, `python3 -`) with the command in the body
   - `apply_patch <<'EOF'` adding a phase `brief.md` (the `*** Add File` line is stripped)
   - a Bash command starting `*** Begin Patch`, then the command on the next line
   - `# don't forget⏎at task phase start X 3⏎echo 'ok'` (the apostrophes pair across lines)
   - `read a <<< yes⏎at task phase start X 3` and `cat <<<x⏎…` (`<<<` taken as a heredoc)
   - `echo "<<EOF"⏎at task phase start X 3`
   Fix: strip only what cannot execute. Keep `$(…)` and backticks inside double quotes; keep strings and
   heredoc bodies fed to `bash`, `sh`, `eval`, `python3`, `xargs` or `apply_patch`; drop comments before
   pairing quotes; `<<<` and a quoted `<<` are not heredocs; the patch-body rule applies only when `tool_name`
   is `apply_patch` and never to `*** Add File` / `*** Update File` paths. When the text cannot be parsed,
   treat all of it as commands. Deny tests for each line; keep the three recorded false positives passing
   (handoff heredoc to a file, commit message, patch body).
6. O:38 — `- Awaiting merge: [#12](https://…/pull/12)` or a backticked URL holds a closed-out run. Extract the
   URL with `match()`. Test.
7. `plugins/agents-core/lib/sup_ask.py:495-498` — at `decide` and `full`, `at sup ask "new gate: …"` and
   `review cap` without the note line still escalate, while the guard refuses the same item and points the
   worker at `at sup ask`. Apply the same rule from `grants.py` there (one function, two callers). Tests at
   `decide` and `full`.
8. `hooks/tests/test-hooks.sh` — no test accepts `review cap` with the note at `decide` or `full` (the
   acceptance test uses `strict`). Add both. The note's exact form, written by another phase:
   `Note: review cap reached: <push|final> (auto gate used|auto gates off)`.
9. G:248, G:566 — free `task_file:` text reaches the resume command the owner pastes. Allow only
   `[A-Za-z0-9._/-]`; otherwise print the command without the path and say why.

## Accepted, no change

- `owner-only: external: …` stops a granted run whose line lists only `release`: the plan gives every run the
  default classes.
- `Awaiting merge:` and the review-cap note are agent-written lines: run state is agent-written by design;
  every row must still be `committed`.
