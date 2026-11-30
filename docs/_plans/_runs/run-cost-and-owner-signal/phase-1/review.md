## Status: DONE
## Verdict: PASS
## Findings: 3 (C:0 I:0 M:3)
1. [M] plugins/agents-core/hooks/run-guard.sh:193: the trailing strip `s/[*_\` ]+$//` removes only the right half of inline markup. So `Needs you: **merge?**` gives the title "Run ASK: … **merge?", and `` Needs you: `git push` `` gives "`git push". The text is only cosmetic and stays inert. Fix: strip one leading `[*_\`]+` after the space, or keep the backticks.
2. [M] plugins/agents-core/hooks/run-guard.sh:193: `**Needs you**: q` (colon outside the bold) never notifies, and nothing reports that. This matches the existing `Run:` regex, which also misses `**Run**:`. The skills ask for the exact line, so this is acceptable, but a common markdown form is missed without any sign.
3. [M] plugins/agents-core/hooks/tests/test-hooks.sh:1050: `a supervised Needs you stop is still WAITING` asserts nothing the diff can break. `.status` is written before the new gate, and the unsupervised `.status` check at :1042 already covers it. Tag `delete`.
## Evidence
- Checklist 1 (hook): `notify_owner ASK "$ASK"` at :194. The key is `cksum "ASK <question>"` through the shared `key=` at :113, and the event is `ask-<key>`. `DECL_KIND` and `write_status` are unchanged (:188-189). ASK is gated on `-z AGENTS_SUPERVISOR`. That is stricter than SUP_HANDLED, which `sup_signal` never sets for WAITING (:89-94), and it matches the plan's Constraints line ("A supervised session is left alone"). Met.
- Checklist 2/3 (skills): execute-plan SKILL.md:63-65, run-state.md:118-120 and ask SKILL.md:74-77 cover asking once, keeping the line until answered, the status reply leading with it, and the `! <command>` rule for a classifier denial. Met.
- Checklist 4 (doctor): at.py:763-769 has the exact message. The orchestrator narrowed it to `*/state.md`, and the test covers that ("before any run exists"). WARN keeps doctor at exit 0. Met.
- Checklist 5 (tests): all the listed hook cases are at test-hooks.sh:1036-1050, and the doctor present/absent cases at test-at.sh:227-240. I re-ran both after the orchestrator's edit: test-at 396/0, test-hooks 396/0.
- Shape: run-guard +10/15, at.py +8/15, skills net +9/12. No flags.
- Focus, injection: the question goes through `ascii` (printable 0x20-0x7E, no newlines) and is cut to 300. It reaches `at notify` only as one argv title (cut to 200) and as a stdin body. `at notify` runs the command without a shell, via `shlex.split` and argv (at.py:1592-1600). No eval.
- Focus, a DECLARED line that appears twice: awk matches `$0 == ENVIRON["D"]` and exits on the first equal line. That is the same line `grep | head -1` picked, because an earlier equal line would have matched grep first. ENVIRON carries the raw text, so regex characters in D are not an issue.
- Focus, empty question: `Needs you:` or `> Needs you:  ` gives an empty ASK, and `[ -n ]` skips the send (checked with sed). A Run: line with no line above it gives an empty q, so nothing is sent.
- Focus, never traps the session: the new block has no exit path, every pipeline failure gives an empty ASK, `notify_owner` is detached with all fds redirected, and the hook still prints `{}` and exits 0.
- Focus, dedupe: the key hashes only the question, not the job list, so a change in the jobs does not re-notify. The test checks the exact `ask-<cksum>` file in `sess-n.sent`.
- Consequences 1: the only caller of `notify_owner` with the new kind is :194. Its case list just gained ASK, and the other kinds are unchanged.
- Consequences 2: `ascii`, `cut` and `_run_capture` all return None or empty on failure. Doctor treats a None result as not set.
- Consequences 3: the new path writes `.sent/ask-<key>` through `at notify`, plus whatever the owner's command does. It logs nothing and does not change `.status`.
- Consequences 4: BLOCKED, DONE and HANDOFF notifications are untouched. The supervisor park and handoff branches come earlier and skip ASK, which is correct.
- Consequences 5: the question text is never logged. A notify failure is silent by design.
- Consequences 6: removing the supervisor gate fails test :1049. Removing ASK from the case list fails :1038. Keying on the whole message instead fails :1040. Removing the state.md narrowing fails test-at :229.

The only file my verdict depends on is /home/vi/work/repos/project_template/plugins/agents-core/hooks/run-guard.sh.
