# Rungs, large triggers and review tiers (step 0)

| Rung | When | What runs |
|---|---|---|
| trivial | a one-sentence diff, not a tracked task | one scoped implementer, independent review sized to the repository, execution worker for authorized checks and commit |
| **small** | scope fence ≤ ~10 files, no large trigger | one scoped implementer per phase and reviewers sized to the effective policy (step 5.6) |
| **large** (tier `risky`) | any large trigger | thin orchestrator: `plan-critic` architecture review, fresh `implementer` per phase (fix rounds and clarifications resume it), reviewers sized to the phase, `security-auditor` only on its surface; one unanchored final reviewer plus the peer |
| parallel | a wave holds ≥ 2 phases (`After:` lines and disjoint `Files:`), the task says `Execution: parallel`, or a parent task has ≥ 2 children that do not block each other | `agents-core:execute-parallel`: lanes in worktrees, each lane on its own rung, then integration |
| program | too big for one task, way ahead unclear | `agents-tasks:wayfinder`; each resulting task runs its own rung |

**Large triggers** — any one is enough; record which in `state.md` as `mode_reason:`:

- a phase whose scope fence exceeds ~10 files;
- a security surface (auth or sessions, input parsing or deserialization, subprocess/shell/file-path
  handling, network or HTTP, secrets/config/env, permissions or ACLs, SQL or query building, crypto,
  CI or hook configuration, new dependencies, error handling and logging of user or target data,
  persistence of reports or evidence, redaction), a data migration, a public interface or contract, or
  more than one repo (`Repos` row);
- a `### Design` section or `Spec refs` other than `self`;
- `Execution: orchestrated` in the task metadata, or the user asks for full review;
- a small run's phase blows its context or exhausts its fix loop → escalate mid-run: set
  `mode: risky`, retain its findings and consumed allowance. Resume only while that gate has budget.

A run never de-escalates. Write `mode:` and `mode_reason:` into `state.md` when you open it (step 3).
`mode:` holds the review tier, `small`, `normal` or `risky` (old name `large`, still read). "Large mode" below
is `risky`; "small mode" covers `small` and `normal`. A tier never waives a review the policy requires.
