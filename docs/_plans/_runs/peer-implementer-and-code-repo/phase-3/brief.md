# Phase 3 brief: a stale plugin cache shows at session start

## Context

Repo: agents-template (plugin marketplace: skills, hooks, the `at` CLI). Plan:
docs/_plans/peer-implementer-and-code-repo.md. Read "Why + scope" and "### Phase 3"; they are the spec.

Observed defect: `~/.claude/plugins/known_marketplaces.json` has entry `agents-template` with
`installLocation` = this checkout (marketplace at 1.19.5), but the newest Claude cache
`~/.claude/plugins/cache/agents-template/agents-core/<v>` is 1.14.0. Sessions run 1.14.0 hooks and
the `at` resolver picks 1.14.0, silently. Nothing tells the owner to run `at update`.

Existing code in `plugins/agents-core/lib/at.py` to reuse (do not duplicate):
- `cached_plugins_for_harness(harness, home)` -> {plugin: sorted versions} (see its use at ~line 782,
  `_active_cached_plugin_root`); `MARKETPLACE` constant.
- `drift_items(repo)` / `cmd_doctor_drift()` (~line 914-971): `at doctor --drift`, run by the
  session-start hook `plugins/agents-core/hooks/session-drift.sh`; prints one line or nothing, always 0.
- `cmd_doctor` / `_repo_doctor_findings` / `_print_doctor_findings` (WARN/ERROR tuples).
- Check how versions are compared elsewhere in at.py (a version-key helper may exist); reuse it.

## This phase

Checklist:
- [ ] `installed_behind(home: Path) -> str | None` in at.py: read `<home>/.claude/plugins/known_marketplaces.json`,
      entry `agents-template` -> `installLocation`; read
      `<installLocation>/plugins/agents-core/.claude-plugin/plugin.json` `version`. For each harness
      (`claude`, `codex`) whose cache has agents-core versions, compare the newest cached version with
      the marketplace version (numeric compare, not string). When any cache is older, return one line
      naming harness(es), cached and marketplace versions, and `at update`, e.g.
      "agents-template: installed plugins are behind the marketplace (claude cache 1.14.0 < 1.19.5); run `at update`."
      Return None when equal/newer, no entry, no cache, or any read/parse error (fail silent).
- [ ] `at doctor --drift` prints that line too (before or after the seed-drift line; still exit 0,
      still cheap: file reads only, no subprocess).
- [ ] `at doctor` adds it as a WARN finding.
- [ ] Tests in `scripts/tests/test-at.sh` (find how existing doctor tests set HOME; use a fake HOME
      dir): cache 1.14.0 + marketplace 1.19.5 -> `at doctor --drift` output names 1.14.0, 1.19.5 and
      `at update`, and `at doctor` shows WARN; equal versions -> no such line; missing
      known_marketplaces.json -> no line, exit 0. Also verify 1.9.0 < 1.14.0 (numeric).

Shape: at.py +35 max; tests +20 max.

## Orchestrator notes

- Work mode default-branch, autonomy L1.
- Scope fence: plugins/agents-core/lib/at.py, scripts/tests/test-at.sh.
- Repo rules: AGENTS.md at the repo root (python3 stdlib only).
- Use `plugins/agents-core/bin/at`, never the `at` on PATH (it is the stale 1.14.0 cache).
- Run `bash scripts/tests/test-at.sh` (name a command over 3 minutes and stop). Do not run run-all.sh.
- Do not commit, stage, stash or switch branches. Do not start agents. Another commit may be in
  progress in this repo: do not touch git index or files outside the fence.
