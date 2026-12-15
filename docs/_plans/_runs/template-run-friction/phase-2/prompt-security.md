# Security brief: P2 (security-auditor), read-only
Repo: /home/vi/work/vitalii/repos/project_template (HEAD 0039a6f, uncommitted). Do not edit.
Inputs: docs/_plans/_runs/template-run-friction/phase-2/diff.patch, plugins/agents-core/hooks/coordinator-tools.sh, plugins/agents-core/lib/plan_receipt.py, plugins/agents-core/hooks/run-guard.sh, plan heading "### P2" in docs/_plans/template-run-friction.md.
Question: can a coordinator session, mid-run, get past the tool fence through the new receipt check? Cover:
- forged receipt (a line or file the session writes or a command it runs);
- stale receipt (state file edited after the receipt, old receipt reused);
- foreign receipt (another run's or repo's receipt or state file accepted);
- state file the session can write (marker lists state paths it controls);
- path tricks (symlinks, .., relative paths, spaces or newlines in marker lines, cwd changes).
Reply in at most 15 lines: verdict PASS or FAIL, each finding with file:line and severity.
