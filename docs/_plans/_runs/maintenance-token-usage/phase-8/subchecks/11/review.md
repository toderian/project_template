# Independent initial scripted provider guard review

## Verdict: FAIL

The specification reviewer reported four defects against source patch 4e1bac5c70af9665de2bac470fb4007c5ead1018a60bd2fb00573325bf010c90.

1. The declared file allowlist admits runtime instructions such as AGENTS.md, CLAUDE.md or a plugin SKILL.md, and a locales/package.json manifest. Restrict eligible work to ordinary documentation and translation content.
2. The generic docs/areas bookkeeping exemption lets an unrelated file reach the final provider. Allow only the specific outputs justified by this task and run.
3. An opted-in run with --phase 0 runs the whole task including its final review. --phase -1 returns success with pending work. Reject out-of-range phase selectors before any work and retain normal valid selectors.
4. An arbitrary pre-phase CLI check invoked the fake Claude binary outside controller accounting. Narrow eligible checks and report only what controller evidence establishes. Keep existing review requirements and grant limits.
