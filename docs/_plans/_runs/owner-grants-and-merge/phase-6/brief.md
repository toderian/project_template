# Phase 6 brief: permission prompts notify the owner

## Source
Plan: docs/_plans/owner-grants-and-merge.md. Read "Goal", "Constraints", "### Phase 6". Phases 1-5
done (last 0ad8c45). Read plugins/agents-core/hooks/run-guard.sh (`notify_owner`, the existing kinds,
event keys/once-only, `sup_event`/`sup_signal` for supervised workers), plugins/agents-core/hooks/hooks.json,
scripts/build.py (`CODEX_HOOK_EVENTS` allowlist: Notification must NOT reach hooks.codex.json).

## Checklist
Every step and check under "### Phase 6".

## Orchestrator notes
- Work mode default-branch on master; autonomy L1 (edit and test only; no commit).
- Scope fence: plugins/agents-core/hooks/run-guard.sh (or a tiny new entry script under hooks/ that
  sources run-guard's notify code, if that is cleaner; say why), plugins/agents-core/hooks/hooks.json,
  plugins/agents-core/hooks/hooks.codex.json only via `python3 scripts/build.py` (must stay without
  Notification), plugins/agents-core/hooks/tests/test-hooks.sh, plus scripts/tests/test-codex-live.sh
  and scripts/tests/test_codex_compat.py only if the hook command count they assert changes for the
  Claude file (Codex must keep `(.hooks | has("Notification") | not)`).
- The Notification hook must never block or slow the session: exit 0 always, bounded `timeout` on any
  `at` call, fail open with no `jq`.
- The message text comes from the harness payload: notify with printable ASCII only, capped
  (follow the existing notify sanitising); the once-only key is a hash of the message.
- Supervised worker (`AGENTS_SUPERVISOR` set): queue notice of kind `prompt` via the existing
  watcher/sup event path, not a direct notify.
- No downstream names. Bash/jq/stdlib python3. Target about 100 changed lines.
- Run test-hooks.sh and `python3 scripts/build.py --check`.
