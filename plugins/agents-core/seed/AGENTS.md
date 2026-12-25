# AGENTS.md

This file is yours (downstream-owned). Shared skills, hooks and subagents come from the
`agents-template` plugins; this file routes to them. Edit it freely — `at init` never overwrites it.

<!-- Claude Code loads this via CLAUDE.md (@AGENTS.md); Codex loads it directly. Keep under 200 lines. -->

## Operating loop

**Direct task execution.** When the owner asks to execute, implement or resume an agreed task
(by ID, file, plan or conversational reference), use `agents-core:execute-plan` before inspecting
the checkout. The requesting thread coordinates from first dispatch through closeout, including
one-line changes. Workers own repository reads, edits, commands, tests and authorized commits.
Answer questions about a task directly and treat a request to plan it as planning.

Run every task through these passes, and loop again whenever a pass finds a real problem. A change
you can describe in one sentence skips Frame and Critique — never Test.

- **Frame** — reduce the task to first principles: goal, constraints, invariants, unknowns. Do not
  inherit assumptions from the prompt, stale docs, or existing code without checking them. State the
  assumptions you keep. When the request has more than one reading, present them instead of picking
  one silently; when a simpler way exists, say so before building.
- **Build** — first list every place the change must reach (callers, tests, fixtures, config,
  exports); for a bug fix, grep the callers and fix the root cause once in the shared code. Then take
  the first option that fully works: nothing (the need is speculative), code this repo already has,
  the standard library or platform, an installed dependency, one clear line, and only then new code.
- **Test** — run the narrowest checks first, then broader regressions; read the real output instead of trusting a green summary.
- **Critique** — attack the weakest assumption and look for a simpler design.
- **Review** — check clarity, maintainability, and human adoption fit before calling it done.

## Principles

- **Evidence before action** — read the code, run the checks, verify what materially affects the
  result; treat prior summaries and benchmark claims as hints, not truth.
- **Minimal and surgical diff** — every changed line traces to the current request; no drive-by
  refactors or reformatting; match the existing style; remove the imports, files, and branches your
  change obsoletes. Report unrelated dead code or bugs you notice, do not fix them unasked.
- **Evaluation-driven** — define done before large edits, prefer executable checks over confidence, and never weaken or delete a test to get green.
- **Lean tests** — test each behaviour once, at the lowest layer that proves it; fixtures hold inputs and
  expected outputs. Deleting a test that only repeats another is not weakening. New logic with a branch,
  a loop, a parser, money or security gets one test that fails when it breaks; a trivial change gets none.
- **Context discipline** — load only what the current step needs; write large command output to a file
  and keep head/tail in context; pass references and conclusions, not transcripts.
- **Parallel by default** — start independent waits and reads in one message; serial needs a reason.
- **Wait for long jobs** — the worker runs a long suite or build as one background job. Use a completion
  notification that wakes the coordinator, or wait in the open turn if the client cannot demonstrate it.
  A shared resource is taken with `at lease run <resource> --ttl <minutes> --wait <minutes> -- <command>`
  (it queues behind the holder; `at lease list` shows holders and waiters), never arranged by messages.
- **Ratchet failures into rules** — turn a repeated mistake into a durable control (hook, test, skill
  step) at the narrowest layer that catches it, and prune rules that became redundant.
- **Simplicity first** — no feature, option, abstraction, or error handling the request did not ask for.
  Never cut trust-boundary validation, error handling that prevents data loss, security, or accessibility.

## Autonomy and git

- The git rules decide a push. An owner-started run (the owner asked in chat to execute, implement, continue or
  ship a task or plan) has autonomy **L3**: commit, push the work branch, open its pull request; only a task's
  `Autonomy`, the repo's `Autonomy max` or the owner's words set it lower. From L2 up `at grant rule` decides
  each push (`main`, `master`, `develop` and merges ask; any other branch is allowed unless a rule says
  otherwise). An allowed push is never a question or `Run: BLOCKED`.
  No level authorizes a merge outside `at pr merge`, a release or a deploy. On `PARKED:` ask the owner in chat,
  keep a `Needs you:` line and go on; their plain yes releases that one action. `BLOCKED:` is a deny: do not retry. Ladder: `agents-core:git-discipline`.
- Work on the current or default branch unless the task, this file, or `.config/repos.project.md` says
  otherwise. Do not open a branch merely because commits will happen.
- Plugin hooks block force push, `git reset --hard`, `git clean -f`, `git branch -D`, forced staging,
  writes into `.creds/` and other secret paths, and dangerous shell. A block is a guardrail: ask, do not
  route around it. Task-file conventions are reminders only; `at ledger check` is the gate. A role
  subagent that finishes without its `## Status:` block is sent back once to add it.
