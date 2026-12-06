## Status: DONE
Report: docs/_plans/_runs/push-policy/phase-2/security.md
## Verdict: PASS
## Findings: 7 (C:0 I:0 M:7)
Categories checked: A01 access control (deny by default, write paths), A10 fail-closed handling, A05 input validation (identity, target, glob), A08 writer integrity (atomic, mode, symlink), A09 provenance, ASI02/LLM06 agent write paths, failure-path exposure (errors carry the store path and JSON line/col, never file content), test isolation. Secrets: none in the diff.

No finding blocks. P2 has nothing that reads the file to allow or deny a push or merge. Only `at doctor`, `at grant show` and the `check` CLI read it.

1. [M] (diff) plugins/agents-core/lib/git_rules.py:32 — `f.exists()` runs outside the `try`. A dangling or looping symlink returns False, so the reader uses DEFAULT (feature branches allow), but the plan (:100-101) says an unreadable file reads deny. On Python 3.12, EACCES on a store directory raises out of `check()` and also crashes `at doctor` (at.py:1111-1113). Where `Path.exists` wraps `os.path.exists`, EACCES also reads as absent. Fix: drop `exists()`. Then `try: read_text` with `except FileNotFoundError: return ({}, "") if not f.is_symlink() else (None, …)` and `except OSError: return (None, …)`.
2. [M] (diff) git_rules.py:53-70 — `check()` does not validate `target`. An empty target or `refs/heads/main` misses the exact `main` key and hits DEFAULT `*`, so it returns allow. Fix: return deny for an empty target, or one that starts with `refs/` or `+` or holds `:`. That keeps the reader fail-closed whatever P3 passes in.
3. [M] (diff) git_rules.py:18,25 vs block-dangerous-git.sh:433-436 — `git_rules` re-exports `grants` and `path()`. This command passes every fence: `python3 -c "import sys;sys.path.insert(0,'<lib>');import git_rules;git_rules.grants.set_rule('*','push','*','allow')"`. So does `open(git_rules.path(),'w')`. The import regex lists `record|set_hub|from_prompt` but not `set_rule`, and it does not match `import git_rules`. No effect in P2. It is easier than the accepted "path built from variables" residual, and it breaks the plan's Done-when "no agent tool call writes the rules file". Fix in P3: add `git_rules` to the import alternatives and `set_rule` to the function list, plus one hook test.
4. [M] (diff) plugins/agents-core/lib/at.py:1966,1970-1975 — `_rule_identity` reads slugs from the cwd checkout's `.local/repos.map`, which workers write and agents can edit. For both `.` and slugs it takes the identity from origin's fetch URL, which an agent can change with `git remote set-url`. Exploit: the agent maps slug `docs` to a checkout of the protected repo, and the owner's `! at grant rule docs push '*' allow` records an allow for that repo. Second gap: P3 keys pushes by `get-url --push`, so with a `pushurl` set, a `.` rule can land on an identity that enforcement never reads. Fix: resolve with `remote get-url --push origin`. Print `slug -> path -> identity` in the "Recorded:" line (today it prints only the identity).
5. [M] (diff) git_rules.py:36-40,60 — `load()` accepts any string key, but the reader lowercases only the identity. A hand-edited `github.com/Acme/Code` or `…/code.git` key never matches, so its deny is skipped silently, and doctor shows nothing. Fix: treat a key as BROKEN unless `k == "*"` or `grants.repo_identity(k) == k`.
6. [M] (diff) plugins/agents-core/lib/grants.py:259-264 — `set_rule` does not use `_write_all`, although the plan says it should (:77-78). It leaves a `.tmp-` file behind when the dump fails. It records no `by/how/line/ts` provenance, unlike every other grant record. Two concurrent writes can lose an update. These checks pass: the file is created 0600 by `mkstemp` then `os.replace`, a symlink at the destination is replaced and not followed, and a broken file is refused and left as it was.
7. [M] (pre-existing) at.py:2343 + block-dangerous-git.sh:435 — this passes the same fences and can call `hub`, `level` or `rule`: `python3 -c "import at,argparse;at.cmd_grant(argparse.Namespace(rest=[...]))"`. Follow-up: add `at\.cmd_grant` and `import at` to the fence.

Passes:
- None, `""` and `"*"` read only the `*` entry and never the hub marker.
- The hub default applies to push only, after the repo's own rules.
- A force push and an unknown action read deny.
- A file that is wrong JSON, a non-dict, or holds a bad value or action reads deny everywhere.
- Glob characters `[ ? *` cannot appear in git branch names. fnmatch `*` also crossing `/` only widens the rule the owner wrote.
- `repo_identity` drops userinfo, port and `.git`. It does not match GitLab subgroups, so those repos read `*` only. That is a limit, not a fail-open.
- Tests point `XDG_STATE_HOME` at a temp dir for each test and restore it, and the CLI test passes it through. They do not touch the real store.
- Missing tests: findings 1, 2 and 5, and the file mode.

Residual (same uid, accepted, stated once): an agent can still write the store by building its path from variables, chmod it or swap in a symlink. It can also run `XDG_STATE_HOME=<dir> at pr merge`, which reads a relocated store. This is the existing grant-store limit.

Unverified, for the execution worker: `python3 -c "import pathlib,sys;print(sys.version)"`, then on a symlink to a missing file, `XDG_STATE_HOME=<tmp> python3 plugins/agents-core/lib/git_rules.py check github.com/o/n push topic`. Expected today: `allow`. After fix 1: `deny`.

For P3:
- Fence `git_rules` imports and `set_rule`, and the pre-existing `at.cmd_grant` route (findings 3 and 7). Add a hook test for each.
- Pass only `repo_identity()` output from `get-url --push [--all]`. Strip `refs/heads/` before calling, and still guard inside `check()` (finding 2).
- Treat any exception from `git_rules` as deny in `require_confirmed` and in `pr_merge`.
- Fix `_rule_identity` to use the push URL (finding 4).
- DEFAULT allows a push to a default branch named outside main/master/develop (`trunk`, `production`). Decide whether the resolved default branch reads `ask`, since `agents.protectedBranches` stops gating pushes.
- Make sure `at pr merge` does not let a caller-set `XDG_STATE_HOME` relocate the rules (residual today).