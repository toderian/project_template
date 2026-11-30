## Status: DONE
## Verdict: PASS
## Findings: 3 (C:0 I:0 M:3)
1. [M] CHANGELOG.md:12 — "It refuses without that line (exit 2)" comes right after the `Decision:` line, so the nearest "that line" is `Decision:`. The code checks only the frontmatter `implementer:` key (peer.py:270-272). It never reads `Decision:`. A reader can take the owner's-words line for an enforced gate. Fix: say "without the `implementer:` line".
2. [M] runtime-codex.md:69-70 — "refuses a run whose `state.md` names a `code_repo`" is broader than the code. The check refuses only when `code_checkout(...)` resolves to a path other than the hub (task_run.py:1183), so `code_repo: .` passes. CHANGELOG.md:21 says the same. This is rare; a doc tweak or nothing is enough.
3. [M] runtime-claude.md:78-86 and run-state.md:210 §"Scripted driver" — neither mentions the new `code_repo` refusal. Only runtime-codex.md has it. A Claude-runtime reader learns of it only from the exit-2 message. That message does name `agents-core:execute-plan` (task_run.py:1184), so the harm is low. The plan asked for runtime-codex.md only, so this is outside scope.

## Evidence
- Bullet 1, peer-check.md §"Peer implementer": `--phase`, code checkout, branch check and cap were already in lines 117-129 from phase 1. The new rule is at :130-131. It names model and Daybreak flags, depth guard, scope fence, branch check and cap, and each one matches peer.py (`DEPTH_ENV`, `IMPLEMENTER_FENCE`, `implementer_checkout`, `IMPLEMENTER_RUNS=4`). Covered.
- Bullet 2: SKILL.md:250-252 adds `--phase N` plus the rule in one sentence. runtime-codex.md:69-71 has the refusal plus the rule, in the "Scripted driver" bullet that starts at :64. Covered.
- Bullet 3: run-state.md:18 has `phase-N/implementer-runs (cap 4)`. Its location matches peer.py:320 (`Path(args.state).parent / phase-N / implementer-runs`). Covered.
- Bullet 4: the CHANGELOG 1.20.0 entry is dated 2026-11-30 (today) and follows 1.19.5. The release itself is outside this review.
- Exit codes and claims checked against code:
  - Exit 2 on a missing `--state`, `--phase`, `implementer:` or branch match: peer.py:265,277,311,317.
  - Exit 5 when a phase already has ≥4 counted runs: peer.py:322-325.
  - Exit 6 when the peer moved `HEAD`: `_moved` → `MOVED_HEAD`.
  - `at task run` exits 2 in preflight, before any dispatch: task_run.py:1135-1137.
  - The brief gets a `## Code checkout` section only when `code_repo` is set: task_brief.py:163-165.
  - `installed_behind` checks the claude and codex caches, the cli shows WARN plus a `--drift` line, and the text names `at update`: at.py:957-1007.
  - The old-cache caveat matches the phase-3 `Ruling:` (M2).
  - `unset GIT_INDEX_FILE` is in run-all.sh:6.
- Shape: the docs net is +6 lines (9 insertions, 3 deletions, CHANGELOG excluded), well under +25.
- AGENTS.md "Writing skills": the new skill text names no peer skill by a bare id ("this skill" is self-reference) and no product UI. CLI names `codex exec` and `claude -p` are commands, not UI. No contradiction with nearby text: peer-check.md:119 and SKILL.md:175 still agree on `code_repo`.
- Quality: the same "never by hand" rule now sits in three places (peer-check, SKILL step 4, runtime-codex). The plan asked for this ("one line each"), so it is not a finding.
- Consequences 1: n/a, docs only, no signatures changed.
- Consequences 2: the docs rely on `code_checkout` falling back to the hub, which is task_brief.py:230-232. Finding 2 comes from this.
- Consequences 3: n/a, no new code paths.
- Consequences 4: other docs describing `at task run` were checked; see finding 3.
- Consequences 5: n/a, no failure paths changed.
- Consequences 6: n/a, no new tests. `build --check` is unaffected because no generated source was touched.

Report: docs/_plans/_runs/peer-implementer-and-code-repo/phase-4/review.md