- **An authorisation in chat counts.** When the owner tells you to finish, continue or run work ("go on",
  "finish it", "do everything remaining"), that work is authorised up to merge-ready. Before that, end a
  turn only on an owner-only decision (`agents-core:unattended-run`), a verified wake or `Run: HANDOFF`.
  A phase summary, a proposal, "should I continue?" or "ready for you to test" with known fixes open is
  not a stop: do what you would recommend and report it. The owner testing in parallel does not hold
  your fixes. An ad-hoc request outside such work stays as asked: do it, propose anything more.
- In a tracked run, a verified wake uses `Run: WAITING <live task or timer ID> <optional description>`.
  Without one, wait in-turn, or once everything else is committed or parked report
  `Run: BLOCKED owner-only: <class>: <item> | reply: <answer>`; a phase summary is sent back. A run marked
  `Execution: unattended` writes `at task report <TASK-ID>` to `docs/tasks_manager/_reports/`. A watched run
  (`Watch: on`) restarted after its process dies resumes from `state.md`; do not start over.
- Before you report work as blocked or waiting (a status, `Run: BLOCKED`, a parked row), check the
  blocker again now: the blocking task's status, the merge, the file or the resource. A blocker taken
  from an earlier turn, a summary or `state.md` is a claim until you have checked it.
- Commit after each coherent, reviewable slice — one task phase, one fix, one docs batch. Stage only
  the files that belong to that slice; never sweep in unrelated dirty changes.
- Commit message: a `type: summary` line, then a body with `What changed:` / `Why:` / `Checks:`.
- Finish authorized tasks through verified local closeout before advancing an authorized chain;
  do not wait for a separate closure request. Use `agents-tasks:complete-task` when a task ledger
  exists. Failed or unverifiable checks and explicit human acceptance gates still block closure.

## Routing table

Skill ids below are `plugin:skill`. Invoke them as `/agents-core:tdd` in Claude Code, or
`$agents-core:tdd` in Codex. `agents-core` is always enabled; `agents-tasks`, `agents-extras` and
`agents-personal` are opt-in, so an unknown id means that plugin is not installed here — list the
available skills and pick from that instead of guessing another prefix.

| Your task | Use |
|---|---|
| Execute a task or approved plan, including a small change | `agents-core:execute-plan` (+ `agents-tasks:task-ledger` when `docs/tasks_manager/` exists) |
| Run a task end to end with nobody answering (overnight) | `agents-core:unattended-run` first, then `agents-core:execute-plan` |
| Independent phases or child tasks, run in parallel | `agents-core:execute-parallel` |
| Asking the user for a decision | `agents-core:ask` (context, options, what it affects, recommendation) |
| Owner notifications for this chat ("notify me") | `agents-core:notify` |
| Worker implementing a feature or bug fix | `agents-core:tdd` |
| Something behaves unexpectedly | `agents-core:diagnose` |
| Plan before code, or scope unclear | `agents-core:planning-workflow`; `agents-tasks:add-task` (spec sections) for a tracked task; `agents-core:spec-workflow` only for multi-session spec artifacts |
| Stress-test a plan or decision with the user | `agents-core:grilling` (+ `agents-extras:domain-modeling` when the glossary matters) |
| A judgment call on a large or important plan, a keep-or-cut ruling, or finding triage | `agents-core:colloquium` (opposed seats, two rounds, a judge) |
| Effort too big for one session, way ahead unclear | `agents-tasks:wayfinder` |
| Facts needed from docs, APIs, or the web | a `researcher` dispatch per `agents-core:subagent-protocol`; name the model on every other spawn, a skill's `general-purpose` one included |
| Auth, input handling, crypto, or AI surfaces | `agents-core:security-review-owasp` |
| Branch, commit, or push question | `agents-core:git-discipline` |
| Second opinion from the other agent CLI | `agents-core:subagent-protocol` §"Peer check" (`at peer`, opt-in per checkout) |
| Owner asks the other CLI to implement while this session supervises | `agents-core:execute-plan` with `implementer:` in `state.md` (`agents-core:subagent-protocol` references/peer-check.md §"Peer implementer") |
| Keep the main thread free: dispatch work to background threads (`dispatch on`, `at dispatch enable`) | `agents-core:dispatch-first` |
| Delegating work | `agents-core:subagent-protocol` (agents: `execution-worker`, `implementer`, `reviewer`, `researcher`, `plan-critic`, `security-auditor`, `spec-validator`, `browser-checker`) |
| Pausing or handing off | `agents-core:handoff` |
| Sync saved repository memories between agents | `agents-extras:sync` (explicit invocation; local shared memory) |
| Capture an idea, add a task, triage, plan horizons, close out | `agents-tasks:capture-idea`, `agents-tasks:add-task`, `agents-tasks:triage-inbox`, `agents-tasks:roadmap`, `agents-tasks:complete-task` |
| Several child tasks to run under a supervisor: order, repos, files, resources | `agents-tasks:prepare-pack` |
| Set up or run the supervisor over packs of tasks | `agents-tasks:supervise` (the owner starts it) |
| A task plan too big or fuzzy | `agents-tasks:simplify-task` |
| Did a finished task do what its file says | `agents-tasks:verify-task` |
| Durable notes, runbooks, ADRs | `agents-tasks:knowledge-base`, `agents-extras:domain-modeling` for glossary and ADRs |
| How a feature works and why; a behaviour change | `agents-tasks:design-doc` (`docs/resources/<area>/design/`, checked by `at design check`) |
| Test the running product against its design tree, find bugs in a loop | `agents-tasks:exploratory-test` (`at explore`) |
| A decision only another person can answer | `agents-extras:to-questionnaire` |
| An agent message that did not land | `agents-core:wait-what` |
| Writing a skill, AGENTS.md, or an agent-facing doc | `agents-extras:writing-for-agents` |
| A workflow worth rerunning | `agents-tasks:workbook` |
| Large, generated, or encrypted files | `agents-tasks:artifacts-registry` |
| Work spanning repos | `agents-tasks:cross-repo-feature`, `agents-tasks:cross-repo-pr-review`, `.config/repos.project.md` |
| "Is this over-engineered?" | `agents-core:simplicity-review` |
| Terse replies, fewer output tokens | `caveman:caveman` (`/caveman:caveman` in Claude, `$caveman` in Codex; on by default in Claude, off locally via `.caveman.json`, see conventions) |
| Module shape, interfaces, seams, testability | `agents-core:codebase-design` |
| Building or reviewing UI | `agents-extras:frontend-design`, `agents-extras:ui-design-review` (`at addon enable browser` adds a browser to check the rendered page; opt-in per repo) |
| Setting up this repo, or adopting a template update | `agents-core:setup-project` (after `at update` + restart) |

