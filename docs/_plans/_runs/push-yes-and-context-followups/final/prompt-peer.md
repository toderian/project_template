Stage: both
Task description: Review the completed execution of this approved plan as a whole. Also give the simplicity judgement: judge avoidable complexity (duplicated wiring, guards coordinating other guards, abstractions with one caller, files that grew in a phase meant to shrink them, one behaviour tested at several layers, near-duplicate cases, fixtures copying derived data); tag each such finding delete | shrink | reuse | yagni. FAIL when a flagged file or test ratio has no justification in the plan, the run ledger or the reports, or when code net exceeds a Shape: line the plan states.
Context: docs/_plans/push-yes-and-context-followups.md (whole-plan acceptance: heading "Done when"; scope headings P0 to P4 with their Shape: lines), docs/_plans/_runs/push-yes-and-context-followups/state.md (Ruling: and Decision: lines are decisions, not defects), range 20a58a4..481eaf5, diff at docs/_plans/_runs/push-yes-and-context-followups/final/diff.patch.
Decisions to respect (from state.md): P3 scope = no-save-path gap + wider SubagentStop matcher; P3 foreground updatedToolOutput path dropped (spike negative); P4 includes removing the .ctx precondition, widening the prefilter and a PreToolUse Agent matcher; P3 Shape ceiling read as net lines; P1 security advisories after fix 2 go to followups; Phase 2 wording items go to followups; Phase 4 HANDOFF docs reworded, no hook change; live probe moved after release.
Size: docs/_plans/_runs/push-yes-and-context-followups/size.md (whole run; Flagged: lines need a reason; an unjustified fixture or test-ratio flag is critical). Make one pass across phases for tests duplicated between phases and fixtures duplicating each other.
Followups (known, open): docs/_plans/_runs/push-yes-and-context-followups/architecture-followups.md, docs/_plans/_runs/push-yes-and-context-followups/phase-0/followups.md, docs/_plans/_runs/push-yes-and-context-followups/phase-1/followups.md, docs/_plans/_runs/push-yes-and-context-followups/phase-2/followups.md, docs/_plans/_runs/push-yes-and-context-followups/phase-3/followups.md, docs/_plans/_runs/push-yes-and-context-followups/phase-4/followups.md.
Acceptance: every plan criterion in "Done when" is met; required checks pass and are meaningful; phase commits are scoped, with no unrelated cleanup; no blocking regression, security or maintainability problem remains.
Consequence checklist, each item answered in ## Evidence as one line, or n/a: <why>:
1. every caller of a function whose signature, return values or errors changed;
2. the full behaviour of helpers the change starts relying on (fallthrough and default branches);
3. every newly reachable path: what it writes, publishes, logs;
4. other paths in the same flow that can break the same invariant;
5. failure paths: what is logged or persisted, before or after redaction;
6. each new check or test: name the input that makes it fail for the bug class.
A consequence that breaks an invariant or loses data or evidence is critical.
Scope fence: read-only; do not edit files.
Reply format: first line "Verdict: PASS" or "Verdict: FAIL"; then findings, each with severity ([C] critical, [I] important, [M] minor), origin (diff) or (pre-existing), file:line and the smallest fix; then ## Evidence; at most 40 lines. The reply is saved to docs/_plans/_runs/push-yes-and-context-followups/final-review-peer.md.
