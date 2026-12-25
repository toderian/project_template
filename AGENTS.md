# Contributing to agents-template

Rules for working **in this repository** (the marketplace itself). The contract that ships
to downstream repos is `plugins/agents-core/seed/AGENTS.md` — a different file with a
different audience. Read `README.md` first for the layout.

## Sources of truth vs generated files

Edit only the sources. Everything else is written by `python3 scripts/build.py`.

| Source of truth | Generates |
|---|---|
| `plugins/*/.claude-plugin/plugin.json` | `.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json`, `plugins/*/.codex-plugin/plugin.json` |
| `plugins/*/hooks/hooks.json` | `plugins/*/hooks/hooks.codex.json` |
| `plugins/agents-core/agents/*.md` | `plugins/agents-core/codex/agents/*.toml` (copied into the seed) |
| `plugins/*/skills/*/SKILL.md` with `disable-model-invocation: true` | that skill's `agents/openai.yaml` Codex policy |
| `plugins/agents-core/model-policy.json` | nothing; it is the source for each agent card's `model:` / `effort:`, which `build.py --check` compares with it |

Generated files carry a GENERATED banner: never hand-edit one, build and commit instead. Change a role's
model or effort in `model-policy.json` and its card together; `at models show` prints the result. A
downstream repo overrides the policy in its own `.agents/model-policy.json`.

## Before every commit

```bash
python3 scripts/build.py          # if you touched a source above
bash scripts/tests/run-all.sh     # build --check, plugin validation, hook/ledger/CLI tests
```

Install the gate once with `scripts/install-pre-commit.sh`; after that the pre-commit hook
runs `run-all.sh` on every commit — never bypass it with `-n`, fix the cause. The slow half of
`test-release.sh` runs only when a release file differs from `HEAD` and at every release. CI
(`.github/workflows/check.yml`) runs every part of it that does not need the Claude Code CLI.

Commit messages: `type: summary`, then `What changed:` / `Why:` / `Checks:` sections.

## Writing skills

Follow `agents-extras:writing-for-agents` for the prose (context pointers, the two loads, progressive
disclosure, completion criteria, pruning) and `agents-extras:write-a-skill` for the mechanics. The
rules below are the repo-specific constraints those two do not decide.

- One `SKILL.md` per skill, ≤ 500 lines. Longer material goes to `references/`,
  templates to `assets/`, executables to `scripts/`.
- A `SKILL.md` holds at most 18,000 characters: after a compaction Claude Code re-attaches only the
  first 20,000 of an invoked skill, and `scripts/tests/test_codex_compat.py` fails over the limit.
- Spec-shaped: what to do, in what order, with what checks — not an essay.
- `description` is harness-neutral ("Use when …"), ≤ 1,024 characters, and never names a
  specific product UI. It is the only thing the model sees before loading the skill.
- `disable-model-invocation: true` only for side-effect-heavy skills a human should start. Keep it
  as the source; `build.py` generates the matching Codex invocation policy.
- Keep `metadata.source` provenance when moving an existing skill.
- Put a skill in the plugin that matches its audience (see the table in `README.md`);
  `agents-core` stays small because it is always enabled.
- Name every skill by its full `plugin:skill` id (`agents-tasks:add-task`), never bare — including
  skills in your own plugin. Claude Code resolves skills by that id, and a bare name makes the reader
  guess the prefix. A bare core name sitting among prefixed ones reads as an elision and teaches the
  wrong guess, so there is no safe exemption.
- A skill points at its own `references/`, at `agents-tasks:task-ledger` for the task format, and at
  the seed routing table for everything else. Name a peer skill only to hand off to it, once, and
  never to describe how it works; two skills that each point at the other for "how" content are one
  skill with a seam in the wrong place.

## Versioning and release

All four plugins share one version. Bump them together:

```bash
scripts/release.sh <X.Y.Z>        # edits the four plugin.json, builds, tests, commits, tags v<X.Y.Z>
scripts/release.sh <X.Y.Z> --push # prints the push command; the agent issues it and the owner's git rules decide
```

Never edit a version by hand — `build.py --check` will fail on a marketplace that
disagrees with a manifest.

## Boundaries

- No vendored third-party code, skills or plugins. Point at their marketplaces instead.
- No new runtime dependencies: bash, `python3` (stdlib only) and `jq` for hooks.
- Downstream-owned content belongs in a `seed/` directory, never in a skill body.