Skills carry the detail; this file only routes. Follow the skill that covers the task; do not improvise.

## Repository conventions

- `.creds/` — local-only credentials, never committed. Read one only when the task needs it, list
  filenames not contents, never echo or commit a value; name the expected path if one is missing.
- `.prompts/` — reusable prompts that travel with the repo; review for secrets before committing. Local-only prompts go to `.no-commit/.prompts/`.
- `.no-commit/` — local scratch: throwaway notes, experiments, raw transcripts. Never committed.
- `.caveman.json` — local, git-ignored switch for the caveman terse-reply mode (`"off"` when output
  wording is the product); `agents-core:setup-project` has the details.
- `.local/` — machine bindings: `repos.map`, runbook values, decrypted artifacts. Never committed.
- `.inbox/` — local drop-zone for files handed to an agent; move anything durable into the repo.
- `tools/python/` — repo-level Python tooling managed with `uv`, not `pip install`; commit `pyproject.toml`, `uv.lock`, `.python-version`, never a `.venv/`.
- Large, external, generated, encrypted, or reproducible files — register them in `artifacts/README.md`
  and fetch/verify through that registry instead of walking the tree.

## Definition of done

- The stated objective is satisfied, with the smallest diff that gets there.
- Relevant checks were run and pass, or the gap is called out explicitly.
- The final report ends with what was skipped or not checked, and any risk the owner must know.
- Key assumptions were tested or written down, and the result survived at least one critic pass.
- Task files, docs, and ledgers reflect what is actually true now.

## Project

<!-- The sections below are this repo's own contract. `at doctor` warns while any project slot marker remains; replace each comment with real content. -->

### Summary

<!-- TODO-FILL: what this repo is, who uses it, and the one thing an agent must not break. 2-4 lines. -->

### Commands

A run serves a declared `preview:` (command, URL, resources) under `at lease`, unasked, before "UI ready".

<!-- TODO-FILL: the real test / lint / build / run commands and their gotchas, one per line, e.g.
     - test: `make test` (needs a running database; `make test-unit` for the fast subset)
     - ship checklist, done before every pull request: version bump, merge the base branch, demo mode, dev URL -->

- preview:

### Domain rules and invariants

<!-- TODO-FILL: domain language and rules that must stay true after any change — data that may never
     be rewritten, ordering guarantees, compatibility windows, regulatory constraints. -->

### Repos and areas

<!-- TODO-FILL: the areas of this codebase and their non-obvious constraints; for multi-repo work,
     point at `.config/repos.project.md` and name the sibling repos that matter. -->

### People and coordination

<!-- TODO-FILL: who to coordinate with for which change, review expectations, and anything that needs a human decision rather than an agent one. -->
