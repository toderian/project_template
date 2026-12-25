## Status: DONE
## Verdict: PASS
## Categories checked: A01 access control and paths, A02 misconfiguration (hostile git config, file modes), A05 injection and quoting, A08 integrity (symlinks, races), A09/A10 stored data and failure paths, LLM01/LLM02/LLM05/LLM06, ASI02/ASI05/ASI07, secrets in the diff. Not applicable: A03 (no new dependency), A04, A07. By reading only; no command was run.
## Findings:
1. [M] (pre-existing) plugins/agents-core/hooks/require-subagent-status.sh:62 — Medium, A09/LLM02: in an armed run, whole unredacted replies go to `<run dir>/replies/`, which the run then commits.
2. [M] (diff) plugins/agents-core/hooks/require-subagent-status.sh:120 — Low, A02: the marker `mkdir -p` has no `umask 077`, so a dispatch-first session can now create the guard directory with the caller's default mode.
## Tests at risk: none. No security test is removed or weakened. The 110k to 170k change in `test-hooks.sh` follows the new budget.
## Summary: 0 Critical, 0 Important, 2 Minor (1 from this diff); nothing blocks.
Report: docs/_plans/_runs/context-growth/final-review-security.md

## Evidence
**Finding 1**
- Commit path: `task_run.py:1250-1255` stages the whole run directory except `lock`, and `execute-plan/references/final-steps.md:98` (moved text) orders every file under `RUN/replies/` committed. `.gitignore` covers only patches and the lock there.
- The hook comment at line 81 calls these files private, but mode 0600 does not survive a commit. A reply that quotes a credential, hostname or log line enters git history, and is published if the repository is public.
- This diff did not create the path, but it adds two save points: a long second stop (line 92) and a long reply with no status block (line 190).
- Fix: git-ignore `_runs/**/replies/`, or require a secret check before the commit. An ignore rule also needs the closeout text changed.

**Finding 2**
- Before the diff, this line ran only in armed sessions, where `at run-guard arm` had already set the directory to 0700. A dispatch-first session that saves to `.local/threads/` can now reach it first.
- Exposure is limited to file names (agent ids): replies are 0600, and `at.py:2191-2192` resets the directory to 0700 at the next arm. Line 165 has the same gap from before.
- Fix: run both marker writes under `umask 077`.

**Hooks: passes**
- Paths: an agent id with `/` or `..` counts as no id, and the rest is reduced to `A-Za-z0-9._-`. `dispatch_mode_on` refuses a session id that is not a plain file name.
- Quoting: path expansions are quoted and there is no `eval`. Reply text is written by `jq -j` and never printed by the new messages.
- Hostile checkout: `check-ignore` runs with fsmonitor, lazy fetch and all transports off. The other two git calls read only config and the top-level path.
- Symlinks: git refuses a path beyond a symlink, so a linked `.local` or `threads` falls back to the guard directory. `set -C` refuses existing files and dangling links. This rests on documented git behaviour, not a run.
- Fail-open: a missing helper leaves the status rule and the armed cap in place, and `dispatch-mode.sh` exits 0. A failed save passes only the reply. `run-guard-remind.sh` changes fixed text only.

**`at context`: passes**
- `--session` must match `sup_state.SESSION` (letters, digits, `-`), so it cannot carry a path or a glob. `--transcript` opens any file the user can read, read-only, and prints counts and names, not content.
- The rewritten command-word scan has no nested backtracking. The assignments, arrays, substitutions, heredocs and open quotes I traced give "(other)" or the program name. That appears to close the phase 1 backtracking follow-up.
- The output's first line is the transcript file name, which contains the session id; remove it before pasting output into a committed file.
- Robustness, not security: `main` catches only `OSError`, so valid JSON of an unexpected shape ends in a traceback. I saw no path that prints transcript values that way.

**Skill text and secrets**
- The moved `execute-plan`, `subagent-protocol`, `unattended-run` and `knowledge-base` text keeps its safety rules: owner-only items, no destructive cleanup, merge limits, evidence loss, and sensitive files kept out of git.
- A pattern search of the added lines for keys, tokens, private keys and home paths found none.

**Known items** in the phase 1 and phase 5 follow-ups are not repeated. The prompt file names a different report path; I used the one in the dispatch message.