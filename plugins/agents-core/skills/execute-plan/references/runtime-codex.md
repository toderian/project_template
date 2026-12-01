# Runtime: Codex

## Native dispatch

The requesting thread assigns one worker per task action and waits for its result. Named roles
live under `.codex/agents/*.toml`. Verify the loaded role and sandbox before dispatch. When the
launcher has no role selector, pass the role contract and check the actual permissions separately.
A prompt cannot remove a writable shell or establish blind isolation. If the launcher lacks the
required capability, an authorized execution worker can use a compatible scripted adapter. If
that worker is unavailable, return the affected gate and checkpoint.

Keep the parent session persisted when it must launch children. In the 0.172.0 pilot, an ephemeral
parent failed to create a child. A persisted parent dispatched a child that found the seeded
regression. Ephemeral leaf processes are suitable when they need no children.

| Assignment | Role | Typical effort |
|---|---|---|
| Locate ownership, callers or prior art | researcher, read-only | low, increase for conflicting sources |
| Challenge an uncertain design, dependency or migration | plan-critic, read-only | high |
| Implement one scoped change or repair | implementer, one writable checkout | medium, high for difficult integration |
| Prepare evidence, run checks, commit or close out | execution-worker, named checkout and grant | low to medium |
| Verify criteria, failure paths or a fix delta | reviewer, read-only | high for risk or uncertain behavior |
| Review changed trust boundary | security-auditor, read-only | high |
| Test public behavior from criteria | spec-validator, fresh isolated workspace | medium to high |

Use owner-selected models and the harness's supported efforts. A cheaper routine model is an
option for mechanical tasks. Keep the stronger selected model for ambiguous designs and
consequence-heavy reviews. Record requested and effective role, model, effort and fresh/resumed
status when exposed. Leave unavailable fields unknown. A named role and a different model have
distinct purposes. Independence requires a separate worker with the required inputs.

For an independent diff review, select the loaded role with `agent_type="reviewer"` and
`fork_turns="none"` when the launcher offers those arguments. Supply the criteria, checkout,
base and reviewed snapshot, evidence paths and report destination. For an unanchored review,
omit prior verdicts and the author's reasoning. If independent context cannot be established,
use the compatible adapter or checkpoint the pending review.

Dispatch a fresh Codex implementer for repairs. Pass open findings, actual fix delta and previous
implementation report paths. For a blind validator pass only criteria and the public interface,
without inherited conversation or access to the code checkout. A writable worktree alone still
exposes the implementation.

## Scripted driver

The delegated execution worker may run `at task run <TASK-ID> --harness codex`. Each reviewer uses
`--sandbox read-only`. Implementers use `workspace-write`. The driver persists returned reports.
The runtime keeps its ordinary hook-trust rules. Review new hook definitions through `/hooks`
when updating installed plugins. Expired trust must be resolved before depending on those hooks.

For a required blind gate on Linux, `--public-interface /absolute/path/to/exported-cli` supplies
an owner-approved standalone ELF executable. The worker verifies that Codex can write to a fresh
test directory while the checkout and a private sibling are unreadable. A new validator session
receives only the copied public binary, criteria and a writable test area. The driver reruns the retained Python unittest entry point `tests/test_acceptance.py` against a pristine copy of the binary in a clean sandbox with the same permissions. Missing, empty or failing tests invalidate a claimed pass. Other public interfaces
need an independently isolated native test host. The driver reports a preflight blocker where
the selected surface cannot supply that capability.

## Peer and resume

Use the code checkout and `--from codex` to resolve the peer. Required-provider preflight runs
before model dispatch. If the only locally enabled peer is Codex, a Codex parent cannot supply
the opposite provider. Preserve that blocker and the checkpoint. Resume with the authorized
worker and the same effective policy. The existing Codex run guard supports arming without
`--watch`.
