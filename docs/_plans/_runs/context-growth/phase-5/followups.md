# Phase 5 follow-ups (not in fix round 1)

- [M] (pre-existing) plugins/agents-core/hooks/require-subagent-status.sh:82-84 — a write failure (disk full, file-size limit) is treated like a name collision and can leave up to 99 empty or partial files before the reply passes. review-quality.md (2).
- [M] (pre-existing) plugins/agents-core/hooks/require-subagent-status.sh:163-171 — after a `Report:` save, the cap refusal names the `replies/` copy as `Saved:`, so the parent gets that path instead of the report path. review-quality.md (3).
- [M, Low] (pre-existing) plugins/agents-core/hooks/require-subagent-status.sh:62 — an armed run's `replies` directory may be a committed symlink, so the reply is written outside the run directory. review-security.md (3).
- [M, Medium] (diff) plugins/agents-core/hooks/require-subagent-status.sh:81 — nothing prunes saved reply files. review-security.md (2, second half).
