# Phase 1 findings, round 1

Sources: review-spec.md (PASS, 4 M), review-quality.md (FAIL), review-security.md (FAIL).
Address every numbered item; the orchestrator's ruling under an item says how.

1. [C] plugins/agents-core/lib/grants.py:_code_elsewhere — `Repos` slugs are compared with the checkout's directory name, so a mixed code+ledger repo can pass as hub (`project-template` vs `project_template`). (review-quality.md #1)
   Ruling: resolve slugs through `.local/repos.map` (and the repo's own slug in `.config/repos.project.md` when present); a slug that cannot be resolved to a different checkout means "not elsewhere" → not hub. Add the dash/underscore test with a temp dir name that differs from the slug.
2. [I] grants.py:owner_only_match — a bold label `**Owner only:** merge, push` leaves `**` and fails to match. (review-quality.md #2)
   Ruling: strip markup after the colon too; add a bold-label assert.
3. [I] plugins/agents-core/hooks/block-dangerous-git.sh:284-289 — the `at grant` deny matches `STRIPPED_COMMAND`, so `"at" grant merge X`, `bash -c "at grant merge X"`, `python3 "$P/lib/at.py" grant merge X`, `echo grant merge X | xargs at` pass. (review-quality.md #3, review-security.md #1)
   Ruling: match on `NO_QUOTES` (quote characters removed, content kept), the way the push check does; exempt only the message argument of `git commit -m/-F`. Cover `at`, `at.py`, `xargs … at`. Tests for each listed form.
4. [I] block-dangerous-git.sh:280 — `python3 -c "…import grants…"` and a store path built from variables pass. (review-security.md #2)
   Ruling: deny `import grants` / `from grants` (and `grants.record`) in any python invocation, on `NO_QUOTES`. The variable-built path is the same-uid limit the plan's Risks accept: no fix, but add one line to the hook comment saying so.
5. [I] grants.py:173 / owner-grant.sh — an agent can run `claude -p "allow merge T-1"` (or `codex exec`) in the owner's repo; no wrapper, no env flag, so the child session records a grant. (review-security.md #3)
   Ruling, two parts:
   a. The hook records nothing when `CLAUDE_CODE_ENTRYPOINT` starts with `sdk` (headless `-p`), or when the payload or env marks a non-interactive session; if you can confirm the variable's value for `-p` from the installed CLI without a model call, record what you found in the report, else say it is unverified.
   b. block-dangerous-git.sh denies an agent Bash command that starts `claude` or `codex` (any path, `exec`, `-p`) when its `NO_QUOTES` text holds a grant phrase (`allow merge`, `revoke merge`, `autonomy strict|decide|full`). Tests for both.
6. [I] grants.py:293 — the hub marker `git config agents.hubRepo true` is agent-writable, so an agent can turn a code repo into a hub and skip the merge grant. (review-security.md #4)
   Ruling: drop the git-config marker. The explicit marker becomes an owner grant: `at grant hub <path>` / `at grant unhub <path>` writes `hub.json` in the grant store under that repo's key (same fences: agent Bash denied). The supervisor profile `hub` stays as the second marker. Update tests. The orchestrator updates the plan text.
7. [M] grants.py:149-163 (record) — a multi-scope write can be left partial on OSError/timeout, against the "all or none" docstring. (review-security.md #5, review-quality.md #4)
   Ruling: write every temp file first, then rename all; on failure remove the temps. Reuse `sup_state.read_json` / `write_json` where they fit (quality #4) — only if that does not create directories as a side effect.
8. [M] plugins/agents-core/hooks/owner-grant.sh:30-35 — the hook copies the `at notify` call instead of `notify_owner GRANT`; the `GRANT` case in run-guard.sh is dead and `--event`/`--session` are dropped, so repeated grants notify again. (review-spec.md #1)
   Ruling: pass `--event grant-<hash of the recorded lines>` and `--session <session_id>` in the hook's call, and remove the now-unused `GRANT` case from run-guard.sh's notify_owner (keep run-guard.sh otherwise untouched).
9. [M] plugins/agents-core/hooks/tests/test-hooks.sh — only `allow merge <task>` goes through the hook; no typed `pack NAME` or `autonomy … profile NAME` prompt. (review-spec.md #2)
   Ruling: add one hook test with a `pack` scope and one with `autonomy … profile`.
10. [M] plugins/agents-core/lib/at.py:1900 — `sub.add_parser("peer",help=` lost its space. (review-spec.md #3, review-quality.md #5)
    Ruling: restore it.
11. [M] scripts/tests/test-at.sh — `a profile merge grant is refused` and `… exits 1` assert the same thing. (review-quality.md #6)
    Ruling: fold into one assert.

Noted, no code change this phase:
- review-spec.md #4: Phase 2's merge gate must read grants under the ledger (hub) repo's key, not the PR repo's. Carried to the Phase 2 brief.
- review-security.md #6: `code_repo:` in agent-written `state.md` can make a docs-only PR a hub PR. Accepted by the plan (reach limited to `docs/` and `.config/`); the CHANGELOG names `.config/`.
- review-security.md recommendation 4 (notify on every grant use at merge time): carried to the Phase 2 brief.
