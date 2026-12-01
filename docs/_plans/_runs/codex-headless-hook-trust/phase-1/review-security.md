## Status: DONE
## Verdict: PASS
## Findings: 4 (C:0 I:0 M:4)
## Categories checked: A01 access control (hook trust gate), A03 injection (argv; brief/repo content to code execution), A05 misconfiguration (DANGEROUS flags), A08 integrity (unreviewed code runs), LLM01 / Agentic (prompt injection, persistence), secrets/data exposure (no new logging)

**Findings**

1. [M] /home/vi/work/vitalii/repos/project_template/docs/_plans/codex-headless-hook-trust.md:67 — The plan says every hook source "is the owner's own". That is wrong for the shared ratio1 checkouts (`project_r1_redmesh`, `r1`, `edge_node`, `infra`), where other people commit. If a teammate commits `.codex/hooks.json` or a `[hooks]` table in `.codex/config.toml`, the hook runs on the next `at peer run` after a pull. It runs at `session_start`, before the model reads anything. The trigger is the checkout itself, so neither the prompt nor `--yolo` model behaviour is needed. These project paths are `trust_level = "trusted"` in `~/.codex/config.toml`, so the project's config layer loads. Today no repo on disk tracks a Codex hook file; I checked every `.codex/` under `~/work/*`. Cheap fix: in `Harness.run`, check `git -C <repo> ls-files .codex/hooks.json .codex/config.toml`. If a tracked hook source is found, print a warning to stderr, or leave the flag off for that run.
2. [M] plugins/agents-core/lib/task_run.py:260 — Hook trust was the only gate against planted hooks persisting. A `--yolo` run, or a prompt-injected peer, can append to `~/.codex/hooks.json`, a plugin cache, or repo `.codex/`. Before this change, the next headless run skipped that hook and an interactive `/hooks` review would surface it. Now every later headless run executes it. The marginal gain for an attacker is small, because `--yolo` can already persist through `~/.bashrc` and similar files. Add one line on persistence to the plan's Risks section. No code change needed.
3. [M] docs/_plans/codex-headless-hook-trust.md:65 — The plan does not verify that Codex loads project-level hooks under `-C`, or that untrusted project paths are excluded. Both claims are untested. The "cloned third-party repo" risk applies only if the clone's path is trusted or Codex ignores project trust for hooks. A one-off live probe would settle it: a scratch repo with a marker-writing `session_start` hook, run with and without a `[projects]` trust entry.
4. [M] plugins/agents-core/skills/subagent-protocol/references/peer-check.md:50 (also runtime-codex.md:67) — The docs say "the plugin's hooks run". That understates the scope: the CHANGELOG correctly says every enabled hook runs, including the user's `~/.codex/hooks.json` (the GSD hooks), warp, and repo hooks. Change "the plugin's hooks" to "every enabled hook".

**What passes**

- **Argv:** the flag is a fixed literal. No user, brief or config value reaches it, and `-C` is the resolved repo. `at task run` still refuses a different `code_repo` (task_run.py:1186), so the driver cannot be pointed at another checkout.
- **Brief:** a brief cannot widen the hook set before launch. Hooks load at session start, before the prompt is processed. A brief can only plant a hook for later runs, which is finding 2.
- **Flag scope:** the flag lasts one invocation only. Interactive trust state (`[hooks.state]`) is not changed.
- **Live evidence:** report.md shows the guard was skipped without the flag (the force-push ran) and blocked with it. The change is a net security gain: the agents-core dangerous-git and dangerous-bash guards now actually run under `--yolo`.
- **Report correction:** the planned "no `hook approval required` line" check was replaced with a better probe. Headless exec skips untrusted hooks silently, so the plan's premise was wrong.
- **No new data exposure:** no new error handlers or log lines; the argv in `driver.log` holds no secrets.
- **Tests:** no security tests were removed. Two assertions were added (test-at.sh:1034, test_task_run.py:153).

**Remaining accepted risk:** any hook source enabled on the owner's machine runs unreviewed in headless Codex. That is acceptable for owner-only tooling, given `--yolo`. Finding 1 is the one case where the trigger needs neither the owner nor the model, and it is the only mitigation worth coding.

## Summary: PASS. The change is a net gain because the guards now run. The plan's "all owner's own" claim fails for shared ratio1 repos, and a cheap warning on tracked `.codex` hook files would close that gap.

Report: docs/_plans/_runs/codex-headless-hook-trust/phase-1/review-security.md