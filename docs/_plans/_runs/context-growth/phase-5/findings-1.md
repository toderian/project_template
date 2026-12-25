# Open findings, phase 5 fix round 1

Merged by site from review-spec.md, review-quality.md and review-security.md. All three verdicts are PASS; this
round takes the non-blocking items. Line numbers are those of the phase 5 worktree files (`pre-fix-1.patch`
snapshot). `require-subagent-status.sh` below is `plugins/agents-core/hooks/require-subagent-status.sh`;
`SKILL.md` names its skill folder under `plugins/agents-core/skills/`.

F1. [I] (adjacent) plugins/agents-core/hooks/require-subagent-status.sh:176-188 — a long first reply with no status line (role card or empty type, armed or dispatch-first) is refused without being saved; if the second reply is only the status block, the long text reaches neither a file nor the parent.
    Fix: save on that path and name the path in the refusal; on a failed save the refusal stays as it is.
    Source: phase-5/review-quality.md (1)
F2. [I] (diff) plugins/agents-core/skills/dispatch-first/SKILL.md:72 — the brief template says to write a file only above 20 lines, but line 57 applies the 15-line cap: an 18-line result returned as instructed is refused and asked again.
    Fix: lower the figure to 15.
    Source: phase-5/review-spec.md (1)
F3. [M, Medium] (diff) plugins/agents-core/hooks/require-subagent-status.sh:68 — `check-ignore` turns off `core.fsmonitor` but not lazy fetch, so a hostile `.git/config` may run a command at a subagent stop.
    Fix: run the git call with `GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=`.
    Source: phase-5/review-security.md (1)
F4. [M, Medium] (diff) plugins/agents-core/hooks/require-subagent-status.sh:81 — whole replies are stored with the default umask.
    Fix: `umask 077` in the save subshell and for the `mkdir`. Pruning of saved files is a follow-up.
    Source: phase-5/review-security.md (2)
F5. [M] (diff) plugins/agents-core/skills/subagent-protocol/SKILL.md:70-74 — the cap bullet is not true read alone (a failed save and an input with no agent id pass the reply) and no longer names the short form's parts (status, verdict, `Saved:`).
    Fix: correct the bullet and remove the repeated rule from `plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md`.
    Source: phase-5/review-quality.md (4), phase-5/review-spec.md (3)
F6. [M] (diff) docs/_plans/_runs/context-growth/phase-5/report.md:20 — "Why a long reply passed before" does not say whether a `Report:` path condition played a part.
    Fix: say it in the report.
    Source: phase-5/review-spec.md (2)
F7. [M] (diff) plugins/agents-core/hooks/tests/test-hooks.sh — no case in the new block pins that the cap applies in an armed run whose rows are all done.
    Fix: add the case, or name the existing case that covers it.
    Source: phase-5/review-quality.md (evidence, "Tests")
