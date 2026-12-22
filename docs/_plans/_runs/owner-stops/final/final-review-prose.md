## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 6 (C:1 I:3 M:2)

Paths are relative to `<integration checkout>/`.

1. [C] (diff) `plugins/agents-core/skills/unattended-run/SKILL.md:236-238`
   - **Claim:** at `decide`, a supervised worker may stop on any item of the default `Owner only:` line, including "code-repo merge".
   - **Code:** a `code-repo merge` stop is always sent back (`hooks/run-guard.sh:541-542`, `lib/sup_ask.py:513`; tested at `hooks/tests/test-hooks.sh:2085`).
   - **Fix:** "the classes above (a merge is never a stop)".

2. [I] (diff) `plugins/agents-core/skills/unattended-run/SKILL.md:233-238`
   - **Claim:** write `owner-only: <class>: <item>`, and at `decide` the part before `|` is a whole item of the task's `Owner only:` line.
   - **Code:** supervised `decide` and `full` drop the class list (`run-guard.sh:431`). With the task line `Owner only: rotate production keys`, `owner-only: credentials: rotate production keys` is refused (`lib/grants.py:538-563`). The same applies to the `acceptance:` and `security:` forms used elsewhere.
   - **Fix:** "supervised `decide`: `owner-only: <whole item>[: details]`; the class is not prefixed".

3. [I] (diff) `plugins/agents-core/skills/execute-plan/SKILL.md` step 8, and `plugins/agents-core/skills/subagent-protocol/SKILL.md:146-147`
   - **Claim:** at `decide` or `full`, further fix rounds run while the blocking count falls.
   - **Code:** the extra round needs `blocking_history` (`lib/task_objective.py:97-101`). Only the scripted driver records it (`task_run.py:1639`, `task_run_final.py:177`). A coordinator-driven run's third `at task objective reserve` (`references/review-gates.md:25`) is refused as "exhausted".
   - **Fix:** "only under `at task run`; otherwise adjudicate at the cap", or record the history on the native path.

4. [I] (adjacent) `plugins/agents-core/skills/execute-plan/references/briefs.md:71-72`
   - **Claim:** "A round 3 exists only where a committed review policy sets the phase `fix_cap` to 3".
   - **Code:** `task_objective.py:97-101` grants rounds past the cap at `decide` or `full`, up to the repair ceiling. This contradicts step 8. Line 16 ("where a policy allows one") has the same leftover.
   - **Fix:** "a round past the cap runs where the gate allows it (step 8)".

5. [M] (diff) `CHANGELOG.md:54`
   - **Claim:** every hook's Python runs with `-I`.
   - **Code:** `hooks/owner-grant.sh:34` runs `python3 .../grants.py` without `-I`.
   - **Fix:** add `-I` there, or narrow the sentence.

6. [M] (diff) `CHANGELOG.md:33-34`
   - **Claim:** "A refused gate writes `Note: review cap reached:`".
   - **Code:** the note is written only when the automatic gate is used up or off and a run is found (`lib/peer.py:374-375`). An unmoved base, unchanged content or a strict run with an unused gate writes nothing.
   - **Fix:** "A refusal once the automatic dispatch is used or off writes".

## Evidence
- **Commands, flags and paths:** spot-checked `task objective` subcommands, `sup level`, `task status --all`, `lease` flags, the `pr ready`/`status`/`stack` flags and exit codes, `rulings`, and the `.agents/*.json` paths. No mismatch found apart from the findings above.
- **Line forms:** the lease-push command matches the hook regex (`block-dangerous-git.sh:26`). The class list matches `grants.py:522`.
- **Hooks:** the coordinator fence, supervisor readers (`sup_guard.py:102-107`), Codex question gate and `at peer run … & wait` claims match the code.
- **Old stop forms:** no `Run: BLOCKED owner:` or free-form stop is left in the prose under `plugins/`.
- **Limits:** the seed `AGENTS.md` is 198 lines. The longest `SKILL.md` is 407 lines. Both pass.
- **Method:** all checks were static, reading code and existing tests; nothing was run.
- **Consequences 1-6:** n/a. This seat checks prose against code. The relevant refusal paths are in findings 1-3.
