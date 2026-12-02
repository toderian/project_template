# Passive maintenance check repair, round 1

1. An unrelated older gate is treated as terminal. Keep waiting for the requested gate or its deadline.
2. A positive historical receipt can pass with a nonexistent reviewed tree. Verify the reviewed tree, commit, phase and check with the same evidence rules as the driver.
3. Linked worktrees do not share a stable receipt identity for the common repository, task UUID, base and phase. Use the supported shared identity without combining unrelated tasks.
4. XDG storage confinement can race with a changed path component. Traverse verified descriptors without following links.
