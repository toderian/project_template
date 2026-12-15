# Wave 1 package
Map: all 7 files map to exactly one phase. P1 SKILL.md; P2 coordinator-tools.sh + test-hooks.sh; P3 build.py + hooks.codex.json; P5 at.py + test-at.sh.
Note: phase-5/report.md already held the implementer's test plan; moved to phase-5/test-plan.md, reply is report.md.
Size (net): P1 +4 docs (limit 4); P2 +6 code, +2 tests (limit 6); P3 build.py +2/-2, generated -9 (limit 3); P5 +5 code, +6 tests (limit 8). No Flagged.
Checks: build --check ok. run-all FAILED at scripts/tests/test-codex-live.sh (hook manifest counts 3/17 expected, now 2/16): P3 effect, file outside P3's table. See wave-1-checks.md.
Prompts: phase-{1,2,3,5}/prompt-reviewer.md, phase-2/prompt-security.md.
State: rows 1,2,3,5 = reviewing.
