Security audit of the whole change.
Paths are repo-relative. Read run-directory files in the run root and source files in the code root; the dispatch message gives both roots.
Read: docs/_plans/_runs/context-growth/final/diff.patch (382ae54 → final tree) and the files in the code root.
Surface:
1. The hook files plugins/agents-core/hooks/require-subagent-status.sh, plugins/agents-core/hooks/dispatch-mode.sh, plugins/agents-core/hooks/lib/dispatch-on.sh and plugins/agents-core/hooks/run-guard-remind.sh: hook input and reply text used as paths or printed, quoting, command execution (git config of a hostile checkout included), symlinks and file modes, the fail-open paths.
2. `at context` (plugins/agents-core/lib/context_profile.py, plugins/agents-core/lib/at.py): the `--transcript PATH` and `--session ID` inputs, what it reads and what it prints from a transcript.
Known, not findings: the four items in docs/_plans/_runs/context-growth/phase-5/followups.md and the items in docs/_plans/_runs/context-growth/phase-1/followups.md.
Separate what this diff adds from what was there before.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt; do not run `test-hooks.sh`, `run-all.sh` or the live tests while the dispatch says the machine must stay quiet.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/final/final-security.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines. Repo-relative paths only; no name of another repository or project, no session id, no private tool name.
Report: docs/_plans/_runs/context-growth/final/final-security.md
