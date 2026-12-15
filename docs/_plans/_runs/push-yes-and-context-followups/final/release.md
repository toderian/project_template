# Release 1.29.0

- Changelog commit: c38338b `docs: add the 1.29.0 changelog entry` (closeout worktree line corrected, replies file added).
- Release commit: 58b1565 `chore: release 1.29.0`; tag v1.29.0 (tag object 114c6a5).
- release.sh: test-release 39 passed, 0 failed; run-all ok.
- Push: `git push --atomic origin refs/heads/master:refs/heads/master refs/tags/v1.29.0:refs/tags/v1.29.0` succeeded (20a58a45..58b1565f, new tag), no PARKED or BLOCKED.
- Verify: `git status -sb` shows master...origin/master; local and remote master both 58b1565f500658f4e9733163204b9096d178419d.
- Unexpected: none. Worktrees p2, p3, p4 untouched.
