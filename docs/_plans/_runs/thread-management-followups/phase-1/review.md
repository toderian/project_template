## Status: DONE
## Verdict: PASS
## Findings: 4 (C:0 I:1 M:3)

1. [I] (diff) `plugins/agents-core/skills/execute-plan/references/runtime-claude.md:30` — The new clause "Reuse the idle execution worker of the run the same way" follows "ignore the stored id and dispatch fresh". "The same way" can be read as "ignore its id and dispatch fresh", which is the opposite of the rule. Smallest fix: "In a new session start a fresh execution worker; within a session reuse the idle one (`agents-core:dispatch-first`)."
2. [M] (diff) `runtime-claude.md:63` — The plan says to resume by id first "after a cutoff or a missing status block". The diff changes only the cutoff bullet (:60). The missing-block bullet still says "re-dispatch fresh rather than nudging by id again". That is defensible, because the hook already nudged once, but it departs from the plan text. Smallest fix: either state the reason, "the hook already nudged once", or resume once more.
3. [M] (diff) `plugins/agents-core/skills/dispatch-first/SKILL.md:90-95` — The old line "resume a failed thread (usage limit, error) … do not re-dispatch" is gone. Now "a dead thread" starts fresh, so a thread stopped by a usage limit is ambiguous. The rule also has no "Claude runtime only" qualifier, although `runtime-codex.md` keeps repairs fresh (Out). Smallest fix: add "a thread stopped by a usage limit resumes from its saved findings" and "Codex repairs per `runtime-codex.md`".
4. [M] (adjacent) `plugins/agents-core/skills/subagent-protocol/SKILL.md:33,119` — Both lines still say NEEDS_CONTEXT leads to "re-dispatches". `execute-plan/SKILL.md:190` now says to send the answer to the live thread. The plan did not list these lines. Smallest fix: "answers (same thread) …".

## Evidence
- G1: the rule is written once at `dispatch-first/SKILL.md:90-95`, matching the plan's verbatim text. `execute-plan:189-190`, `subagent-protocol:84,97`, `runtime-claude.md:60,63` and `rungs.md:7` each follow it in one clause. A grep over the five files found no remaining "dispatch fresh" for follow-up work. The surviving hits are the third-repair fresh case (`runtime-claude.md:27`, an exception in the rule), the new-session case (`:30`) and blind validation (`:51`). The exception list matches `rungs.md` and `runtime-claude.md:27-30`.
- G2: the same line is in both cards. The generated tomls carry byte-identical added lines, and I did not run `build.py --check`. The CLI matches the line: `job.py:281-283` has `run --name` (required) and `--wait`, `:160,255` return 124, and the docstring says the call stops at 600 s and exits 124. Bash `timeout: 600000` matches. `agents-core:subagent-protocol` §Long jobs exists (`:88`).
- G3: `subagent-protocol:59-62` states the repo-relative form, both prefixes, the no-ledger form, "absolute path is not saved" and the §Failure handling pointer. The `agents-core:execute-plan` id is full. It is one file only, and `require-subagent-status.sh` is untouched.
- G4: `ListAgents` is added to the allow-list (`coordinator-tools.sh:23`) and the test loop (`test-hooks.sh:1049`), one token and one word each. The memory line is at `execute-plan:149`.
- G5: the preflight is item 4 of step 3 (`execute-plan:159`). The closeout line is in `execution-worker.md:24`, as the plan says. The new item 4 is acceptable: the plan left no existing clause to edit.
- Known deviations: the plan itself names `plugins/agents-core/hooks/tests/test-hooks.sh`, so the path is correct.
- Shape: size.md reports net +11 of 22. I recounted from the diff and it fits.
- Out: no Codex runtime files and no `require-subagent-status.sh` changes.
- CHANGELOG 1.27.1: every bullet matches the diff, and the date matches today (2026-12-06).
- Consequences 1-6: n/a. Text edits plus one allow-list token. The only newly reachable path is `ListAgents`, which is read-only. A tool name outside the list still hits the default deny, and `Write` stays denied.

## Summary: Spec met within the Shape ceiling and the Out list. One ambiguous sentence at `runtime-claude.md:30` should be reworded. Three minor wording gaps remain, none blocking.