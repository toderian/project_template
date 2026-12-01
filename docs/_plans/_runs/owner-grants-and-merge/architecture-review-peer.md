Peer: codex (model gpt-6-sol, effort default, cyber daybreak_blue), role plan-critic, 2026-12-01T07:00:35

## Status: BLOCKED

## Verdict: BLOCKED

### Scores

| Axis | Score | Delta | Evidence |
|---|---:|:---:|---|
| Assumption audit | 1 | — | [Claude’s `UserPromptSubmit` also fires for background and cross-session messages](https://code.claude.com/docs/en/hooks); plan treats it as proof owner typed grant. |
| Scope creep | 3 | — | Phases track stated goals; `idle_prompt` in [Phase 6](/home/vi/work/repos/project_template/docs/_plans/owner-grants-and-merge.md:293) extends beyond permission prompts. |
| Existing solutions | 4 | — | Code search found existing peer-stamp check in `block-dangerous-git.sh`, stop cap in `run-guard.sh`, and supervisor command table in `sup_guard.py`. |
| Minimalism | 2 | — | Seven phases touch shared files, but [Order](/home/vi/work/repos/project_template/docs/_plans/owner-grants-and-merge.md:326) omits overlaps; phases give no expected file or line shape. |
| Uncertainty | 1 | — | [Risks](/home/vi/work/repos/project_template/docs/_plans/owner-grants-and-merge.md:347) accept grant forgery and an ungranted code merge through hub misdetection, without an owner `Ruling:` accepting either gap. |
| **Composite** | **2.2** | **—** | Two axes at 1 require **BLOCKED**. |

### Issues found

- **Owner provenance fails.** A `UserPromptSubmit` payload has `.prompt` and can add context, but [Claude documents non-owner triggers](https://code.claude.com/docs/en/hooks). Phrase matching cannot establish D1’s “owner’s own typed message.” Store-path shell fences also do not establish provenance.
- **Hub classification can waive a code merge grant.** Plan explicitly says a repo containing ledger and code may count as hub and merge without grant ([Risks](/home/vi/work/repos/project_template/docs/_plans/owner-grants-and-merge.md:354)). This crosses D1–D3’s owner gate; optional `agents.hubAutoMerge false` leaves unsafe default.
- **Codex premise and build output conflict.** [Current Codex hook docs](https://developers.openai.com/codex/hooks) list `UserPromptSubmit`; [build.py](/home/vi/work/repos/project_template/scripts/build.py:68) copies every Claude event. Phase 1 says generated Codex hooks lack this event.
- **Phase 6 notification is a no-op as written.** It calls `notify_owner PROMPT`, but [run-guard.sh](/home/vi/work/repos/project_template/plugins/agents-core/hooks/run-guard.sh:105) accepts no `PROMPT` kind. Existing seed also has an explicit `Bash(gh pr merge*)` ask rule ([settings.json](/home/vi/work/repos/project_template/plugins/agents-core/seed/settings.json:30)); plan does not explain its replacement.
- **Phase boundaries and gate checks need precision.** Phases 1/3 share `at.py` and `block-dangerous-git.sh`; phases 2/3 share `execute-plan/SKILL.md`. Phase 2 points at `at pr merge` before Phase 3 creates it. Merge tests omit verify-failed, unreadable verification, and the mixed ledger/code repo that causes the stated hub risk.

### Required changes

1. Remove chat-to-grant path until owner provenance is demonstrable; use owner command path for D1, or specify and test a trusted provenance signal.
2. Make mixed ledger/code repos fail closed as code repos unless hub identity is unambiguous. Remove accepted ungranted-merge gap; any deliberate exception needs owner `Ruling:` quoted from chat.
3. Correct Codex event handling and `build.py` filtering; test generated hooks.
4. Fix notification kind and permission-rule interaction; add an actual notification test.
5. Correct phase overlap/order, add missing gate tests, and give each phase expected file changes and rough line ceiling.

## Status: BLOCKED
## Architecture verdict: BLOCKED
## Blocking findings: 2 — unauthenticated grants; hub misdetection permits ungranted code merge.
## Required plan changes: establish owner provenance; fail closed on mixed hub/code repos; correct Codex, notification, phase and test claims.
