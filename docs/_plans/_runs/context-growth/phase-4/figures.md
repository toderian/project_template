# Figures — phase 4 (phase worktree, tracked files outside `docs/`)

Patterns (case-insensitive): 110k, 110 k, 110,000, 110_000, 110000, 110010, 120000, 120,000, 120010, ctx-110, 170k, 170,000, 170000, 180000, 169, or "coordinator" and "budget" on one line. Long lines are cut at 220 characters.

Lines with the old figure or old fixture values: 2: `CHANGELOG.md:330`, `plugins/agents-core/lib/review_policy.py:182`.

- `CHANGELOG.md:330` states the old 110k budget as release history.
- `plugins/agents-core/lib/review_policy.py:182` is the git symlink file mode, not a budget.

Other matches that are not this budget: `169` in `CHANGELOG.md` is a Codex CLI version; `180000` in `scripts/tests/test-at.sh` is an `autoCompactWindow` value.

## `CHANGELOG.md`

- 330: `` - **Context budget on by default.** An armed Claude Code coordinator gets the 110k context budget on by default, ``
- 867: `` - Release checks expect Codex CLI 0.171.0 (was 0.169.0); CI tests 0.147.0 and 0.171.0. ``
- 940: `` - Release checks expect Codex CLI 0.169.0 (was 0.167.0); CI tests 0.147.0 and 0.169.0. ``

## `plugins/agents-core/hooks/context-guard.sh`

- 22: `` [ "${2:-}" = codex ] && export AGENTS_CODEX=1  # hooks.codex.json adds the word; at keeps Codex on the pre-coordinator budget rule ``

## `plugins/agents-core/hooks/tests/test-hooks.sh`

- 2489: `` # P4: an armed coordinator has a 170k budget that autoCompactWindow does not turn off, checked without a prior commit ``
- 2491: `` rm -f "${AGENTS_RUN_GUARD_DIR}/${CS}".ctx; usage_line 180000 > "${WORKDIR}/ctx-over.jsonl" ``
- 2499: `` check "p4 context: a coordinator over 170k is refused at phase start although autoCompactWindow is set" "${CTX_TEXT/200010/180010} rc=2" \ ``
- 2503: `` check "p4 context: a coordinator under 170k starts the phase" "rc=0" "$(ctx_hook pre "${WORKDIR}/ctx-small.jsonl" 'at task phase start GRD-001 2')" ``
- 2504: `` usage_line 169989 > "${WORKDIR}/ctx-169999.jsonl"; usage_line 169991 > "${WORKDIR}/ctx-170001.jsonl" ``
- 2505: `` check "p4 context: a coordinator at 169,999 starts the phase" "rc=0" "$(ctx_hook pre "${WORKDIR}/ctx-169999.jsonl" 'at task phase start GRD-001 2')" ``
- 2516: `` check "p4 context: without the coordinator line autoCompactWindow still turns the budget off" "rc=0" \ ``
- 2519: `` check "p4 context: an armed Codex coordinator keeps the pre-P4 rule (window set: no budget)" "rc=0" \ ``

## `plugins/agents-core/lib/at.py`

- 2049: `` a positive integer repo autoCompactWindow disables the budget, except for a Claude --coordinator marker (COORDINATOR_BUDGET).""" ``
- 2057: `` budget, _ = guard_budget(_git_context_budget(), _guard_windows(), 'meta\tcoordinator\ton' in marker.read_text('latin-1').split('\n') and not os.environ.get('AGENTS_CODEX')) ``
- 2068: `` usage = ("usage: at run-guard arm [--coordinator] [--watch [--allow-bypass] [--budget-usd N] [--max-resumes N] [--interval S] " ``

## `plugins/agents-core/lib/context_doctor.py`

- 10: `` COORDINATOR_BUDGET = 170000  # an armed Claude coordinator: the restart base (65k to 90k) plus two phases (about 45k each) ``
- 17: `` def guard_budget(value, windows, coordinator=False): ``
- 24: `` return COORDINATOR_BUDGET, "coordinator" ``

## `plugins/agents-core/lib/review_policy.py`

- 182: `` return "120000", os.fsencode(os.readlink(path)) ``

## `plugins/agents-core/lib/sup_tick.py`

- 262: `` coordinator model, `at models resolve coordinator`; no budget, a ``

## `plugins/agents-core/skills/execute-plan/SKILL.md`

- 142: `` Past the context budget (~150k tokens; ~170k for the armed coordinator) do not start another phase: finish the ``

## `plugins/agents-core/skills/execute-plan/references/context-budget.md`

- 3: `` A coordinator armed with `at run-guard arm --coordinator` on Claude Code has a budget of about 170k even when ``
- 6: `` re-read `state.md` before the next row. Past ~150k tokens of context (170k for the coordinator; `git config agents.contextBudget` sets both), do not start ``
- 89: `` - `context-guard.sh codex` sets `AGENTS_CODEX`, which keeps Codex on the pre-coordinator budget rule. ``

## `plugins/agents-core/skills/execute-plan/references/watch-and-heartbeat.md`

- 6: `` `at run-guard arm --coordinator --watch --budget-usd <its watch budget> --max-resumes <its restarts> <TASK-ID>`, ``

## `scripts/build.py`

- 89: `` for hook in group["hooks"]:  # the 170k coordinator budget is Claude only: context-guard.sh reads the marker ``

## `scripts/tests/test-at.sh`

- 641: `` printf '{"autoCompactWindow":180000,"autoCompactEnabled":false,"env":{"DISABLE_AUTO_COMPACT":"1"}}\n' \ ``
- 645: `` assert_stdout_contains "$ctx_out" "checkout window = 180000 (settings.local.json)" "doctor reports local window override" ``

## Checks (run in the phase worktree)

- `python3 scripts/build.py --check`: exit 0, `build: ok`
- `python3 scripts/tests/test_codex_compat.py`: exit 0, `Ran 15 tests in 0.286s`, `OK`
