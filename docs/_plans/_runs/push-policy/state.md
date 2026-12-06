---
task: push-policy
task_file: docs/_plans/push-policy.md
runtime: claude
mode: risky
mode_reason: changes push/merge permission gates in hook code
base_rev: ba5e0bf
branch: master
work_mode: default-branch
autonomy: L1
current_phase: 1
updated: 2026-12-06T11:49:23
---
# Run ledger — push-policy

| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |
|---|---|---|---|---|---|---|---|---|
| 1 | committed | 1 | — | — | — | 0 | 820ee85 | — |
| 2 | committed | 1 | PASS | PASS | PASS | 0 | f1d1f1e | — |
| 3 | committed | 1 | PASS | PASS | PASS | 0 | 336f892 | — |
| 4 | committed | 1 | PASS | PASS | n/a | 0 | 1088062 | — |
Note: Execution: parallel (waves: 1: P1, P2; 2: P3; 3: P4) — P1 and P2 share no file or output; P3 needs P1's result and P2's reader; P4 edits the files P3 changed.
Decision: critique allowance exhausted after round 2; findings applied without a third critique
Decision: P1 (spike, no committed code) and P2 run together in one checkout: P1 writes only under docs/_plans/_runs/push-policy/phase-1/ and the scratchpad, P2 owns the code paths, so no lane worktrees
Note: P1 (spike, no code): result in phase-1/spike.md; evidence only, no review.
Verdict: P2 PASS (phase-2/review.md, 0 blocking, 3 findings (1 important, 2 minor), all fixed in fix round 1; phase-2/security.md PASS, 0 blocking, 7 minor). Fix round 1 applied by the implementer: test registered in run-all.sh, CLI-level test, broken-file detection through load(), temp file cleanup, unreadable file or dangling symlink reads deny, check() denies empty / refs/ / ":" targets, identity from the push URL.
Decision: P2 fix round 1 not re-reviewed — no blocking finding was open, each fix has a test, and the final whole-run review reads the full diff.
Note: P2 scripts/tests/test_git_rules.py is 159 lines against a Shape ceiling of 140: three tests added on review and security findings.
Note: P3 carries from the P2 security audit: fence import of git_rules and set_rule in block-dangerous-git.sh; "+main" prefix guard; rule key normalization check.
Interface: git_rules.check(identity|None, action, target) -> (verdict, rule_text); CLI python3 lib/git_rules.py check <identity|-> <push|merge> <target> prints "<verdict>\t<rule>"; grants.set_rule(identity, action, target, verdict|None); at grant rule <.|*|host/owner/name|slug> <push|merge> <branch|glob> <allow|ask|deny>; at grant rule unset ...
Note: P3 implementer reports grants.py +92 (ceiling +70), pr_merge.py +25/-1 (ceiling +20/-4); deviations listed in phase-3/implementer.md
Decision: unresolved push destinations take the strictest rule of the whole file, not the "*" entry only — the plan's rule let a wrapper word skip a repo's own deny (P3 security C1).
Decision: live-check rows for custom allow, deny and hub rules stay not run live — the store fence refuses agent writes to any grant store, hook unit tests under a temporary store cover them; the owner can run them after install.
Note: Phase 3 fix 1: code net block-dangerous-git.sh +90, grants.py +100, pr_merge.py +17 (ceilings +60, +70, +16): fences and strictest-rule logic added on three critical security findings.
Verdict: P3 PASS (phase-3/re-review-1.md 0 blocking, 1 important residual, 2 minor; phase-3/re-review-1-security.md PASS, 0 blocking, I:4 M:8, all rare); unfixed items in phase-3/followups.md.
Decision: P3 fix round 2 (six one-line follow-ups from the passing re-reviews) not re-reviewed — none was blocking, each has a test, and the final whole-run review reads the full diff.
Note: Phase 3 fix 2: code net about +8 (block-dangerous-git.sh, git_rules.py).
Interface: at pr merge --no-ask (ask neither parks nor takes a yes; required for a subagent); grants.py CLI: park, yes peek|take, prompt <session>; git_rules.strict(action, target); PARKED: = ask rule, owner's bare yes releases one retry; BLOCKED: = deny rule; scripts/release.sh --push prints the atomic git push line and pushes nothing.
Verdict: P4 review FAIL (phase-4/review.md: 2 important, 2 minor, all text), fix round 1, re-review PASS (phase-4/re-review-1.md, 0 blocking, 2 minor wording points, both then corrected). Security n/a: removal and text; the final whole-run review covers it.
Decision: P4 text net is +1 line (excluding CHANGELOG.md, measured at commit; the coordinator expected -1) against a target of about -20 — before this phase no live text described the rules file, PARKED:/BLOCKED: or the yes words; the description lives once, in git-discipline.
Note: P4 wording corrections after the passing re-review (CHANGELOG Checks bullet, merge sentence under an allow rule) not re-reviewed: text only, final review reads them.
Ruling: final review finding 1 (the plan's grep for the removed release phrase hits three negative tests) — not a defect: those tests prove the phrase now records nothing; the Done-when grep is read as "no live code or text", which holds.
Decision: no separate final security audit — P3 had two (the second PASS), the P3 follow-ups each have a test, P4 only removed code and changed text.
Note: final fix batch: release-line hook tests, at doctor push URL, describe() for a hub, comment leftovers; set_rule keeps its own temp-file write (the other writers are not 1:1); grants.set_hub still reads the fetch URL (follow-up).
Verdict: final review PASS after ruling and fix batch; full suite at 1088062: run-all ok, test-at 855/0, hooks 1183/0; after the batch: hooks 1187/0, test_git_rules 18 OK, test-at 855/0.
Verified: PASS 2026-12-06T12:27:41+00:00 sha256:7278ce97f9b47cd6d1dd84dc1a2b1ebc05c4765e7fca318fde5c6c653571c936 committed
