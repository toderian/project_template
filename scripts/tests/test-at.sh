#!/usr/bin/env bash
#
# Integration test for the `at` CLI (plugins/agents-core/bin/at -> lib/at.py).
#
# Creates a throwaway git repo, seeds it with `at init --all` and asserts the
# seed shape, idempotence, `at doctor`, `at ledger check` and `at version`.
# The pure parts of `at bootstrap` (resolver text, stale-symlink candidates)
# are exercised against a temp HOME; nothing touches the real machine config.
#
# Run from any cwd: bash scripts/tests/test-at.sh

set -uo pipefail
export AGENTS_NOTIFY_CHATS=all  # every chat notifies, unless a test below says otherwise
unset CLAUDE_CODE_SESSION_ID CODEX_SESSION_ID CODEX_THREAD_ID AT_TASK_ROLE
unset CLAUDE_CONFIG_DIR CODEX_HOME  # a test HOME must decide where user-level files go

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
AT_PY="$REPO/plugins/agents-core/lib/at.py"

PASS_COUNT=0
FAIL_COUNT=0

pass() { PASS_COUNT=$((PASS_COUNT + 1)); }
fail() { FAIL_COUNT=$((FAIL_COUNT + 1)); echo "FAIL: $*" >&2; }

assert_exists() { # assert_exists <path> <desc>
  if [[ -e "$1" ]]; then pass; else fail "$2 (missing: $1)"; fi
}
assert_missing() { # assert_missing <path> <desc>
  if [[ ! -e "$1" ]]; then pass; else fail "$2 (unexpected: $1)"; fi
}
assert_symlink_gone() { # assert_symlink_gone <path> <desc>
  # `-e` alone is not enough here: it follows the symlink, so a *dangling*
  # symlink already reads as "missing" whether or not the link itself was
  # ever removed. `-L` checks the link entry directly.
  if [[ ! -e "$1" && ! -L "$1" ]]; then pass; else fail "$2 (unexpected: $1)"; fi
}
assert_contains() { # assert_contains <file> <needle> <desc>
  if grep -qF -- "$2" "$1" 2>/dev/null; then pass; else fail "$3"; fi
}
assert_stdout_contains() { # assert_stdout_contains <text> <needle> <desc>
  if grep -qF -- "$2" <<<"$1"; then pass; else fail "$3"; fi
}
assert_stdout_lacks() { # assert_stdout_lacks <text> <needle> <desc>
  if grep -qF -- "$2" <<<"$1"; then fail "$3"; else pass; fi
}
assert_eq() { # assert_eq <actual> <expected> <desc>
  if [[ "$1" == "$2" ]]; then pass; else fail "$3 (got '$1', want '$2')"; fi
}

WORKDIR="$(mktemp -d)"
trap 'rm -rf "${WORKDIR}"' EXIT

# --- fixture repo -----------------------------------------------------------
PROJECT="$WORKDIR/project"
mkdir -p "$PROJECT"
cd "$PROJECT" || exit 1
git init -q .
git config user.email "test@example.com"
git config user.name "at test"
printf '# scratch project\n' > README.md
printf 'node_modules/\n' > .gitignore
git add -A
git commit -qm "init"

export PATH="$REPO/plugins/agents-core/bin:$PATH"
export AT_TASKS_ROOT="$REPO/plugins/agents-tasks"

# --- at init --all ----------------------------------------------------------
INIT_OUT="$(at init --all 2>&1)"
INIT_RC=$?
assert_eq "$INIT_RC" "0" "at init --all exits 0: $INIT_OUT"

for f in AGENTS.md CLAUDE.md .claude/settings.json .claude/statusline.sh .codex/agents/implementer.toml \
         docs/tasks_manager/_todos docs/tasks_manager/_areas.md docs/tasks_manager/_roadmap.md \
         docs/tasks_manager/_logs docs/tasks_manager/_runs docs/areas/_overview.md docs/resources/CONTEXT.md \
         docs/_plans/.gitkeep artifacts/README.md workbooks/README.md .config/repos.project.md \
         .caveman.json; do
  assert_exists "$PROJECT/$f" "at init --all creates $f"
done

if [[ -x .claude/statusline.sh ]]; then pass; else fail ".claude/statusline.sh is executable"; fi
STATUSLINE_FALLBACK="$(echo '{"model":{"display_name":"Sonnet 5"},"workspace":{"current_dir":"/x/y/z"}}' | HOME=/tmp/at-test-no-gsd-$$ .claude/statusline.sh)"
assert_stdout_contains "$STATUSLINE_FALLBACK" "Sonnet 5" "statusline.sh fallback shows the model name"
assert_stdout_contains "$STATUSLINE_FALLBACK" "z" "statusline.sh fallback shows the directory"
# line 3: `at` runs only when this session has a run-guard marker; the stub fails the test if it is called
SL_TMP="$(mktemp -d)"; mkdir -p "$SL_TMP/bin" "$SL_TMP/guard"
printf '#!/bin/sh\ntouch "%s/called"\nexit 1\n' "$SL_TMP" > "$SL_TMP/bin/at"; chmod +x "$SL_TMP/bin/at"
SL_IN='{"session_id":"sess-sl","model":{"display_name":"Sonnet 5"},"workspace":{"current_dir":"/x/y/z"}}'
SL_OUT="$(echo "$SL_IN" | HOME="$SL_TMP" AGENTS_RUN_GUARD_DIR="$SL_TMP/guard" PATH="$SL_TMP/bin:$PATH" .claude/statusline.sh)"
assert_eq "$(printf '%s\n' "$SL_OUT" | wc -l | tr -d ' ')" "1" "statusline.sh with no marker prints no run line: $SL_OUT"
assert_missing "$SL_TMP/called" "statusline.sh with no marker never runs at"
printf 'task\t/r\tTST-009\nmeta\tcwd\t/r\n' > "$SL_TMP/guard/sess-sl"; printf 'kind=WAITING\ntext=reviewer on phase 2\n' > "$SL_TMP/guard/sess-sl.status"
SL_OUT="$(echo "$SL_IN" | HOME="$SL_TMP" AGENTS_RUN_GUARD_DIR="$SL_TMP/guard" .claude/statusline.sh)"
assert_eq "$(printf '%s\n' "$SL_OUT" | wc -l | tr -d ' ')" "2" "statusline.sh with a marker adds the run line: $SL_OUT"
rm -rf "$SL_TMP"

assert_contains .gitignore "# BEGIN agents-template" ".gitignore has BEGIN marker"
assert_contains .gitignore "# END agents-template" ".gitignore has END marker"
assert_contains .gitignore "node_modules/" ".gitignore keeps pre-existing content"
assert_contains .gitignore ".no-commit/" ".gitignore managed block ignores local-only dirs"
assert_contains .gitignore ".caveman.json" ".gitignore managed block keeps the local caveman switch uncommitted"
assert_contains .gitignore "docs/tasks_manager/_runs/**/diff.patch" ".gitignore managed block ignores execute-plan review packages"
assert_contains .gitignore "docs/tasks_manager/_runs/*/lock" ".gitignore managed block ignores the execute-plan run lock"
assert_eq "$(python3 -c 'import json;d=json.load(open(".caveman.json"));print("defaultMode" in d, d["defaultMode"])')" "True None" \
  "the seeded .caveman.json carries a null defaultMode so caveman falls through to the user config (on by default)"
assert_eq "$(git check-ignore .caveman.json)" ".caveman.json" "the seeded .caveman.json is ignored by git"
printf '{"defaultMode": "off"}\n' > .caveman.json
at init >/dev/null 2>&1
assert_eq "$(python3 -c 'import json;print(json.load(open(".caveman.json"))["defaultMode"])')" "off" \
  "re-running at init keeps a locally edited .caveman.json"
assert_contains .gitattributes "# BEGIN agents-template" ".gitattributes has BEGIN marker"
assert_contains .gitattributes "# END agents-template" ".gitattributes has END marker"

assert_eq "$(head -n 1 CLAUDE.md)" "@AGENTS.md" "CLAUDE.md imports AGENTS.md"
assert_contains .gitattributes "*.pdf binary" ".gitattributes managed block sets binary rules"
assert_contains AGENTS.md "TODO-FILL" "seed AGENTS.md carries TODO-FILL project slots"

LINES="$(wc -l < AGENTS.md | tr -d ' ')"
if [[ "$LINES" -le 200 ]]; then pass; else fail "AGENTS.md is $LINES lines (> 200)"; fi

SETTINGS_CORE="$(python3 -c 'import json;print(json.load(open(".claude/settings.json"))["enabledPlugins"].get("agents-core@agents-template"))')"
assert_eq "$SETTINGS_CORE" "True" "settings.json enables agents-core"
SETTINGS_TASKS="$(python3 -c 'import json;print(json.load(open(".claude/settings.json"))["enabledPlugins"].get("agents-tasks@agents-template"))')"
assert_eq "$SETTINGS_TASKS" "True" "settings.json enables agents-tasks with --with-tasks"
SETTINGS_CAVEMAN="$(python3 -c 'import json;d=json.load(open(".claude/settings.json"));print(d["enabledPlugins"].get("caveman@caveman"), d["extraKnownMarketplaces"]["caveman"]["source"]["repo"])')"
assert_eq "$SETTINGS_CAVEMAN" "True JuliusBrussee/caveman" "settings.json enables the caveman companion from its own marketplace"
SETTINGS_DENY="$(python3 -c 'import json;print("\n".join(json.load(open(".claude/settings.json"))["permissions"]["deny"]))')"
assert_stdout_contains "$SETTINGS_DENY" "Edit(./.creds/**)" "settings.json denies writes into the local credential dir"
assert_stdout_lacks "$SETTINGS_DENY" "Read(./.creds/**)" "settings.json leaves the local credential dir readable"
SETTINGS_ASK="$(python3 -c 'import json;print("\n".join(json.load(open(".claude/settings.json"))["permissions"]["ask"]))')"
assert_stdout_lacks "$SETTINGS_ASK" "agents.allowProtectedPush" "settings.json carries no protected-push override rule"
assert_stdout_contains "$SETTINGS_ASK" "gh pr merge" "settings.json asks before a PR merge"

# --- idempotence ------------------------------------------------------------
INIT_OUT2="$(at init --all 2>&1)"
INIT_RC2=$?
assert_eq "$INIT_RC2" "0" "second at init --all exits 0"
assert_stdout_lacks "$INIT_OUT2" "created" "second at init --all creates nothing"

# a user edit to a seeded file survives re-init
printf '\n<!-- local note -->\n' >> AGENTS.md
at init --all >/dev/null 2>&1
assert_contains AGENTS.md "<!-- local note -->" "at init never clobbers AGENTS.md"
sed -i '/<!-- local note -->/d' AGENTS.md

# unmanaged keys in settings.json survive re-init
python3 - <<'PY'
import json, pathlib
p = pathlib.Path(".claude/settings.json")
data = json.loads(p.read_text())
data["model"] = "opus"
data["permissions"]["deny"].append("Bash(rm -rf /*)")
p.write_text(json.dumps(data, indent=2) + "\n")
PY
at init --all >/dev/null 2>&1
KEPT="$(python3 -c 'import json;d=json.load(open(".claude/settings.json"));print(d.get("model"), "Bash(rm -rf /*)" in d["permissions"]["deny"])')"
assert_eq "$KEPT" "opus True" "at init keeps unmanaged settings.json keys"

# a custom statusLine survives re-init (never replaced once set)
python3 -c 'import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text())
d["statusLine"] = {"type": "command", "command": "echo custom"}
p.write_text(json.dumps(d, indent=2) + "\n")'
at init --all >/dev/null 2>&1
STATUSLINE_CMD="$(python3 -c 'import json;print(json.load(open(".claude/settings.json"))["statusLine"]["command"])')"
assert_eq "$STATUSLINE_CMD" "echo custom" "at init never replaces a custom statusLine"

# the seed compacts at 300k tokens; a repo's own window survives re-init
assert_eq "$(python3 -c 'import json;print(json.load(open(".claude/settings.json"))["autoCompactWindow"])')" "300000" \
  "at init sets autoCompactWindow 300000"
python3 -c 'import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text())
d["autoCompactWindow"] = 500000
p.write_text(json.dumps(d, indent=2) + "\n")'
at init --all >/dev/null 2>&1
assert_eq "$(python3 -c 'import json;print(json.load(open(".claude/settings.json"))["autoCompactWindow"])')" "500000" \
  "at init never replaces a repo's own autoCompactWindow"

# GIT_EDITOR=true keeps an agent's git from hanging in an editor; doctor flags it missing, a repo's own value survives
assert_eq "$(python3 -c 'import json;print(json.load(open(".claude/settings.json"))["env"]["GIT_EDITOR"])')" "true" \
  "at init sets env GIT_EDITOR=true"
python3 -c 'import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text())
del d["env"]
p.write_text(json.dumps(d, indent=2) + "\n")'
assert_stdout_contains "$(at doctor 2>&1)" "env does not set GIT_EDITOR" "at doctor warns when the seed env is missing"
assert_stdout_contains "$(at doctor --drift 2>&1)" "env GIT_EDITOR" "the drift line names the missing env"
python3 -c 'import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text())
d["env"] = {"GIT_EDITOR": "nano"}
p.write_text(json.dumps(d, indent=2) + "\n")'
at init --all >/dev/null 2>&1
assert_eq "$(python3 -c 'import json;print(json.load(open(".claude/settings.json"))["env"]["GIT_EDITOR"])')" "nano" \
  "at init never replaces a repo's own GIT_EDITOR"
python3 -c 'import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text())
d["env"] = {"FOO": "1"}
p.write_text(json.dumps(d, indent=2) + "\n")'
at init --all >/dev/null 2>&1
assert_eq "$(python3 -c 'import json;e=json.load(open(".claude/settings.json"))["env"];print(e.get("FOO"), e.get("GIT_EDITOR"))')" "1 true" \
  "at init adds GIT_EDITOR next to a repo's other env names"
assert_eq "$(python3 -c 'import json;print(json.load(open(".claude/settings.json"))["env"]["CLAUDE_CODE_SUBAGENT_MODEL"])')" "sonnet" \
  "at init sets the default subagent model"
python3 -c 'import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text())
d["env"] = ["GIT_EDITOR=vi"]
p.write_text(json.dumps(d, indent=2) + "\n")'
INIT_OUT="$(at init --all 2>&1)"; INIT_RC=$?
assert_eq "$INIT_RC" "1" "at init refuses an env that is not an object"
assert_stdout_contains "$INIT_OUT" "fix by hand: \`env\` must be a JSON object" "and says to fix it by hand"
python3 -c 'import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text())
d["env"] = {"GIT_EDITOR": "true"}
p.write_text(json.dumps(d, indent=2) + "\n")'

# retired deny rules from an already-seeded repo are dropped on re-init
python3 -c 'import json,pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text())
d["permissions"]["deny"] += ["Write(./.creds/**)", "Read(./.creds/**)"]
d["permissions"]["ask"] += ["Bash(git *agents.allowProtectedPush*)", "Bash(my own rule*)"]
p.write_text(json.dumps(d, indent=2) + "\n")'
assert_eq "$( (at doctor 2>&1 || true) | grep -c 'carries 3 permission rule(s) the seed dropped')" "1" "at doctor names retired rules a repo still carries"
at init --all >/dev/null 2>&1
assert_eq "$(python3 -c 'import json;d=json.load(open(".claude/settings.json"))["permissions"]["ask"];print("Bash(git *agents.allowProtectedPush*)" in d, "Bash(my own rule*)" in d, "Bash(gh pr merge*)" in d)')" \
  "False True True" "at init drops the retired ask rule and keeps the repo's own and the seed's"
RETIRED_GONE="$(python3 -c 'import json;d=json.load(open(".claude/settings.json"))["permissions"]["deny"];print("Write(./.creds/**)" in d, "Read(./.creds/**)" in d, "Edit(./.creds/**)" in d)')"
assert_eq "$RETIRED_GONE" "False False True" "at init drops the retired Write and Read .creds deny rules and keeps Edit"

# --- at doctor --------------------------------------------------------------
DOCTOR_OUT="$(at doctor 2>&1)"
DOCTOR_RC=$?
assert_eq "$DOCTOR_RC" "0" "at doctor exits 0 on a fresh seed: $DOCTOR_OUT"
assert_stdout_contains "$DOCTOR_OUT" "TODO-FILL" "at doctor warns about unfilled project slots"
if grep -q '^WARN .*TODO-FILL' <<<"$DOCTOR_OUT"; then pass; else fail "TODO-FILL finding is a WARN"; fi
assert_stdout_lacks "$DOCTOR_OUT" "ERROR" "at doctor reports no errors on a fresh seed"
assert_stdout_contains "$DOCTOR_OUT" "caveman@caveman is enabled in .claude/settings.json" \
  "at doctor checks every plugin the seed enables"
# a run state with no notify command: the owner never hears about a blocked run
NOTIFY_OFF="owner notifications are off: set \`git config agents.notifyCommand\` or \`AGENTS_NOTIFY_CMD\`"
assert_stdout_lacks "$(AGENTS_NOTIFY_CMD= GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 at doctor 2>&1)" \
  "$NOTIFY_OFF" "doctor says nothing about notifications before any run exists"
mkdir -p docs/tasks_manager/_runs/T-1 && : > docs/tasks_manager/_runs/T-1/state.md
assert_stdout_contains "$(AGENTS_NOTIFY_CMD= GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 at doctor 2>&1)" \
  "WARN  $NOTIFY_OFF" "doctor warns that owner notifications are off"
assert_stdout_lacks "$(AGENTS_NOTIFY_CMD=true at doctor 2>&1)" "$NOTIFY_OFF" \
  "doctor is quiet about notifications once AGENTS_NOTIFY_CMD is set"
git config agents.notifyCommand true
assert_stdout_lacks "$(AGENTS_NOTIFY_CMD= at doctor 2>&1)" "$NOTIFY_OFF" \
  "doctor is quiet about notifications once agents.notifyCommand is set"
git config --unset agents.notifyCommand
rm -r docs/tasks_manager/_runs/T-1

# a settings.json from before the companion existed is reported as behind
python3 - <<'PY'
import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text())
d["enabledPlugins"].pop("caveman@caveman")
p.write_text(json.dumps(d, indent=2) + "\n")
PY
DOCTOR_NOCAVE="$(at doctor 2>&1)"
if grep -qE '^WARN +caveman@caveman is not enabled' <<<"$DOCTOR_NOCAVE"; then
  pass
else
  fail "doctor warns when the companion is not enabled: $DOCTOR_NOCAVE"
fi
INIT_CAVE="$(at init --with-tasks 2>&1)"
assert_stdout_contains "$INIT_CAVE" " merged  .claude/settings.json" "re-running at init merges the companion back in"

# a settings.json seeded before the `ask` rules existed is reported, then repaired by `at init`
assert_stdout_contains "$DOCTOR_OUT" ".claude/settings.json carries the seed permission rules" \
  "at doctor confirms the seed permission rules on a fresh seed"
python3 - <<'PY'
import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text())
d["permissions"].pop("ask")
d["permissions"]["deny"].remove("Edit(./.creds/**)")
p.write_text(json.dumps(d, indent=2) + "\n")
PY
DOCTOR_NOASK="$(at doctor 2>&1)"
if grep -qE '^WARN +\.claude/settings\.json is missing 2 seed permission rule' <<<"$DOCTOR_NOASK"; then
  pass
else
  fail "doctor warns about missing seed permission rules: $DOCTOR_NOASK"
fi
assert_stdout_contains "$DOCTOR_NOASK" "ask: Bash(gh pr merge*)" "doctor names the missing ask rule"
assert_stdout_contains "$DOCTOR_NOASK" "deny: Edit(./.creds/**)" "doctor names the missing deny rule"
python3 - <<'PY'
import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text())
d["permissions"]["ask"] = ["Bash(terraform apply*)"]
p.write_text(json.dumps(d, indent=2) + "\n")
PY
at init --with-tasks >/dev/null 2>&1
ASK_MERGED="$(python3 -c 'import json;print(json.load(open(".claude/settings.json"))["permissions"]["ask"])')"
assert_eq "$ASK_MERGED" "['Bash(terraform apply*)', 'Bash(gh pr merge*)']" \
  "at init unions the seed ask rules after the repo's own"
assert_stdout_contains "$(at doctor 2>&1)" ".claude/settings.json carries the seed permission rules" \
  "doctor is clean once at init merged the rules"

# the warning counts slot markers, not every mention of the token
MARKERS="$(grep -c '<!-- TODO-FILL' AGENTS.md)"
assert_stdout_contains "$DOCTOR_OUT" "still has $MARKERS TODO-FILL project slot(s)" \
  "doctor counts exactly the project slot markers"
assert_eq "$(grep -c 'TODO-FILL' AGENTS.md)" "$MARKERS" \
  "the seed mentions TODO-FILL only in slot markers"

# doctor fails on a legacy layout and on a broken CLAUDE.md
mkdir -p _base
DOCTOR_LEGACY="$(at doctor 2>&1)"
DOCTOR_LEGACY_RC=$?
assert_eq "$DOCTOR_LEGACY_RC" "1" "at doctor exits 1 when _base/ is present"
assert_stdout_contains "$DOCTOR_LEGACY" "at migrate" "legacy-layout error points at at migrate"
rmdir _base

printf 'no import here\n' > CLAUDE.md
DOCTOR_BAD="$(at doctor 2>&1)"
DOCTOR_BAD_RC=$?
assert_eq "$DOCTOR_BAD_RC" "1" "at doctor exits 1 when CLAUDE.md lacks the AGENTS.md import"
printf '@AGENTS.md\n' > CLAUDE.md

# filling every slot clears the warning
sed -i 's|^<!-- TODO-FILL.*|Filled in by the test.|' AGENTS.md
DOCTOR_FILLED="$(at doctor 2>&1)"
DOCTOR_FILLED_RC=$?
assert_eq "$DOCTOR_FILLED_RC" "0" "at doctor exits 0 once the project slots are filled"
if grep -qE '^OK +AGENTS\.md project slots are filled' <<<"$DOCTOR_FILLED"; then
  pass
else
  fail "filled project slots report OK: $DOCTOR_FILLED"
fi
assert_stdout_lacks "$DOCTOR_FILLED" "TODO-FILL" "no TODO-FILL warning once the slots are filled"

# prose that merely mentions the token is not an unfilled slot
printf '\nGuidance: doctor warns while any TODO-FILL slot marker remains.\n' >> AGENTS.md
DOCTOR_PROSE="$(at doctor 2>&1)"
DOCTOR_PROSE_RC=$?
assert_eq "$DOCTOR_PROSE_RC" "0" "at doctor exits 0 when only prose mentions the token"
assert_stdout_lacks "$DOCTOR_PROSE" "still has" "a prose mention does not count as a slot"
sed -i '/Guidance: doctor warns while any/d' AGENTS.md

# Strict harness checks are separate from the repository checks used by migrate.
python3 - "$AT_PY" "$PROJECT" "$WORKDIR" <<'PYDOCTOR'
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
repo = pathlib.Path(sys.argv[2])
cache = pathlib.Path(sys.argv[3]) / "codex-core"
for rel in (
    ".codex-plugin/plugin.json", "skills/marker", "hooks/hooks.codex.json",
    "bin/at", "lib/at.py", "seed/AGENTS.md", "codex/agents/marker",
):
    path = cache / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("ok\n")
(cache / "bin/at").chmod(0o755)
at.shutil.which = lambda name: f"/fake/{name}"
at.cli_plugin_inventory = lambda harness: {
    "agents-core": {"enabled": True, "installed": True, "version": "1.2.0"}
}
at._run_json = lambda cmd: {"marketplaces": [{"name": "agents-template"}]}
at._plugin_root_from_record = lambda harness, plugin, record: cache
strict = at._runtime_findings(repo, "codex", strict=True)
assert not [item for item in strict if item[0] == "ERROR"], strict
reviewer = repo / ".codex/agents/reviewer.toml"
worker = reviewer.with_name("execution-worker.toml")
original_reviewer, original_worker = reviewer.read_bytes(), worker.read_bytes()
worker.unlink()
try:
    for contents, expected in [
        ('name = "custom"', "found None"),
        ('sandbox_mode = "workspace-write"', "found 'workspace-write'"),
        ('sandbox_mode = [', "cannot check"),
        ('name = "custom"\nsandbox_mode = "read-only"', None),
    ]:
        reviewer.write_text(contents)
        errors = [msg for level, msg in at._runtime_findings(repo, "codex", strict=True) if level == "ERROR"]
        assert any(str(worker) in msg for msg in errors), errors
        role_errors = [msg for msg in errors if str(reviewer) in msg]
        if expected is None:
            assert not role_errors, errors
        else:
            assert len(role_errors) == 1 and expected in role_errors[0], errors
        assert reviewer.read_text() == contents
finally:
    reviewer.write_bytes(original_reviewer)
    worker.write_bytes(original_worker)
(cache / "lib/at.py").unlink()
broken = at._runtime_findings(repo, "codex", strict=True)
assert any(level == "ERROR" and "lib/at.py" in message for level, message in broken)
repo_only = at._repo_doctor_findings(repo)
assert not any("Codex role files" in message for _, message in repo_only)
at.repo_root = lambda: repo
at._repo_doctor_findings = lambda candidate: [("OK", "repository only")]
at._runtime_findings = lambda *args, **kwargs: (_ for _ in ()).throw(
    AssertionError("plain doctor must not inspect a harness runtime")
)
plain = type("Args", (), {"all_harnesses": False, "claude": False, "codex": False})()
assert at.cmd_doctor(plain) == 0
parser = at.build_parser()
assert parser.parse_args(["doctor", "--codex"]).codex is True
try:
    parser.parse_args(["doctor", "--codex", "--claude"])
except SystemExit as exc:
    assert exc.code == 2
else:
    raise AssertionError("doctor harness selectors must be mutually exclusive")
PYDOCTOR
assert_eq "$?" "0" "strict doctor checks are isolated and detect incomplete Codex payloads"

# --- ledger wrappers --------------------------------------------------------
at ledger check >/dev/null 2>&1
assert_eq "$?" "0" "at ledger check exits 0 on the seeded ledger"
at ledger sync >/dev/null 2>&1
assert_eq "$?" "0" "at ledger sync exits 0 on the seeded ledger"
at repos-check >/dev/null 2>&1
assert_eq "$?" "0" "at repos-check exits 0 on the seeded registry"

# a failing ledger check still labels WARNING lines WARN, not ERROR
cp "$REPO/scripts/tests/fixtures/ledger-minimal/docs/tasks_manager/_todos/TST-002-C_oversized-execution-log.md" \
   docs/tasks_manager/_todos/
DOCTOR_LEDGER="$(at doctor 2>&1)"
DOCTOR_LEDGER_RC=$?
assert_eq "$DOCTOR_LEDGER_RC" "1" "at doctor exits 1 when the ledger check fails"
if grep -qE '^WARN +ledger: .*execution log exceeds 200 lines' <<<"$DOCTOR_LEDGER"; then
  pass
else
  fail "ledger warnings stay WARN on a failing check: $DOCTOR_LEDGER"
fi
if grep -qE '^ERROR +ledger: ' <<<"$DOCTOR_LEDGER"; then pass; else fail "ledger errors are ERROR"; fi
rm docs/tasks_manager/_todos/TST-002-C_oversized-execution-log.md

# doctor collapses a ledger warning repeated across many tasks into one line
GROUPED="$(python3 - "$AT_PY" <<'GROUPING'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
lines = [f"task 'AB-00{n}-F_x.md' exceeds 400 lines" for n in range(1, 6)]
lines.insert(2, "archived task 'AB-009' in docs/tasks_manager/_todos_archived/AB-009-F_y.md is missing a Completion harvest section")
lines += [f"task 'AB-01{n}-F_z.md' execution log exceeds 200 lines (run: at ledger rotate-log AB-01{n}, or --all)" for n in range(3)]
print("\n".join(at._group_ledger_warnings(lines)))
GROUPING
)"
assert_eq "$(printf '%s\n' "$GROUPED" | wc -l | tr -d ' ')" "5" "doctor groups five same-kind ledger warnings into one line: $GROUPED"
assert_eq "$(printf '%s\n' "$GROUPED" | sed -n 1p)" \
  "5 × task '…' exceeds 400 lines (e.g. AB-001-F_x.md, AB-002-F_x.md, AB-003-F_x.md)" \
  "the grouped line carries the count and three examples"
assert_stdout_contains "$GROUPED" "archived task 'AB-009' in docs/tasks_manager/_todos_archived/AB-009-F_y.md" \
  "a one-off ledger warning prints unchanged"
assert_stdout_contains "$GROUPED" "task 'AB-012-F_z.md' execution log exceeds 200 lines (run: at ledger rotate-log AB-012, or --all)" \
  "a kind seen fewer than four times is not grouped"

# --- task wrappers (brief + run-state) ---------------------------------------
cp "$REPO/scripts/tests/fixtures/task-brief/docs/tasks_manager/_todos/TST-003-F_brief-source.md" docs/tasks_manager/_todos/
at task brief TST-003 --phase 2 >/dev/null 2>&1
assert_eq "$?" "0" "at task brief exits 0"
assert_exists docs/tasks_manager/_runs/TST-003/phase-2/brief.md "at task brief writes the phase brief"
assert_contains docs/tasks_manager/_runs/TST-003/phase-2/brief.md "#### Phase 2: Implementation" "brief carries the requested phase"
at task run-state init TST-003 --runtime claude >/dev/null 2>&1
assert_eq "$?" "0" "at task run-state init exits 0"
at task run-state check TST-003 >/dev/null 2>&1
assert_eq "$?" "0" "at task run-state check exits 0 on a fresh state"
at task >/dev/null 2>&1
assert_eq "$?" "2" "bare at task exits 2"
GUARD_TMP="$(mktemp -d)"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-t at run-guard arm TST-003 docs/tasks_manager/_runs/TST-003/state.md 2>&1)"
assert_eq "$?" "0" "at run-guard arm exits 0: $GUARD_OUT"
assert_contains "$GUARD_TMP/sess-t" "TST-003" "run-guard arm writes the session marker"
assert_contains "$GUARD_TMP/sess-t" "state.md" "run-guard arm accepts a state file"
assert_contains "$GUARD_TMP/sess-t" "meta	cwd	" "run-guard arm writes the cwd meta line"
assert_contains "$GUARD_TMP/sess-t" "meta	armed	" "run-guard arm writes the armed meta line"
NOTIFY_ARM="$(AGENTS_NOTIFY_CMD= GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-n at run-guard arm TST-003 2>&1)"
assert_stdout_contains "$NOTIFY_ARM" "run-guard: owner notifications are off" "arm warns when no notify command is set"
NOTIFY_ARM="$(AGENTS_NOTIFY_CMD=true AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-n at run-guard arm TST-003 2>&1)"
assert_stdout_lacks "$NOTIFY_ARM" "notifications are off" "arm is quiet about notifications once a command is set"
git config agents.notifyCommand true
NOTIFY_ARM="$(AGENTS_NOTIFY_CMD=' ' AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-n at run-guard arm TST-003 2>&1)"
git config --unset agents.notifyCommand
assert_stdout_lacks "$NOTIFY_ARM" "notifications are off" "a blank AGENTS_NOTIFY_CMD counts as unset, so git config applies"
NOTIFY_ARM="$(AGENTS_SUPERVISOR=1 AGENTS_NOTIFY_CMD= GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-n at run-guard arm TST-003 2>&1)"
assert_stdout_lacks "$NOTIFY_ARM" "notifications are off" "a supervised arm gives no notify warning"
printf 'kind=DONE\n' > "$GUARD_TMP/sess-t.status"; mkdir "$GUARD_TMP/sess-t.sent"; echo 1 > "$GUARD_TMP/sess-t.count"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-t CLAUDE_PID=4242 at run-guard arm TST-003 2>&1)"
assert_missing "$GUARD_TMP/sess-t.status" "a new arm resets the DONE status"
assert_missing "$GUARD_TMP/sess-t.sent" "a new arm resets the sent events"
assert_missing "$GUARD_TMP/sess-t.count" "a new arm resets the sent-back count"
assert_contains "$GUARD_TMP/sess-t" "meta	pid	4242" "run-guard arm stores CLAUDE_PID as the pid meta line"
assert_eq "$(grep -c '^meta	pid' "$GUARD_TMP/sess-t")" "1" "re-arming keeps one pid line"
assert_eq "$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-np env -u CLAUDE_PID "$REPO/plugins/agents-core/bin/at" run-guard arm TST-003 >/dev/null 2>&1; grep -c '^meta	pid' "$GUARD_TMP/sess-np")" "0" "arm without CLAUDE_PID writes no pid line"
# A re-arm over a marker the fence reads as ON (empty, garbage, a CR anywhere) keeps the coordinator line; a well-formed
# marker without it stays off. Same fixtures as the coordinator cases in hooks/tests/test-hooks.sh (marker_wellformed).
arm_fixture() {  # <session> <printf format>
  printf "$2" > "$GUARD_TMP/$1"
  AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID="$1" at run-guard arm TST-003 >/dev/null 2>&1
  grep -Fxc $'meta\tcoordinator\ton' "$GUARD_TMP/$1"
}
assert_eq "$(arm_fixture m-empty '')" "1" "re-arm over an emptied marker keeps the coordinator line"
assert_eq "$(arm_fixture m-garbage 'garbage with no fields\n')" "1" "re-arm over a garbage marker keeps the coordinator line"
assert_eq "$(arm_fixture m-halfbad 'task\t/r\tX-1\nlooks fine\n')" "1" "re-arm over a half-bad marker keeps the coordinator line"
assert_eq "$(arm_fixture m-crlf 'task\t/r\tX-1\r\nmeta\tcoordinator\ton\r\n')" "1" "re-arm over a CRLF coordinator marker keeps the coordinator line"
assert_eq "$(arm_fixture m-crlf-plain 'task\t/r\tX-1\r\n')" "1" "re-arm over a CRLF marker keeps the coordinator line"
assert_eq "$(arm_fixture m-coord 'task\t/r\tX-1\nmeta\tcoordinator\ton\n')" "1" "re-arm over a well-formed coordinator marker keeps the line"
assert_eq "$(arm_fixture m-plain 'task\t/r\tX-1\nmeta\tarmed\tx\n')" "0" "re-arm over a well-formed plain marker stays off"
# prune: every old side file goes, an unrelated directory and fresh files stay, a dangling symlink does not stop arm
for sfx in "" .status .status.123 .count .watch; do : > "$GUARD_TMP/old$sfx"; done
mkdir -p "$GUARD_TMP/old.sent" "$GUARD_TMP/unrelated" "$GUARD_TMP/oldsub"; ln -s /nonexistent/x "$GUARD_TMP/dangling"
touch -d '30 days ago' "$GUARD_TMP"/old* "$GUARD_TMP/unrelated" "$GUARD_TMP/oldsub"
AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-t at run-guard arm TST-003 >/dev/null 2>&1
assert_eq "$?" "0" "arm survives a dangling symlink in the guard dir"
assert_eq "$(ls -A "$GUARD_TMP" | grep -c '^old')" "1" "the 14-day prune removes every old side file (only the old directory that is not ours stays)"
assert_exists "$GUARD_TMP/unrelated" "the prune keeps a directory that is not a .sent"
assert_exists "$GUARD_TMP/sess-t" "the prune keeps the live marker"
GUARD_NEW="$(mktemp -d)/fresh"
AGENTS_RUN_GUARD_DIR="$GUARD_NEW" CLAUDE_CODE_SESSION_ID=sess-t at run-guard arm TST-003 >/dev/null 2>&1
assert_eq "$(stat -c %a "$GUARD_NEW")" "700" "the guard dir is created private"
assert_eq "$(stat -c %a "$GUARD_NEW/sess-t")" "600" "the marker is private"
chmod 755 "$GUARD_NEW"; AGENTS_RUN_GUARD_DIR="$GUARD_NEW" CLAUDE_CODE_SESSION_ID=sess-t at run-guard arm TST-003 >/dev/null 2>&1
assert_eq "$(stat -c %a "$GUARD_NEW")" "700" "arm tightens a guard dir that already exists"
rm -rf "$(dirname "$GUARD_NEW")"
AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-t at run-guard arm NOPE-999 >/dev/null 2>&1
assert_eq "$?" "1" "run-guard arm refuses an unknown task"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" at run-guard arm TST-003 2>&1)"
assert_eq "$?" "3" "run-guard arm without a session id exits 3"
assert_stdout_contains "$GUARD_OUT" "CLAUDE_CODE_SESSION_ID or CODEX_SESSION_ID" "the missing-session message names both harness variables"
assert_stdout_contains "$GUARD_OUT" "Keep this turn open, wait for workers" "missing guard identity directs the coordinator to wait in its current turn"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-peer at run-guard arm TST-003 2>&1)"
assert_stdout_contains "$GUARD_OUT" "peer checks: not enabled" "arm says when no peer is configured"
git config agents.peers codex
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-peer PATH="$(dirname "$(command -v at)"):/usr/bin:/bin" at run-guard arm TST-003 2>&1)"
git config --unset agents.peers
assert_stdout_contains "$GUARD_OUT" "codex, which is not on PATH" "arm names a configured peer that is unavailable"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CODEX_SESSION_ID=codex-s at run-guard arm TST-003 2>&1)"
assert_eq "$?" "0" "run-guard arm accepts CODEX_SESSION_ID: $GUARD_OUT"
assert_contains "$GUARD_TMP/codex-s" "TST-003" "Codex arm writes its own session marker"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CODEX_SESSION_ID=codex-s at run-guard status 2>&1)"
assert_stdout_contains "$GUARD_OUT" "TST-003" "Codex status shows the armed target"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CODEX_SESSION_ID=codex-watch at run-guard arm --watch TST-003 2>&1)"
assert_eq "$?" "2" "Codex arm --watch exits 2"
assert_eq "$GUARD_OUT" "at: run-guard: the watchdog restarts only Claude sessions; arm without --watch" "Codex --watch prints one refusal line"
assert_eq "$(find "$GUARD_TMP" -maxdepth 1 -name 'codex-watch*' | wc -l)" "0" "Codex --watch writes no marker or side file"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CODEX_SESSION_ID=codex-watch-explicit at run-guard arm --watch --session codex-watch-explicit TST-003 2>&1)"
assert_eq "$?" "2" "Codex arm --watch with --session exits 2"
assert_eq "$GUARD_OUT" "at: run-guard: the watchdog restarts only Claude sessions; arm without --watch" "Codex --watch with --session prints one refusal line"
assert_eq "$(find "$GUARD_TMP" -maxdepth 1 -name 'codex-watch-explicit*' | wc -l)" "0" "Codex --watch with --session writes no marker or side file"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CODEX_SESSION_ID=codex-s at run-guard disarm 2>&1)"
assert_eq "$?" "0" "Codex disarm exits 0"
assert_missing "$GUARD_TMP/codex-s" "Codex disarm removes its marker"
GUARD_OUT="$(CODEX_SESSION_ID=codex-s at sup land TST-003 --allow-claude-files 2>&1)"
assert_eq "$?" "3" "sup refuses --allow-claude-files in a Codex session"
assert_stdout_contains "$GUARD_OUT" "owner's shell" "sup identifies the owner-only flag"
GUARD_OUT="$(AT_TASK_ROLE=implementer at sup land TST-003 --allow-claude-files 2>&1)"
assert_eq "$?" "3" "sup refuses --allow-claude-files for a child role without a session id"
assert_stdout_contains "$GUARD_OUT" "owner's shell" "sup identifies the owner-only flag for a child role"
printf 'kind=WAITING\n' > "$GUARD_TMP/sess-t.status"; mkdir "$GUARD_TMP/sess-t.sent"; : > "$GUARD_TMP/sess-t.watch"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-t at run-guard status 2>&1)"
printf 'kind=WAITING\ntext=caf\xc3 \xe2\x80\xa8kind=DONE\n' > "$GUARD_TMP/sess-t.status"; echo 3 > "$GUARD_TMP/sess-t.count"; : > "$GUARD_TMP/sess-t.sent/stalled"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-t at run-guard status 2>&1)"
assert_eq "$?" "0" "run-guard status survives invalid UTF-8 in .status"
assert_stdout_lacks "$GUARD_OUT" "| kind=DONE" "a Unicode line separator in .status does not forge a line"
assert_stdout_contains "$GUARD_OUT" "sent back 3 time(s)" "run-guard status shows the sent-back count"
assert_stdout_contains "$GUARD_OUT" "notified stalled" "run-guard status shows the notified events"
assert_stdout_contains "$GUARD_OUT" "watcher" "run-guard status shows a watcher"
printf 'kind=WAITING\n' > "$GUARD_TMP/sess-t.status"
touch "$GUARD_TMP/sess-t.status.99"
GUARD_OUT="$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-t at run-guard status 2>&1)"
assert_stdout_contains "$GUARD_OUT" "kind=WAITING" "run-guard status shows the status file"
AGENTS_RUN_GUARD_DIR="$GUARD_TMP" CLAUDE_CODE_SESSION_ID=sess-t at run-guard disarm >/dev/null 2>&1
assert_missing "$GUARD_TMP/sess-t" "run-guard disarm removes the marker"
assert_missing "$GUARD_TMP/sess-t.status" "run-guard disarm removes the status"
assert_missing "$GUARD_TMP/sess-t.sent" "run-guard disarm removes the sent events"
assert_missing "$GUARD_TMP/sess-t.watch" "run-guard disarm removes the watch file"
assert_missing "$GUARD_TMP/sess-t.status.99" "run-guard disarm removes a leftover status temp file"
# run-guard status --line: nothing without a marker, `run <ids> · <kind> <text, 60 chars>` with one
assert_eq "$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" at run-guard status --line --session sess-none 2>&1)" "" \
  "run-guard status --line prints nothing without a marker"
printf 'task\t%s\tTST-003\nstate\t/p/docs/_plans/_runs/slug-a/state.md\nmeta\tcwd\t%s\n' "$PWD" "$PWD" > "$GUARD_TMP/sess-l"
printf 'kind=WAITING\ntext=%s\n' "$(printf 'w%.0s' $(seq 70))" > "$GUARD_TMP/sess-l.status"
assert_eq "$(AGENTS_RUN_GUARD_DIR="$GUARD_TMP" at run-guard status --line --session sess-l 2>&1)" \
  "run TST-003 slug-a · WAITING $(printf 'w%.0s' $(seq 60))" "run-guard status --line prints the ids and the stop cut to 60"
# run-guard context: exit 1 with the context only when armed, unsupervised and past agents.contextBudget (in the cwd)
CTX_REPO="$WORKDIR/ctx-repo"; git init -q "$CTX_REPO"
printf '{"type":"assistant","message":{"id":"m1","model":"x","usage":{"input_tokens":10,"cache_creation_input_tokens":0,"cache_read_input_tokens":%s}}}\n' 1000 > "$GUARD_TMP/small.jsonl"
printf '{"type":"assistant","message":{"id":"m1","model":"x","usage":{"input_tokens":10,"cache_creation_input_tokens":0,"cache_read_input_tokens":%s}}}\n' 200000 > "$GUARD_TMP/big.jsonl"
ctx() { # ctx <transcript> [budget|-]: "<exit> <stdout>" of `at run-guard context` for session sess-l, run in CTX_REPO
  if [ "${2:--}" = - ]; then git -C "$CTX_REPO" config --unset agents.contextBudget; else git -C "$CTX_REPO" config agents.contextBudget "$2"; fi
  local out; out="$(cd "$CTX_REPO" && AGENTS_RUN_GUARD_DIR="$GUARD_TMP" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 \
    timeout 10 "$REPO/plugins/agents-core/bin/at" run-guard context --session sess-l --transcript "$GUARD_TMP/$1" 2>&1)"
  echo "$? $out"
}
printf 'kind=WAITING\n' > "$GUARD_TMP/sess-l.status"
assert_eq "$(ctx big.jsonl)" "1 200010" "run-guard context: past the default budget exits 1 with the context"
assert_eq "$(ctx small.jsonl)" "0 " "run-guard context: under the default budget exits 0"
assert_eq "$(ctx small.jsonl 500)" "1 1010" "run-guard context: a lower agents.contextBudget in the cwd triggers"
assert_eq "$(ctx big.jsonl 0)" "0 " "run-guard context: agents.contextBudget 0 never triggers"
assert_eq "$(ctx big.jsonl lots)" "1 200010" "run-guard context: a non-numeric budget falls back to the default"
mkdir -p "$CTX_REPO/.claude"
printf '{"autoCompactWindow":300000}\n' > "$CTX_REPO/.claude/settings.json"
assert_eq "$(ctx big.jsonl)" "0 " "run-guard context: repo autoCompactWindow disables the default budget"
assert_eq "$(ctx big.jsonl 150000)" "1 200010" "run-guard context: an explicit budget wins over autoCompactWindow"
printf '{"autoCompactWindow":"auto"}\n' > "$CTX_REPO/.claude/settings.json"
assert_eq "$(ctx big.jsonl)" "1 200010" "run-guard context: auto keeps the default budget"
rm "$CTX_REPO/.claude/settings.json"
printf '{"autoCompactWindow":null}\n' > "$CTX_REPO/.claude/settings.local.json"
assert_eq "$(ctx big.jsonl)" "1 200010" "run-guard context: null keeps the default budget"
printf '{"autoCompactWindow":300000}\n' > "$CTX_REPO/.claude/settings.json"
assert_eq "$(ctx big.jsonl)" "0 " "run-guard context: null local setting falls through to positive project setting"
# Configuration-only doctor uses checkout declarations, emits no arbitrary values and leaves both clients idle.
context_doctor() (
  cd "$CTX_REPO" || exit 1
  unset CLAUDE_CODE_AUTO_COMPACT_WINDOW DISABLE_AUTO_COMPACT DISABLE_COMPACT
  GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 timeout 10 at doctor --context "$@"
)
# Keep a positive checkout window in place to distinguish invalid explicit budgets from absent ones.
assert_eq "$(ctx big.jsonl -1)" "0 " "negative explicit handoff budget stays off"
assert_stdout_contains "$(context_doctor)" "off (git agents.contextBudget)" "doctor preserves negative budget"
oversized_budget="$(python3 -c 'print("9" * 4500)')"
assert_eq "$(ctx big.jsonl "$oversized_budget")" "1 200010" "oversized budget triggers the default handoff"
ctx_out="$(context_doctor 2>&1)"
assert_eq "$?" "0" "doctor accepts a checkout with an oversized budget"
assert_stdout_contains "$ctx_out" "150000 tokens (invalid git agents.contextBudget)" "doctor reports the invalid explicit budget"
assert_stdout_lacks "$ctx_out" "${oversized_budget:0:20}" "doctor never echoes the oversized budget"
git -C "$CTX_REPO" config --unset agents.contextBudget
mkdir -p "$CTX_REPO/.codex"
cat > "$CTX_REPO/.codex/config.toml" <<'TOML'
model_auto_compact_token_limit = 150000
model_auto_compact_token_limit_scope = "body_after_prefix"
model_context_window = 1000000
[unrelated]
access_key = "private-fixture"
TOML
printf '{"autoCompactWindow":180000,"autoCompactEnabled":false,"env":{"DISABLE_AUTO_COMPACT":"1"}}\n' \
  > "$CTX_REPO/.claude/settings.local.json"
ctx_out="$(context_doctor)"
assert_stdout_contains "$ctx_out" "Claude settings.json autoCompactWindow = 300000" "doctor reports repo declaration"
assert_stdout_contains "$ctx_out" "checkout window = 180000 (settings.local.json)" "doctor reports local window override"
assert_stdout_contains "$ctx_out" "autoCompactEnabled = disabled" "doctor preserves disabled setting"
assert_stdout_contains "$ctx_out" "DISABLE_AUTO_COMPACT = disable requested" "doctor reports settings env declaration"
assert_stdout_contains "$ctx_out" "model_auto_compact_token_limit = 150000" "doctor reports Codex limit"
assert_stdout_contains "$ctx_out" "model_auto_compact_token_limit_scope = body_after_prefix" "doctor reports counted scope"
assert_stdout_contains "$ctx_out" "model_context_window = 1000000" "doctor reports distinct Codex capacity"
assert_stdout_contains "$ctx_out" "Codex effective native trigger = unknown" "no active Codex threshold inferred"
assert_stdout_contains "$ctx_out" "Armed unsupervised handoff budget = off" "guard still sees positive checkout window"
assert_stdout_contains "$ctx_out" "Last observed compaction = unknown" "doctor invents no compaction"
assert_stdout_lacks "$ctx_out" "private-fixture" "config secrets stay private"
printf '{"autoCompactWindow":"auto"}\n' > "$CTX_REPO/.claude/settings.local.json"
assert_stdout_contains "$(context_doctor)" "checkout window = 300000 (settings.json)" "local auto leaves numeric repo declaration"
printf '{"autoCompactWindow":0}\n' > "$CTX_REPO/.claude/settings.json"
printf 'model_auto_compact_token_limit = 0\n' > "$CTX_REPO/.codex/config.toml"
ctx_out="$(context_doctor)"
assert_stdout_contains "$ctx_out" "0 (below 100000 minimum)" "zero Claude window is unsupported"
assert_stdout_contains "$ctx_out" "0 (nonpositive, behavior unverified)" "zero Codex limit is never assumed to disable compaction"
assert_stdout_contains "$ctx_out" "150000 tokens (default)" "zero checkout window keeps fallback budget"
git -C "$CTX_REPO" config agents.contextBudget 88000
ctx_out="$(cd "$CTX_REPO" && CLAUDE_CODE_AUTO_COMPACT_WINDOW=200k DISABLE_COMPACT=1 at doctor --context)"
assert_stdout_contains "$ctx_out" "process env CLAUDE_CODE_AUTO_COMPACT_WINDOW = 200k" "doctor exposes environment window"
assert_stdout_contains "$ctx_out" "process env DISABLE_COMPACT = disable requested" "doctor exposes disable flag"
assert_stdout_contains "$ctx_out" "88000 tokens (git agents.contextBudget)" "explicit guard budget wins"
git -C "$CTX_REPO" config --unset agents.contextBudget
printf '{"autoCompactWindow":"private-fixture"}\n' > "$CTX_REPO/.claude/settings.json"
printf 'model_auto_compact_token_limit = "private-fixture"\n' > "$CTX_REPO/.codex/config.toml"
ctx_out="$(context_doctor)"
assert_stdout_contains "$ctx_out" "autoCompactWindow = unsupported value" "doctor identifies invalid Claude legacy values"
assert_stdout_contains "$ctx_out" "model_auto_compact_token_limit = unsupported value" "doctor identifies invalid Codex values"
assert_stdout_lacks "$ctx_out" "private-fixture" "invalid context values stay private"
rm "$CTX_REPO/.codex/config.toml"
printf 'model_auto_compact_token_limit = 432101\n' > "$WORKDIR/private-config"
ln -s "$WORKDIR/private-config" "$CTX_REPO/.codex/config.toml"
ctx_out="$(context_doctor)"
assert_stdout_contains "$ctx_out" "TOML unreadable or unsupported" "doctor rejects linked config"
assert_stdout_lacks "$ctx_out" "432101" "doctor does not follow linked config"
rm "$CTX_REPO/.claude/settings.local.json"
rm "$CTX_REPO/.claude/settings.json"
window_file="$CTX_REPO/.claude/settings.local.json"
python3 -c 'import json, sys; sys.stdout.write(json.dumps({"autoCompactWindow":222222}).ljust(1024 * 1024))' > "$window_file"
assert_eq "$(ctx big.jsonl)" "0 " "guard accepts a positive local window at the settings size limit"
assert_stdout_contains "$(context_doctor)" "off (positive settings.local.json autoCompactWindow)" "doctor accepts the same local window"
printf ' ' >> "$window_file"
printf '{"autoCompactWindow":222222}\n' > "$WORKDIR/linked-window"
for fixture in oversized symlink fifo directory malformed; do
  case "$fixture" in
    symlink) ln -s "$WORKDIR/linked-window" "$window_file" ;;
    fifo) mkfifo "$window_file" ;;
    directory) mkdir "$window_file" ;;
    malformed) printf '{"autoCompactWindow":222222' > "$window_file" ;;
  esac
  assert_eq "$(ctx big.jsonl)" "1 200010" "guard uses fallback for $fixture settings"
  ctx_out="$(context_doctor 2>&1)"
  assert_stdout_contains "$ctx_out" "Claude settings.local.json unreadable or unsupported" "doctor rejects $fixture settings"
  assert_stdout_lacks "$ctx_out" "222222" "doctor hides contents of $fixture settings"
  if [[ -d "$window_file" ]]; then rmdir "$window_file"; else rm "$window_file"; fi
done
assert_eq "$(AGENTS_SUPERVISOR=p1 ctx big.jsonl)" "0 " "run-guard context: a supervised session exits 0"
assert_eq "$(ctx nope.jsonl)" "0 " "run-guard context: an unreadable transcript exits 0"
printf 'kind=DONE\n' > "$GUARD_TMP/sess-l.status"
assert_eq "$(ctx big.jsonl)" "0 " "run-guard context: a DONE marker exits 0"
rm -rf "$GUARD_TMP"
# at task status: open runs in both run trees, one line each, fields from state.md and the marker's last stop
ST_REPO="$WORKDIR/status-repo"; ST_GUARD="$(mktemp -d)"
mkdir -p "$ST_REPO"/docs/tasks_manager/_runs/{TST-010,TST-011} "$ST_REPO/docs/_plans/_runs/plan-x"
git -C "$ST_REPO" init -q .
st_state() { # ST_FILE=<file> st_state <row status>...: a state.md with one row per status
  { printf -- '---\ntask: x\n---\n# Run ledger\n\n| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |\n|---|---|---|---|---|---|---|---|---|\n'
    local n=0 s; for s in "$@"; do n=$((n + 1)); printf '| %s | %s | 1 | | | | | | |\n' "$n" "$s"; done
    printf '\nNote: first note\nNote: %s\n' "$(printf 'n%.0s' $(seq 90))"; } > "$ST_FILE"
}
ST_FILE="$ST_REPO/docs/tasks_manager/_runs/TST-010/state.md" st_state committed implementing pending
ST_FILE="$ST_REPO/docs/tasks_manager/_runs/TST-011/state.md" st_state committed committed
ST_FILE="$ST_REPO/docs/_plans/_runs/plan-x/state.md" st_state reviewing
printf 'task\t%s\tTST-010\nmeta\tcwd\t%s\n' "$ST_REPO" "$ST_REPO" > "$ST_GUARD/sess-s"
printf 'kind=BLOCKED\ntext=which schema\n' > "$ST_GUARD/sess-s.status"
ST_OUT="$(cd "$ST_REPO" && AGENTS_RUN_GUARD_DIR="$ST_GUARD" at task status 2>&1)"
assert_eq "$(printf '%s\n' "$ST_OUT" | wc -l | tr -d ' ')" "2" "at task status lists the two open runs only: $ST_OUT"
assert_eq "$(printf '%s\n' "$ST_OUT" | grep '^TST-010')" \
  "TST-010 · 1/3 committed · phase 2 implementing · Note: $(printf 'n%.0s' $(seq 74)) · BLOCKED which schema" \
  "at task status fields: id, committed/total, current row, last Note cut to 80, last stop"
assert_eq "$(printf '%s\n' "$ST_OUT" | grep '^plan-x')" "plan-x · 0/1 committed · phase 1 reviewing · Note: $(printf 'n%.0s' $(seq 74))" \
  "at task status lists a run under docs/_plans/_runs/"
assert_eq "$(cd "$ST_REPO" && AGENTS_RUN_GUARD_DIR="$ST_GUARD" at task status plan-x 2>&1 | wc -l | tr -d ' ')" "1" \
  "at task status <id> shows only that run"
# session-written text reaches a terminal: control bytes in a row cell, a Note: line, a .status kind or a marker line are dropped
mkdir -p "$ST_REPO/docs/tasks_manager/_runs/TST-012"
ST_FILE="$ST_REPO/docs/tasks_manager/_runs/TST-012/state.md" st_state $'pend\033[2Jing'
printf 'Note: evil \033]0;pwned\007\n' >> "$ST_REPO/docs/tasks_manager/_runs/TST-012/state.md"
printf 'task\t%s\tTST-012\x1b[2J\ntask\t%s\tTST-012\nmeta\tcwd\t%s\n' "$ST_REPO" "$ST_REPO" "$ST_REPO" > "$ST_GUARD/sess-c"
printf 'kind=WAIT\033[31mING\ntext=x\n' > "$ST_GUARD/sess-c.status"
ST_OUT="$(cd "$ST_REPO" && AGENTS_RUN_GUARD_DIR="$ST_GUARD" at task status TST-012 2>&1
  AGENTS_RUN_GUARD_DIR="$ST_GUARD" at run-guard status --line --session sess-c 2>&1
  AGENTS_RUN_GUARD_DIR="$ST_GUARD" at run-guard status --session sess-c 2>&1)"
assert_stdout_lacks "$ST_OUT" $'\033' "status output carries no escape byte from state.md, .status or the marker"
assert_stdout_contains "$ST_OUT" "Note: evil ]0;pwned" "the Note: text is kept without its control bytes"
assert_stdout_contains "$ST_OUT" "WAIT[31mING x" "the .status kind is kept without its control bytes"
# a marker `state` path outside the repo (or not named state.md) is never read
mkdir -p "$WORKDIR/outside-run"; ST_FILE="$WORKDIR/outside-run/state.md" st_state pending; echo 'Note: secret' >> "$WORKDIR/outside-run/state.md"
cp "$WORKDIR/outside-run/state.md" "$ST_REPO/notes.txt"
printf 'state\t%s\nstate\t%s\nmeta\tcwd\t%s\n' "$WORKDIR/outside-run/state.md" "$ST_REPO/notes.txt" "$ST_REPO" > "$ST_GUARD/sess-o"
ST_OUT="$(cd "$ST_REPO" && AGENTS_RUN_GUARD_DIR="$ST_GUARD" at task status 2>&1)"
assert_stdout_lacks "$ST_OUT" "secret" "at task status ignores a marker state path outside the repo or not named state.md: $ST_OUT"
# a malformed marker line: --line prints the valid part and exits 0
printf 'state\ntask\t/r\tTST-013\n' > "$ST_GUARD/sess-m"
assert_eq "$(AGENTS_RUN_GUARD_DIR="$ST_GUARD" at run-guard status --line --session sess-m 2>&1; echo "rc=$?")" "run TST-013
rc=0" "run-guard status --line skips a malformed marker line"
# an unreadable guard dir still lists the repo's runs
chmod 000 "$ST_GUARD"
assert_stdout_contains "$(cd "$ST_REPO" && AGENTS_RUN_GUARD_DIR="$ST_GUARD" at task status 2>&1)" "plan-x · 0/1 committed" \
  "at task status lists the repo runs when the guard dir is unreadable"
chmod 700 "$ST_GUARD"
rm -rf "$ST_GUARD"
# at notify: title is $1, stdin is the body, the command comes from AGENTS_NOTIFY_CMD or `git config` in the cwd
NT="$(mktemp -d)"; NLOG="$NT/log"; NAT="$REPO/plugins/agents-core/bin/at"
printf '#!/bin/sh\n{ echo "$1"; cat; } >> "%s"\n' "$NLOG" > "$NT/send.sh"; chmod +x "$NT/send.sh"
printf 'body line\n' | env -u AGENTS_NOTIFY_CMD GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null at notify "no command" >/dev/null 2>&1
assert_eq "$?" "0" "at notify with nothing configured exits 0"
assert_missing "$NLOG" "at notify with nothing configured sends nothing"
printf 'body $(touch %s/pwn)\n' "$NT" | AGENTS_NOTIFY_CMD="$NT/send.sh" at notify 'the title; touch '"$NT"'/pwn2' >/dev/null 2>&1
assert_contains "$NLOG" "the title; touch" "at notify gives a plain program name the title as its argument"
assert_contains "$NLOG" 'body $(touch' "at notify passes the body on stdin"
assert_missing "$NT/pwn" "at notify never runs the body as shell"
assert_missing "$NT/pwn2" "at notify never runs the title as shell"
: > "$NLOG"; printf '#!/bin/sh\nfor a in "$@"; do echo "arg=$a"; done >> "%s"\n' "$NLOG" > "$NT/args.sh"; chmod +x "$NT/args.sh"
printf 'b' | AGENTS_NOTIFY_CMD="$NT/args.sh --to 'the owner'" at notify "last title" >/dev/null 2>&1
assert_eq "$(tr '\n' '|' < "$NLOG")" "arg=--to|arg=the owner|arg=last title|" "at notify: the command's own arguments come first, the title last"
: > "$NLOG"; (cd "$NT" && printf 'b' | AGENTS_NOTIFY_CMD="$NT/args.sh ; touch pwned > out" at notify "t" >/dev/null 2>&1)
assert_missing "$NT/pwned" "at notify: the command is not read by a shell"
assert_missing "$NT/out" "at notify: no redirect is applied"
printf 'x' | AGENTS_NOTIFY_CMD="exit 9" at notify t >/dev/null 2>&1
assert_eq "$?" "1" "at notify exits 1 when the configured command fails"
mkdir "$NT/repo" "$NT/other" && git -C "$NT/repo" init -q && git -C "$NT/repo" config agents.notifyCommand "$NT/send.sh"
: > "$NLOG"; (cd "$NT/repo" && printf 'b' | env -u AGENTS_NOTIFY_CMD "$NAT" notify "from git config" >/dev/null 2>&1)
assert_contains "$NLOG" "from git config" "at notify reads git config agents.notifyCommand in its own cwd"
# --event: the key is created exclusively, only for a send that worked, and only inside <session>.sent
GD="$NT/g"; mkdir "$GD"; gnotify() { printf 'b\n' | AGENTS_RUN_GUARD_DIR="$GD" "$NAT" notify "$@" >/dev/null 2>&1; }
: > "$NLOG"; export AGENTS_NOTIFY_CMD="$NT/send.sh"
gnotify ev --event k1 --session s1; gnotify ev --event k1 --session s1
assert_eq "$?" "0" "at notify --event exits 0 for an event sent earlier"
assert_eq "$(grep -c '^ev$' "$NLOG")" "1" "at notify --event sends once"
gnotify ev2 --event '../x' --session s1; gnotify ev2 --event k --session '../s'
assert_eq "$(grep -c '^ev2$' "$NLOG")" "0" "at notify refuses an event key or session that is not a plain name: nothing sent"
assert_missing "$GD/x" "at notify a bad event key creates no file outside .sent"
assert_missing "$GD/../s.sent" "at notify a bad session creates no directory"
printf 'b' | "$NAT" notify ev3 --event k3 >/dev/null 2>&1; assert_eq "$?" "2" "at notify --event without --session is a usage error"
# a send that did not leave frees its key; no command creates no key
gnotify ev4 --event k4 --session s2; : > "$NLOG"
printf 'b' | AGENTS_NOTIFY_CMD=false AGENTS_RUN_GUARD_DIR="$GD" "$NAT" notify ev5 --event k5 --session s3 >/dev/null 2>&1
assert_missing "$GD/s3.sent/k5" "at notify: a failing command leaves no key"
gnotify ev5 --event k5 --session s3; assert_eq "$(grep -c '^ev5$' "$NLOG")" "1" "at notify: the event is sent once a working command exists"
printf 'b' | env -u AGENTS_NOTIFY_CMD GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 AGENTS_RUN_GUARD_DIR="$GD" "$NAT" notify ev6 --event k6 --session s4 >/dev/null 2>&1
assert_missing "$GD/s4.sent/k6" "at notify: no command configured creates no key"
gnotify ev6 --event k6 --session s4; assert_eq "$(grep -c '^ev6$' "$NLOG")" "1" "at notify: a command configured later sends the same event"
# a .sent that cannot hold a key: send undeduped; never follow a symlink
mkdir -p "$NT/g2/s5.sent"; chmod 500 "$NT/g2/s5.sent"
: > "$NLOG"; GD="$NT/g2"; gnotify ev7 --event k7 --session s5; gnotify ev7 --event k7 --session s5
assert_eq "$(grep -c '^ev7$' "$NLOG")" "2" "at notify: a read-only .sent sends, undeduped"
chmod 700 "$NT/g2/s5.sent"
mkdir "$NT/elsewhere" "$NT/g3"; ln -s "$NT/elsewhere" "$NT/g3/s6.sent"; GD="$NT/g3"; : > "$NLOG"; gnotify ev8 --event k8 --session s6
assert_eq "$(grep -c '^ev8$' "$NLOG")" "1" "at notify: a symlinked .sent still sends"
assert_eq "$(ls "$NT/elsewhere" | wc -l | tr -d ' ')" "0" "at notify does not create a key through a symlinked .sent"
# a hanging command and its child are gone after the timeout, and the send counts as failed (exit 1)
printf '#!/bin/sh\nsleep 30 &\necho $! > "%s/childpid"\nsleep 30\n' "$NT" > "$NT/hang.sh"; chmod +x "$NT/hang.sh"
SECONDS=0; printf 'b' | AGENTS_NOTIFY_CMD="$NT/hang.sh" AGENTS_NOTIFY_TIMEOUT=0.5 "$NAT" notify t >/dev/null 2>&1
assert_eq "$?" "1" "at notify exits 1 after a timeout"
assert_eq "$([ "$SECONDS" -lt 5 ] && echo fast)" "fast" "at notify returns shortly after AGENTS_NOTIFY_TIMEOUT"
for _ in $(seq 20); do kill -0 "$(cat "$NT/childpid")" 2>/dev/null || break; sleep 0.1; done
assert_eq "$(kill -0 "$(cat "$NT/childpid")" 2>/dev/null && echo alive || echo gone)" "gone" "at notify kills the child of a timed-out command"
unset AGENTS_NOTIFY_CMD
rm -rf "$NT"
TASK_RUN_DRY="$(at task run TST-003 --harness claude --dry-run 2>&1)"
assert_eq "$?" "0" "at task run --dry-run exits 0: $TASK_RUN_DRY"
if grep -q '\[dry-run\] phase 3' <<<"$TASK_RUN_DRY"; then pass; else fail "at task run --dry-run lists every phase: $TASK_RUN_DRY"; fi
IMPL_CARD="$(PYTHONPATH="$REPO/plugins/agents-core/lib" python3 -c 'import sys, task_run; from pathlib import Path; print(task_run.card_body(Path(sys.argv[1]), "implementer"))' "$REPO/plugins/agents-core")"
assert_stdout_contains "$IMPL_CARD" 'names a `Report path:` instead, write that same report to the file and keep your chat reply to at most 15 lines' \
  "at task run's implementer card still has a Report path: prompt write the report file"
rm -rf docs/tasks_manager/_runs/TST-003 docs/tasks_manager/_todos/TST-003-F_brief-source.md
at ledger sync >/dev/null 2>&1

# --- at update --------------------------------------------------------------
FAKEHOME="$WORKDIR/fakehome"
mkdir -p "$FAKEHOME"
# These cases require a successful empty inventory, independent of installed CLIs.
EMPTY_INVENTORY_BIN="$WORKDIR/empty-inventory-bin"
mkdir -p "$EMPTY_INVENTORY_BIN"
cat > "$EMPTY_INVENTORY_BIN/claude" <<'EMPTYCLI'
#!/bin/sh
[ "$*" = 'plugin list --json' ] || exit 1
printf '[]\n'
EMPTYCLI
chmod +x "$EMPTY_INVENTORY_BIN/claude"
UPDATE_EMPTY="$(HOME="$FAKEHOME" PATH="$EMPTY_INVENTORY_BIN:$PATH" at update --check 2>&1)"; UPDATE_EMPTY_RC=$?
assert_eq "$UPDATE_EMPTY_RC" "1" "at update --check exits 1 when nothing is installed"
assert_stdout_contains "$UPDATE_EMPTY" "at bootstrap" \
  "the no-plugins message points at at bootstrap"

mkdir -p "$FAKEHOME/.claude/plugins/cache/agents-template/agents-core/1.0.1"
mkdir -p "$FAKEHOME/.claude/plugins/cache/agents-template/agents-core/1.1.0"
mkdir -p "$FAKEHOME/.claude/plugins/cache/agents-template/agents-tasks/1.1.0"
UPDATE_CHECK="$(HOME="$FAKEHOME" PATH="$EMPTY_INVENTORY_BIN:$PATH" at update --check 2>&1)"; UPDATE_CHECK_RC=$?
assert_eq "$UPDATE_CHECK_RC" "1" "a valid empty live inventory overrides stale cache entries"
assert_stdout_contains "$UPDATE_CHECK" "no agents-template plugins" \
  "stale caches are not reported as configured plugins"
assert_stdout_lacks "$UPDATE_CHECK" "$ claude" "--check runs no harness commands"

# Cache inventories stay separate and sort semantic versions numerically.
mkdir -p "$FAKEHOME/.codex/plugins/cache/agents-template/agents-core/1.9.0"
mkdir -p "$FAKEHOME/.codex/plugins/cache/agents-template/agents-core/1.10.0"
python3 - "$AT_PY" "$FAKEHOME" <<'PYUPDATE'
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
inventory = at.installed_plugins(pathlib.Path(sys.argv[2]))
assert set(inventory) == {"claude", "codex"}
assert inventory["claude"]["agents-core"] == ["1.0.1", "1.1.0"]
assert inventory["codex"]["agents-core"] == ["1.9.0", "1.10.0"]
PYUPDATE
assert_eq "$?" "0" "installed plugin inventories stay separate and sort semantically"

# Live inventory distinguishes a valid empty result from a failed query, and
# an inventory record selects its own installed version instead of a newer stale cache.
python3 - "$AT_PY" "$FAKEHOME" <<'PYINVENTORY'
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
home = pathlib.Path(sys.argv[2])
at._run_json = lambda cmd: [] if cmd[0] == "claude" else {"installed": []}
assert at.cli_plugin_inventory("claude") == {}
assert at.cli_plugin_inventory("codex") == {}
# An unfiltered Codex query downloads the remote catalogue and outlives the query timeout on a cold cache.
seen = []
at._run_json = lambda cmd: seen.append(cmd)
at.cli_plugin_inventory("codex")
assert seen[0][seen[0].index("--marketplace") + 1] == "agents-template", seen
at._run_json = lambda cmd: None
assert at.cli_plugin_inventory("claude") is None
assert at.cli_plugin_inventory("codex") is None
active = home / ".codex/plugins/cache/agents-template/agents-core/1.2.0"
stale = home / ".codex/plugins/cache/agents-template/agents-core/9.9.0"
active.mkdir(parents=True, exist_ok=True)
stale.mkdir(parents=True, exist_ok=True)
root = at._plugin_root_from_record(
    "codex", "agents-core", {"version": "1.2.0"}, home,
)
assert root == active, (root, active)

# The selected core harness does not constrain where task wrappers are found.
cross_home = home / "cross-harness"
claude_core = cross_home / ".claude/plugins/cache/agents-template/agents-core/1.2.0"
codex_tasks = cross_home / ".codex/plugins/cache/agents-template/agents-tasks/1.2.0"
(claude_core / "skills").mkdir(parents=True)
(codex_tasks / "skills").mkdir(parents=True)
at.os.environ.pop("AT_TASKS_ROOT", None)
at.os.environ["HOME"] = str(cross_home)
at.core_root = lambda: claude_core
assert at.find_tasks_root() == codex_tasks
claude_tasks = cross_home / ".claude/plugins/cache/agents-template/agents-tasks/1.2.0"
(claude_tasks / "skills").mkdir(parents=True)
assert at.find_tasks_root() == claude_tasks

# A cache outside $HOME (CLAUDE_CONFIG_DIR / CODEX_HOME) is found next to the running core plugin.
elsewhere = home / "elsewhere" / "plugins" / "cache" / "agents-template"
moved_core = elsewhere / "agents-core" / "1.2.0"
(moved_core / "skills").mkdir(parents=True)
for version in ("1.2.0", "1.10.0"):
    (elsewhere / "agents-tasks" / version / "skills").mkdir(parents=True)
at.os.environ["HOME"] = str(home / "empty-home")
at.core_root = lambda: moved_core
assert at.find_tasks_root() == elsewhere / "agents-tasks" / "1.10.0"
PYINVENTORY
assert_eq "$?" "0" "live inventory and cross-harness task cache resolution are deterministic"

# Codex command planning is source- and capability-aware and never emits plugin update.
python3 - "$AT_PY" <<'PYCODEXPLAN'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
names = ["agents-core", "agents-tasks"]
local = at.codex_update_commands(names, "local", supports=lambda cmd: False)
assert local == [
    ["codex", "plugin", "add", "agents-core@agents-template"],
    ["codex", "plugin", "add", "agents-tasks@agents-template"],
]
modern = at.codex_update_commands(
    names, "git", supports=lambda cmd: cmd[-1] == "upgrade",
)
assert modern[0] == ["codex", "plugin", "marketplace", "upgrade", "agents-template"]
legacy = at.codex_update_commands(
    names, "git", supports=lambda cmd: cmd[-1] == "update",
)
assert legacy[0] == ["codex", "plugin", "marketplace", "update", "agents-template"]
assert all(command[2] != "update" for command in modern[1:])
try:
    at.codex_update_commands(names, "git", supports=lambda cmd: False)
except ValueError:
    pass
else:
    raise AssertionError("unsupported Codex command set must fail")
PYCODEXPLAN
assert_eq "$?" "0" "Codex update command plans cover local, modern Git and legacy Git"

python3 - "$AT_PY" <<'PYUPDATEFLOW'
import argparse, contextlib, importlib.util, io, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)

CAVEMAN_INSTALL = [
    ["claude", "plugin", "marketplace", "add", "JuliusBrussee/caveman"],
    ["claude", "plugin", "install", "caveman@caveman"],
]
CAVEMAN_REFRESH = [
    ["claude", "plugin", "marketplace", "update", "caveman"],
    ["claude", "plugin", "update", "caveman@caveman"],
]
CAVEMAN_CODEX = [["npx", "--yes", "skills@1", "add", "JuliusBrussee/caveman", "--skill", "caveman",
                  "-g", "-a", "codex", "-y"]]
assert at.companion_commands("claude") == CAVEMAN_INSTALL
assert at.companion_commands("claude", installed=True) == CAVEMAN_REFRESH
assert at.companion_commands("codex") == at.companion_commands("codex", installed=True) == CAVEMAN_CODEX

# claude_plugin_installed reads the live plugin list: user-scope rows count, project-scope rows do not.
at._run_json = lambda cmd: [{"id": "caveman@caveman", "scope": "user"}]
assert at.claude_plugin_installed("caveman@caveman") is True
at._run_json = lambda cmd: [{"id": "caveman@caveman"}]
assert at.claude_plugin_installed("caveman@caveman") is True
at._run_json = lambda cmd: [{"id": "caveman@caveman", "scope": "project", "projectPath": "/elsewhere"}]
assert at.claude_plugin_installed("caveman@caveman") is False
at._run_json = lambda cmd: []
assert at.claude_plugin_installed("caveman@caveman") is False
at._run_json = lambda cmd: None
assert at.claude_plugin_installed("caveman@caveman") is False

# A companion failure or missing npx is reported, never counted as a bootstrap/update failure.
at.shutil.which = lambda name: None if name == "npx" else f"/fake/{name}"
skipped_cmds = []
at._run = lambda command: skipped_cmds.append(command) or True
assert at._install_companions("codex") == "skipped" and skipped_cmds == []
at.shutil.which = lambda name: f"/fake/{name}"
at._run = lambda command: False
at.claude_plugin_installed = lambda plugin_id: False
assert at._install_companions("claude") == "failed"

# These cases test harness selection; per-record re-pinning has its own test below.
at.claude_install_records = lambda home: []
at.setup_notify = lambda: None
at.install_user_rules = lambda harness: 0  # this block runs with the real HOME; tested below with its own

def run_case(cached, reported, args, source_type=None, caveman_installed=False):
    commands = []
    at.installed_plugins = lambda: cached
    at.cli_plugin_inventory = lambda harness: reported.get(harness, {})
    at.shutil.which = lambda harness: f"/fake/{harness}"
    at._run = lambda command: commands.append(command) or True
    at._verify_codex_cache = lambda names: []
    at._command_supported = lambda command: command[-1] == "upgrade"
    at.codex_marketplace_source_type = lambda: source_type
    at.claude_plugin_installed = lambda plugin_id: caveman_installed
    rc = at.cmd_update(args)
    assert rc == 0
    return commands

# A failed live query falls back to cache state; a valid empty result does not.
at.installed_plugins = lambda: {
    "claude": {"agents-core": ["1.1.0"]}, "codex": {},
}
at.cli_plugin_inventory = lambda harness: None
at.shutil.which = lambda harness: f"/fake/{harness}"
assert at.cmd_update(argparse.Namespace(check=True, claude=False, codex=False)) == 0

# A successful live query is authoritative even when a newer stale cache exists.
at.installed_plugins = lambda: {
    "claude": {}, "codex": {"agents-core": ["1.2.0", "9.9.0"]},
}
at.cli_plugin_inventory = lambda harness: (
    {"agents-core": {"version": "1.2.0", "enabled": True}}
    if harness == "codex" else {}
)
display = io.StringIO()
with contextlib.redirect_stdout(display):
    display_rc = at.cmd_update(argparse.Namespace(check=True, claude=False, codex=False))
assert display_rc == 0
assert "agents-core      1.2.0  (also cached: 9.9.0)" in display.getvalue()

claude = run_case(
    {"claude": {"agents-core": ["1.2.0"]}, "codex": {}},
    {"claude": {"agents-core": {"version": "1.2.0", "enabled": True}}, "codex": {}},
    argparse.Namespace(check=False, claude=False, codex=False),
)
assert claude == [
    ["claude", "plugin", "marketplace", "update", "agents-template"],
    ["claude", "plugin", "update", "agents-core@agents-template"],
    *CAVEMAN_INSTALL,
]

# A machine bootstrapped before the companion existed gets it installed; one that has it gets a refresh.
claude_refresh = run_case(
    {"claude": {"agents-core": ["1.2.0"]}, "codex": {}},
    {"claude": {"agents-core": {"version": "1.2.0", "enabled": True}}, "codex": {}},
    argparse.Namespace(check=False, claude=False, codex=False),
    caveman_installed=True,
)
assert claude_refresh[2:] == CAVEMAN_REFRESH

codex = run_case(
    {"claude": {}, "codex": {"agents-core": ["1.2.0"]}},
    {"claude": {}, "codex": {"agents-core": {
        "version": "1.2.0", "enabled": True, "installed": True, "source_type": "local",
    }}},
    argparse.Namespace(check=False, claude=False, codex=False),
)
assert codex == [["codex", "plugin", "add", "agents-core@agents-template"], *CAVEMAN_CODEX]

mixed = run_case(
    {
        "claude": {"agents-core": ["1.2.0"]},
        "codex": {"agents-core": ["1.2.0"]},
    },
    {
        "claude": {"agents-core": {"version": "1.2.0", "enabled": True}},
        "codex": {"agents-core": {
            "version": "1.2.0", "enabled": True, "installed": True, "source_type": "local",
        }},
    },
    argparse.Namespace(check=False, claude=False, codex=False),
)
assert mixed == [
    ["claude", "plugin", "marketplace", "update", "agents-template"],
    ["claude", "plugin", "update", "agents-core@agents-template"],
    *CAVEMAN_INSTALL,
    ["codex", "plugin", "add", "agents-core@agents-template"],
    *CAVEMAN_CODEX,
]

# A successful empty live inventory suppresses stale cache fallback.
at.installed_plugins = lambda: {
    "claude": {}, "codex": {"agents-core": ["0.9.0"]},
}
at.cli_plugin_inventory = lambda harness: {}
at.shutil.which = lambda harness: f"/fake/{harness}"
commands = []
at._run = lambda command: commands.append(command) or True
empty_rc = at.cmd_update(argparse.Namespace(check=False, claude=False, codex=False))
assert empty_rc == 1
assert commands == []

# An explicitly requested unavailable harness fails without touching the other one.
at.installed_plugins = lambda: {
    "claude": {"agents-core": ["1.2.0"]}, "codex": {"agents-core": ["1.2.0"]},
}
at.shutil.which = lambda harness: "/fake/claude" if harness == "claude" else None
at.cli_plugin_inventory = lambda harness: {
    "agents-core": {"version": "1.2.0", "enabled": True}
}
commands = []
explicit_rc = at.cmd_update(argparse.Namespace(check=False, claude=False, codex=True))
assert explicit_rc == 1
assert commands == []
PYUPDATEFLOW
assert_eq "$?" "0" "update isolates harnesses, ignores stale caches, and preserves Claude commands"

# --- at doctor: routing-table drift -----------------------------------------
cp AGENTS.md "$WORKDIR/AGENTS.md.pre-drift"
DOCTOR_CURRENT="$(at doctor 2>&1)"
assert_stdout_contains "$DOCTOR_CURRENT" "routing table matches the plugin seed" \
  "at doctor confirms a freshly seeded routing table"
python3 - "$PROJECT/AGENTS.md" <<'PYDROP'
import sys, pathlib
p = pathlib.Path(sys.argv[1])
lines = p.read_text().splitlines(keepends=True)
seen = 0
out = []
for line in lines:
    if line.startswith("| Pausing or handing off"):
        seen += 1
        continue
    out.append(line)
assert seen == 1, f"expected one row to drop, dropped {seen}"
p.write_text("".join(out))
PYDROP
DOCTOR_DRIFT="$(at doctor 2>&1)"; DOCTOR_DRIFT_RC=$?
assert_eq "$DOCTOR_DRIFT_RC" "0" "routing drift is a warning, not a problem"
assert_stdout_contains "$DOCTOR_DRIFT" "routing table is 1 row(s) behind" \
  "at doctor counts the missing routing row"
assert_stdout_contains "$DOCTOR_DRIFT" "Pausing or handing off" \
  "at doctor names the missing routing row"
assert_stdout_contains "$DOCTOR_DRIFT" "setup-project" "the drift warning points at setup-project"
cp "$WORKDIR/AGENTS.md.pre-drift" AGENTS.md

# --- at doctor: a plugin cache behind the marketplace -----------------------
STALE_HOME="$WORKDIR/stale-home"; STALE_MKT="$WORKDIR/stale-mkt"
mkdir -p "$STALE_HOME/.claude/plugins/cache/agents-template/agents-core/"{1.9.0,1.14.0} \
  "$STALE_MKT/plugins/agents-core/.claude-plugin"
STALE_OUT="$(HOME="$STALE_HOME" at doctor --drift 2>&1)"; STALE_RC=$?
assert_eq "$STALE_OUT$STALE_RC" "0" "no known_marketplaces.json: --drift is silent and exits 0"
printf '{"agents-template":{"installLocation":"%s"}}\n' "$STALE_MKT" > "$STALE_HOME/.claude/plugins/known_marketplaces.json"
printf '{"version":"1.14.0"}\n' > "$STALE_MKT/plugins/agents-core/.claude-plugin/plugin.json"
assert_stdout_lacks "$(HOME="$STALE_HOME" at doctor --drift 2>&1)" "behind the marketplace" \
  "equal versions print nothing (1.14.0 is newer than 1.9.0, compared numerically)"
printf '{"version":"1.19.5"}\n' > "$STALE_MKT/plugins/agents-core/.claude-plugin/plugin.json"
STALE_OUT="$(HOME="$STALE_HOME" at doctor --drift 2>&1)"
assert_stdout_contains "$STALE_OUT" "claude cache 1.14.0 < 1.19.5); run \`at update\`" "--drift names both versions and at update"
assert_stdout_contains "$(HOME="$STALE_HOME" at doctor 2>&1)" "WARN  agents-template: installed plugins are behind" \
  "at doctor reports a stale cache as WARN"

# --- at doctor --drift: active install records behind the marketplace ------
# The marketplace is 1.19.5 here; `rm` the cache so only the records can warn.
rm -rf "$STALE_HOME/.claude/plugins/cache"
assert_stdout_lacks "$(HOME="$STALE_HOME" CLAUDE_CONFIG_DIR="$STALE_HOME/.claude" at doctor --drift 2>&1)" "install record" "missing installed_plugins.json: no record warning"
printf '{"version":2,"plugins":{"agents-core@agents-template":[{"scope":"user","version":"1.9.0"},{"scope":"project","projectPath":"%s","version":"1.2.0"},{"scope":"project","projectPath":"/elsewhere","version":"1.0.0"}]}}\n' "$(pwd -P)" > "$STALE_HOME/.claude/plugins/installed_plugins.json"
STALE_OUT="$(HOME="$STALE_HOME" CLAUDE_CONFIG_DIR="$STALE_HOME/.claude" at doctor --drift 2>&1)"
assert_stdout_contains "$STALE_OUT" "active user install record agents-core 1.9.0 < 1.19.5; run \`at update\`" "user record behind warns"
assert_stdout_contains "$STALE_OUT" "active project install record agents-core 1.2.0 < 1.19.5; run \`at update\`" "this checkout's project record behind warns"
assert_stdout_lacks "$STALE_OUT" "1.0.0" "a project record whose checkout is gone is ignored"
OTHER_CHECKOUT="$WORKDIR/other-checkout"; mkdir -p "$OTHER_CHECKOUT"
# A linked worktree loads plugins through its main checkout's record, so a record at its path is dead.
WT_MAIN="$WORKDIR/wt-main"; WT_LINK="$WORKDIR/wt-link"
git init -q "$WT_MAIN" && git -C "$WT_MAIN" -c user.name=t -c user.email=t@t commit -q --allow-empty -m init
git -C "$WT_MAIN" worktree add -q "$WT_LINK" -b wt-link
printf '{"version":2,"plugins":{"agents-core@agents-template":[{"scope":"project","projectPath":"%s","version":"1.3.0"},{"scope":"project","projectPath":"%s","version":"1.1.0"}]}}\n' "$OTHER_CHECKOUT" "$WT_LINK" > "$STALE_HOME/.claude/plugins/installed_plugins.json"
STALE_OUT="$(HOME="$STALE_HOME" CLAUDE_CONFIG_DIR="$STALE_HOME/.claude" at doctor --drift 2>&1)"
assert_stdout_contains "$STALE_OUT" "1 other project install record(s) < 1.19.5 ($OTHER_CHECKOUT agents-core 1.3.0); run \`at update\`" \
  "a stale project record of another live checkout warns"
assert_stdout_lacks "$STALE_OUT" "wt-link" "a record at a linked worktree does not warn"
# local scope, other plugins and a non-string path; a worktree record for the checkout we run in stays quiet
printf '{"version":2,"plugins":{"agents-core@agents-template":[{"scope":"user","version":"1.9.0"},{"scope":"project","projectPath":["x"],"version":"1.0.0"},{"scope":"local","projectPath":"%s","version":"1.3.0"}],"agents-tasks@agents-template":[{"scope":"user","version":"1.8.0"}]}}\n' "$OTHER_CHECKOUT" > "$STALE_HOME/.claude/plugins/installed_plugins.json"
STALE_OUT="$(HOME="$STALE_HOME" CLAUDE_CONFIG_DIR="$STALE_HOME/.claude" at doctor --drift 2>&1)"
assert_stdout_contains "$STALE_OUT" "active user install record agents-core 1.9.0, agents-tasks 1.8.0 < 1.19.5" "a stale record of another plugin is named"
assert_stdout_contains "$STALE_OUT" "($OTHER_CHECKOUT agents-core 1.3.0)" "a stale local-scope record warns"
printf '{"version":2,"plugins":{"agents-core@agents-template":[{"scope":"project","projectPath":"%s","version":"1.1.0"}]}}\n' "$WT_LINK" > "$STALE_HOME/.claude/plugins/installed_plugins.json"
STALE_OUT="$(cd "$WT_LINK" && HOME="$STALE_HOME" CLAUDE_CONFIG_DIR="$STALE_HOME/.claude" at doctor --drift 2>&1)"
assert_stdout_lacks "$STALE_OUT" "install record" "a worktree record stays quiet when drift runs inside that worktree"
# marketplace file is read from CLAUDE_CONFIG_DIR, not ~/.claude
ALT_CFG="$WORKDIR/alt-claude-cfg"; mkdir -p "$ALT_CFG/plugins"
cp "$STALE_HOME/.claude/plugins/known_marketplaces.json" "$ALT_CFG/plugins/"
printf '{"version":2,"plugins":{"agents-core@agents-template":[{"scope":"user","version":"1.9.0"}]}}\n' > "$ALT_CFG/plugins/installed_plugins.json"
mv "$STALE_HOME/.claude/plugins/known_marketplaces.json" "$STALE_HOME/.claude/plugins/known_marketplaces.json.off"
STALE_OUT="$(HOME="$STALE_HOME" CLAUDE_CONFIG_DIR="$ALT_CFG" at doctor --drift 2>&1)"
mv "$STALE_HOME/.claude/plugins/known_marketplaces.json.off" "$STALE_HOME/.claude/plugins/known_marketplaces.json"
assert_stdout_contains "$STALE_OUT" "active user install record agents-core 1.9.0 < 1.19.5" "drift reads known_marketplaces.json from CLAUDE_CONFIG_DIR"
# a --separate-git-dir main checkout has a .git file but is not a linked worktree
SEP_MAIN="$WORKDIR/sep-main"
git init -q --separate-git-dir "$WORKDIR/sep-gitdir" "$SEP_MAIN"
SEP_OUT="$(python3 - "$AT_PY" "$SEP_MAIN" "$WT_LINK" <<'PYSEP'
import importlib.util, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
print("sep", at.linked_worktree_main(Path(sys.argv[2])))
print("wt", at.linked_worktree_main(Path(sys.argv[3])))
PYSEP
)"
assert_stdout_contains "$SEP_OUT" "sep None" "a --separate-git-dir main checkout is not a linked worktree"
assert_stdout_lacks "$SEP_OUT" "wt None" "a linked worktree is detected"

# at update re-pins every Claude install record: user from HOME, each live project from its own path.
REPIN_BIN="$WORKDIR/repin-bin"; mkdir -p "$REPIN_BIN"
cat > "$REPIN_BIN/claude" <<'REPINCLI'
#!/bin/sh
printf '%s | %s\n' "$*" "$(pwd -P)" >> "$REPIN_LOG"
REPINCLI
chmod +x "$REPIN_BIN/claude"
printf '{"version":2,"plugins":{"agents-core@agents-template":[{"scope":"user","version":"1.9.0"},{"scope":"project","projectPath":"%s","version":"1.3.0"},{"scope":"project","projectPath":"/gone-checkout","version":"1.0.0"},{"scope":"project","projectPath":"%s","version":"1.1.0"}],"agents-tasks@agents-template":[],"agents-extras@agents-template":[{"scope":"local","projectPath":"%s","version":"1.0.0"},{"scope":"project","projectPath":7,"version":"1.0.0"}]}}\n' "$OTHER_CHECKOUT" "$WT_LINK" "$OTHER_CHECKOUT" > "$STALE_HOME/.claude/plugins/installed_plugins.json"
REPIN_LOG="$WORKDIR/repin.log"; : > "$REPIN_LOG"
REPIN_OUT="$(HOME="$STALE_HOME" CLAUDE_CONFIG_DIR="$STALE_HOME/.claude" REPIN_LOG="$REPIN_LOG" PATH="$REPIN_BIN:$PATH" python3 - "$AT_PY" <<'PYREPIN'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
print("failures", at._update_claude_records(["agents-core", "agents-tasks", "agents-extras"]))
PYREPIN
)"
REPIN_CALLS="$(cat "$REPIN_LOG")"
assert_stdout_contains "$REPIN_OUT" "failures 0" "re-pin reports no failures"
assert_stdout_contains "$REPIN_CALLS" "plugin update agents-core@agents-template --scope user | $(cd "$STALE_HOME" && pwd -P)" "user record updated from HOME"
assert_stdout_contains "$REPIN_CALLS" "plugin update agents-core@agents-template --scope project | $(cd "$OTHER_CHECKOUT" && pwd -P)" "live project record updated from its checkout"
assert_stdout_contains "$REPIN_CALLS" "plugin update agents-tasks@agents-template | " "a plugin with no record keeps the plain call"
assert_stdout_contains "$REPIN_CALLS" "plugin update agents-extras@agents-template --scope local | $(cd "$OTHER_CHECKOUT" && pwd -P)" "a local-scope record is updated with --scope local"
assert_stdout_lacks "$REPIN_CALLS" "gone-checkout" "a gone checkout runs nothing"
assert_stdout_contains "$REPIN_OUT" "whose checkout is gone: /gone-checkout" "a gone checkout is reported"
assert_stdout_lacks "$REPIN_CALLS" "wt-link" "a linked worktree runs nothing"
assert_stdout_contains "$REPIN_OUT" "at a linked worktree (its main checkout's record applies there): $WT_LINK" \
  "a linked worktree record is reported"

# --- shared rules: a managed block in the user-level instructions files -------
RULES_HOME="$WORKDIR/rules-home"; mkdir -p "$RULES_HOME/.claude"
printf 'My own line.\n' > "$RULES_HOME/.claude/CLAUDE.md"
RULES_OUT="$(HOME="$RULES_HOME" python3 - "$AT_PY" 2>&1 <<'PYRULES'
import importlib.util, json, pathlib, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
home = pathlib.Path.home()
claude, codex = home / ".claude/CLAUDE.md", home / ".codex/AGENTS.md"
assert at.install_user_rules("claude") == at.install_user_rules("codex") == 0
text = claude.read_text()
assert text.startswith("My own line.\n") and "Decide before you spawn" in text
assert "Decide before you spawn" in codex.read_text()
assert at.install_user_rules("claude") == 0 and claude.read_text() == text, "a second run changes nothing"
newer = home / ".claude/plugins/cache/agents-template/agents-core/999.0.0/seed"
newer.mkdir(parents=True)
(newer / "user-rules.md").write_text("Newer rules.\n")
claude.write_text(text + "After the block.\n")
assert at.install_user_rules("claude") == 0
text = claude.read_text()
assert "Newer rules." in text and "Decide before you spawn" not in text, "the newest installed version wins"
assert text.startswith("My own line.\n") and text.endswith("After the block.\n")
broken = text.replace(at.USER_RULES_END, "")
claude.write_text(broken)
assert at.install_user_rules("claude") == 1 and claude.read_text() == broken, "a broken block is left alone"
claude.write_text(text)
settings, name = home / ".claude/settings.json", "CLAUDE_CODE_SUBAGENT_MODEL"
assert json.loads(settings.read_text()) == {"env": {name: "sonnet"}}, "created when missing"
own = {"permissions": {"deny": ["Write(./.creds/**)"]}, "env": {"FOO": "1"}}
settings.write_text(json.dumps(own))
assert at.install_user_rules("claude") == 0
own["env"][name] = "sonnet"
assert json.loads(settings.read_text()) == own, "only the one key is added"
for kept, failures in (('{"env": {"%s": "haiku"}}' % name, 0), ("{broken", 1), ('{"env": []}', 1), ("[]", 1)):
    settings.write_text(kept)
    assert at.install_user_rules("claude") == failures and settings.read_text() == kept, kept
print("shared-rules-ok")
PYRULES
)"
assert_stdout_contains "$RULES_OUT" "shared-rules-ok" "shared rules are written, refreshed and kept apart from own text: $RULES_OUT"

# --- setup_notify: a detected notifier becomes the global notify command --------
NOTE_HOME="$WORKDIR/notify-home"; NOTE_BIN="$NOTE_HOME/bin"; mkdir -p "$NOTE_BIN"
cat > "$NOTE_BIN/moshi-hook" <<'MOSHI'
#!/bin/sh
[ "$1" = status ] && printf 'status:       %s\n' "${MOSHI_STATE:-paired}"
MOSHI
chmod +x "$NOTE_BIN/moshi-hook"
note_run() {
  env -u AGENTS_NOTIFY_CMD -u DISPLAY -u WAYLAND_DISPLAY HOME="$NOTE_HOME" GIT_CONFIG_GLOBAL="$NOTE_HOME/gitconfig" \
    GIT_CONFIG_NOSYSTEM=1 PATH="$NOTE_BIN:/usr/bin:/bin" "$@" python3 - "$AT_PY" <<'PYNOTE'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
at.setup_notify()
PYNOTE
}
: > "$NOTE_HOME/gitconfig"
NOTE_OUT="$(note_run 2>&1)"
assert_stdout_contains "$NOTE_OUT" "owner notifications: set" "a paired Moshi becomes the notify command"
assert_stdout_contains "$(GIT_CONFIG_GLOBAL="$NOTE_HOME/gitconfig" git config --global agents.notifyCommand)" \
  "$NOTE_BIN/moshi-hook notify --source agents-template --strict --title" "the Moshi command takes the title last"
assert_stdout_lacks "$(note_run 2>&1)" "owner notifications" "an existing global notify command is kept, silently"
: > "$NOTE_HOME/gitconfig"
NOTE_OUT="$(note_run MOSHI_STATE=unpaired 2>&1)"
assert_stdout_contains "$NOTE_OUT" "owner notifications: off, no notifier found" "an unpaired Moshi and no desktop: a hint, no config"
assert_eq "$(GIT_CONFIG_GLOBAL="$NOTE_HOME/gitconfig" git config --global agents.notifyCommand)" "" "nothing is set without a notifier"

# --- at notify on|off|status: owner notices are per chat, opt-in by default ------
CHAT_DIR="$WORKDIR/chat-guard"; CHAT_LOG="$WORKDIR/chat-notes"; : > "$CHAT_LOG"
CHAT_CMD="$WORKDIR/chat-note.sh"; printf '#!/bin/sh\nprintf "%%s\\n" "$1" >> "%s"\n' "$CHAT_LOG" > "$CHAT_CMD"; chmod +x "$CHAT_CMD"
chat() { env -u AGENTS_NOTIFY_CHATS -u CODEX_SESSION_ID AGENTS_RUN_GUARD_DIR="$CHAT_DIR" AGENTS_NOTIFY_CMD="$CHAT_CMD" \
  GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 CLAUDE_CODE_SESSION_ID=chat-1 "$@"; }
chat python3 "$AT_PY" notify "a chat notice" --session chat-1 < /dev/null
assert_eq "$(cat "$CHAT_LOG")" "" "a chat that has not opted in sends nothing"
assert_stdout_contains "$(chat python3 "$AT_PY" notify status)" "owner notices in this chat: off" "status says off by default"
assert_stdout_contains "$(chat python3 "$AT_PY" notify on)" "owner notices in this chat: on" "on switches this chat"
chat python3 "$AT_PY" notify "after on" --session chat-1 < /dev/null
assert_eq "$(cat "$CHAT_LOG")" "after on" "an opted-in chat sends"
chat python3 "$AT_PY" notify "other chat" --session chat-2 < /dev/null
assert_eq "$(cat "$CHAT_LOG")" "after on" "another chat stays off"
chat python3 "$AT_PY" notify "no session" < /dev/null
assert_eq "$(tail -1 "$CHAT_LOG")" "no session" "a notice with no session (supervisor, manual test) is always sent"
assert_stdout_contains "$(chat python3 "$AT_PY" notify off)" "owner notices in this chat: off" "off switches this chat back"
: > "$CHAT_LOG"; chat python3 "$AT_PY" notify "after off" --session chat-1 < /dev/null
assert_eq "$(cat "$CHAT_LOG")" "" "a chat switched off sends nothing"
chat AGENTS_NOTIFY_CHATS=all python3 "$AT_PY" notify "all chats" --session chat-2 < /dev/null
assert_eq "$(cat "$CHAT_LOG")" "all chats" "notifyChats all: every chat sends"
assert_stdout_contains "$(chat AGENTS_NOTIFY_CMD= python3 "$AT_PY" notify on)" "no notify command is set" "on without a command says nothing is delivered"
chat python3 "$AT_PY" notify off >/dev/null
chat CLAUDE_CODE_SESSION_ID= python3 "$AT_PY" notify on >/dev/null 2>&1
assert_eq "$?" "3" "no session id: exit 3"

# --- at doctor: removed skill ids -------------------------------------------
printf '| Stress-test with the user | `agents-core:grill-me` |\n' >> AGENTS.md
DOCTOR_REMOVED="$(at doctor 2>&1)"; DOCTOR_REMOVED_RC=$?
assert_eq "$DOCTOR_REMOVED_RC" "0" "a removed skill id is a warning, not a problem"
assert_stdout_contains "$DOCTOR_REMOVED" "routes to a removed skill: agents-core:grill-me" \
  "at doctor names the removed skill id"
assert_stdout_contains "$DOCTOR_REMOVED" "Removed skill ids" "the warning points at adopting-updates"
cp "$WORKDIR/AGENTS.md.pre-drift" AGENTS.md
assert_stdout_contains "$(at doctor 2>&1)" "routing table matches the plugin seed" \
  "a seeded AGENTS.md names no removed skill"

# --- verify-task: the criteria-drift recipe sees a changed criterion --------
DRIFT_TASK="docs/tasks_manager/_todos/T-900-F_drift-fixture.md"
mkdir -p "$(dirname "$DRIFT_TASK")"
printf '### Acceptance criteria\n\n- [ ] returns 200 on success\n' > "$DRIFT_TASK"
git add "$DRIFT_TASK" && git -c user.name=t -c user.email=t@t commit -q -m "T-900 criteria v1"
printf '### Acceptance criteria\n\n- [ ] returns 201 on success\n' > "$DRIFT_TASK"
git add "$DRIFT_TASK" && git -c user.name=t -c user.email=t@t commit -q -m "T-900 criteria v2"
printf '### Acceptance criteria\n\n- [x] returns 201 on success\n' > "$DRIFT_TASK"
git add "$DRIFT_TASK" && git -c user.name=t -c user.email=t@t commit -q -m "T-900 ticked"
DRIFT="$(for c in $(git log --follow --format=%h -- "$DRIFT_TASK"); do
  echo "== $c $(git log -1 --format=%s "$c")"
  git show "$c" -- "$DRIFT_TASK" | grep -E '^[-+]- \[[ x]\] ' | sed -E 's/^[-+]- \[[ x]\] //' | sort | uniq -u
done)"
assert_stdout_contains "$DRIFT" "returns 200 on success" "the drift recipe shows the removed criterion"
assert_stdout_contains "$DRIFT" "returns 201 on success" "the drift recipe shows the added criterion"
assert_stdout_contains "$DRIFT" "T-900 criteria v2" "the drift recipe names the commit that changed it"
TICK_BLOCK="$(printf '%s\n' "$DRIFT" | sed -n '/T-900 ticked/,/^== /p' | grep -v '^== ')"
assert_eq "$TICK_BLOCK" "" "a tick-only commit prints no drift"
git rm -q "$DRIFT_TASK" && git -c user.name=t -c user.email=t@t commit -q -m "T-900 fixture removed"

# --- at peer: read-only second opinion from the other CLI --------------------
# Fake `claude` / `codex` binaries on a PATH that hides the real ones; CLAUDECODE is set per call,
# so the result does not depend on whether this suite itself runs inside Claude Code.
PEER_REPO="$WORKDIR/peer-repo"; PEER_BIN="$WORKDIR/peer-bin"; PEER_CALLS="$WORKDIR/peer-calls.txt"
mkdir -p "$PEER_REPO" "$PEER_BIN"
git -C "$PEER_REPO" init -q .
git -C "$PEER_REPO" -c user.name=t -c user.email=t@t commit -q --allow-empty -m base
for cli in claude codex; do
  cp "$REPO/scripts/tests/fixtures/fake-peer.py" "$PEER_BIN/$cli"; chmod +x "$PEER_BIN/$cli"
done
printf 'Stage: both. Review HEAD.\n' > "$WORKDIR/peer-brief.md"
PEER_PATH="$PEER_BIN:$REPO/plugins/agents-core/bin:/usr/bin:/bin"
peer() { # peer <CLAUDECODE value or ""> <scenario> <at peer args...>
  local marker="$1" scenario="$2"; shift 2
  ( cd "$PEER_REPO" && env -u CLAUDECODE -u AT_PEER_DEPTH ${marker:+CLAUDECODE=$marker} PATH="$PEER_PATH" \
      FAKE_PEER="$scenario" FAKE_PEER_CALLS="$PEER_CALLS" at peer "$@" 2>&1 )
}
PEER_OUT="$(peer 1 ok status)"; PEER_RC=$?
assert_eq "$PEER_RC" "3" "at peer status exits 3 before the checkout opts in"
assert_stdout_contains "$PEER_OUT" "not enabled for this checkout" "the reason says how to enable"
PEER_OUT="$(peer 1 ok run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/r.md")"; PEER_RC=$?
assert_eq "$PEER_RC" "3" "at peer run exits 3 when not enabled"
assert_missing "$PEER_CALLS" "no CLI is started when peer checks are off"
peer 1 ok enable gemini >/dev/null; assert_eq "$?" "2" "at peer enable rejects an unknown CLI"
PEER_OUT="$(peer 1 ok enable codex:gpt-test claude)"
assert_stdout_contains "$PEER_OUT" "sends the brief and the files the peer reads" "enable warns that code leaves to the provider"
assert_eq "$(git -C "$PEER_REPO" config --get agents.peers)" "codex:gpt-test claude" "enable writes local git config"
# agents.peerRequired is unset and a peer is listed: the default mode is warn
assert_eq "$(peer 1 ok status)" "peer: codex (model gpt-test, effort medium), warn" "from Claude Code the peer is codex; the policy fills the effort"
assert_eq "$(peer "" ok status --from codex)" "peer: claude (model sonnet, effort medium), warn" "from codex the peer is claude, on the policy's reviewer model"
peer "" ok run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/r.md" >/dev/null
assert_eq "$?" "2" "at peer run needs --from when the caller is unknown"

PEER_OUT="$(peer 1 ok run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/r.md")"; PEER_RC=$?
assert_eq "$PEER_RC" "0" "a peer review that FAILs the code still exits 0: $PEER_OUT"
assert_stdout_contains "$PEER_OUT" "peer codex (reviewer): FAIL, 2 finding(s), 1 critical -> $PEER_REPO/docs/tasks_manager/_runs/peer-out/r.md" \
  "the summary line counts each finding once"
assert_contains "$PEER_REPO/docs/tasks_manager/_runs/peer-out/r.md" "Peer: codex (model gpt-test, effort medium), role reviewer" "the saved reply names the peer and model"
assert_contains "$PEER_REPO/docs/tasks_manager/_runs/peer-out/r.md" "## Verdict: FAIL" "the saved reply holds the peer's text"
# read-only: everything readable and one scratch directory writable, so the checkout is not
assert_eq "$(grep -cE "^codex\|depth=1\|exec -C $PEER_REPO -c default_permissions=\"(at-review-[0-9a-f]+)\" -c permissions\.\1\.filesystem=\{\":root\"=\"read\",\"[^\"]*/at-scratch-[^\"/]*\"=\"write\"\} -c permissions\.\1\.network\.enabled=false " "$PEER_CALLS")" "1" "codex runs read-only, marked as a peer"
assert_stdout_lacks "$(cat "$PEER_CALLS")" "--dangerously-bypass-hook-trust" "codex respects persisted hook trust"
assert_contains "$PEER_CALLS" "-m gpt-test" "the model from agents.peers is passed on"
assert_stdout_lacks "$(cat "$PEER_CALLS")" "--cyber-access-program" "codex runs under no cyber program unless the model policy sets codex_cyber"
assert_contains "$PEER_CALLS" "|fenced" "the brief carries the read-only fence"

: > "$PEER_CALLS"
PEER_OUT="$(peer "" critic run --from codex --role plan-critic --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/c.md")"
assert_stdout_contains "$PEER_OUT" "peer claude (plan-critic): REVISE, 1 finding(s), 0 critical" "a plan verdict is reported as given"
assert_contains "$PEER_CALLS" "--tools Read,Glob,Grep --strict-mcp-config" "a Claude peer has only file inspection tools"

# The caller picks model and effort per call; agents.peers holds the defaults (<cli>:<model>:<effort>).
: > "$PEER_CALLS"
peer 1 ok run --model gpt-big --effort high --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/m.md" >/dev/null
assert_contains "$PEER_CALLS" '-m gpt-big -c model_reasoning_effort="high" -' "--model and --effort reach codex and outrank the setting"
assert_contains "$PEER_REPO/docs/tasks_manager/_runs/peer-out/m.md" "Peer: codex (model gpt-big, effort high)" "the saved reply records the model and effort used"
peer "" ok run --from codex --model opus --effort xhigh --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/m.md" >/dev/null
assert_contains "$PEER_CALLS" "--model opus --effort xhigh" "--model and --effort reach claude"
peer 1 ok enable codex::low claude:sonnet:medium >/dev/null
assert_eq "$(git -C "$PEER_REPO" config --get agents.peers)" "codex::low claude:sonnet:medium" "enable stores default model and effort per CLI"
peer 1 ok enable codex:gpt-x::low >/dev/null 2>&1; assert_eq "$?" "2" "enable refuses a fourth colon field"
assert_eq "$(git -C "$PEER_REPO" config --get agents.peers)" "codex::low claude:sonnet:medium" "and keeps the stored setting"
assert_eq "$(peer 1 ok status)" "peer: codex (model gpt-6.2-sol, effort low), warn" "without a model a codex reviewer runs on the policy's model"
: > "$PEER_CALLS"
peer "" ok run --from codex --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/m.md" >/dev/null
assert_contains "$PEER_CALLS" "--model sonnet --effort medium" "the stored defaults are used when the call names none"
peer 1 ok enable codex:gpt-test claude >/dev/null

: > "$PEER_CALLS"
PEER_OUT="$(peer 1 no-status run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/n.md")"
assert_eq "$(wc -l < "$PEER_CALLS" | tr -d ' ')" "2" "a reply without a status line is asked for once more"
assert_stdout_contains "$PEER_OUT" "FAIL, 2 finding(s)" "the reminded reply is the one reported"

PEER_OUT="$(peer 1 error run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/e.md")"; PEER_RC=$?
assert_eq "$PEER_RC" "3" "a CLI that exits non-zero is 'unavailable', not a failed review"
assert_stdout_contains "$PEER_OUT" "peer: unavailable (reviewer: codex exited 1: provider login required)" \
  "the reason is one line and carries the CLI's own error"
assert_missing "$PEER_REPO/docs/tasks_manager/_runs/peer-out/e.md" "no reply file is written for an unavailable peer"
peer 1 empty run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/e.md" >/dev/null
assert_eq "$?" "3" "an empty reply is 'unavailable'"
PEER_OUT="$(peer 1 hang run --timeout 1 --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/e.md")"; PEER_RC=$?
assert_eq "$PEER_RC" "3" "a peer that does not answer in time is 'unavailable'"
assert_stdout_contains "$PEER_OUT" "no reply within 1s" "the timeout is named"

: > "$PEER_CALLS"
PEER_OUT="$(cd "$PEER_REPO" && AT_PEER_DEPTH=1 CLAUDECODE=1 PATH="$PEER_PATH" FAKE_PEER_CALLS="$PEER_CALLS" \
  at peer run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/d.md" 2>&1)"; PEER_RC=$?
assert_eq "$PEER_RC" "3" "a peer session cannot start a peer of its own"
assert_eq "$(wc -l < "$PEER_CALLS" | tr -d ' ')" "0" "and starts no CLI"

# B1b: P-tag findings and the `## Findings: N (...)` header.
PEER_OUT="$(peer 1 ptags run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/p.md")"
assert_stdout_contains "$PEER_OUT" "peer codex (reviewer): FAIL, 2 finding(s), 1 critical -> " "P1/P2 tags are counted (P1 = critical)"
PEER_OUT="$(peer 1 mismatch run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/p.md")"
assert_stdout_contains "$PEER_OUT" "FAIL, 3 finding(s), 2 critical, count mismatch" "a header count that disagrees with the parse is reported, not 0"

# B3: only a clean PASS stamps the reviewed HEAD; a FAIL, other roles and failed runs do not.
PEER_HEAD="$(git -C "$PEER_REPO" rev-parse HEAD)"
assert_missing "$PEER_REPO/.git/agents/peer-reviewed/$PEER_HEAD" "a reviewer reply with a FAIL verdict does not stamp"
PEER_OUT="$(peer 1 ok run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/f.md")"
assert_stdout_contains "$PEER_OUT" "not a clean PASS, no review stamp; fix what stands and re-run with --rerun" "the FAIL names the next step"
peer 1 pass run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/ps.md" >/dev/null
assert_exists "$PEER_REPO/.git/agents/peer-reviewed/$PEER_HEAD" "a reviewer reply with a clean PASS stamps the reviewed HEAD"
rm -rf "$PEER_REPO/.git/agents"
peer "" critic run --from codex --role plan-critic --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/c.md" >/dev/null
assert_missing "$PEER_REPO/.git/agents/peer-reviewed/$PEER_HEAD" "a plan-critic run does not stamp"
peer 1 error run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/e.md" >/dev/null
assert_missing "$PEER_REPO/.git/agents/peer-reviewed/$PEER_HEAD" "an unavailable peer does not stamp"

# Stamp guards: no stamp for a reply without status/verdict, a count mismatch, or a HEAD that moved.
STAMPS="$PEER_REPO/.git/agents/peer-reviewed"
rm -rf "$PEER_REPO/.git/agents"
PEER_OUT="$(peer 1 bare run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/b.md")"; PEER_RC=$?
assert_eq "$PEER_RC" "0" "a bare reply still exits 0"
assert_missing "$STAMPS/$PEER_HEAD" "a reply without status line and verdict is not stamped"
PEER_OUT="$(peer 1 mismatch run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/b.md")"; PEER_RC=$?
assert_eq "$PEER_RC" "4" "a findings count mismatch exits 4"
assert_stdout_contains "$PEER_OUT" "count mismatch, no review stamp" "the mismatch is printed"
assert_missing "$STAMPS/$PEER_HEAD" "a count mismatch is not stamped"
PEER_OUT="$(peer 1 movehead run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/b.md")"; PEER_RC=$?
assert_eq "$PEER_RC" "0" "a review during which HEAD moved still exits 0"
assert_stdout_contains "$PEER_OUT" "HEAD changed during the review, no review stamp" "the moved HEAD is printed"
assert_missing "$STAMPS/$PEER_HEAD" "the reviewed sha is not stamped after HEAD moved"
assert_missing "$STAMPS/$(git -C "$PEER_REPO" rev-parse HEAD)" "the new HEAD is not stamped either"
PEER_HEAD="$(git -C "$PEER_REPO" rev-parse HEAD)"

# Patch stamp: a reviewer run also stamps the id of the branch diff against the protected branch.
PEER_BR="$(git -C "$PEER_REPO" symbolic-ref --short HEAD)"
git -C "$PEER_REPO" config agents.protectedBranches pb-base
git -C "$PEER_REPO" branch -q pb-base
echo code > "$PEER_REPO/p.txt"; git -C "$PEER_REPO" add p.txt
git -C "$PEER_REPO" -c user.name=t -c user.email=t@t commit -q -m patch
peer 1 pass run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/pp.md" >/dev/null
PEER_PID="$(git -C "$PEER_REPO" diff pb-base HEAD | git -C "$PEER_REPO" patch-id --verbatim | cut -d' ' -f1)"
assert_exists "$STAMPS/patch-$PEER_PID" "a reviewer run stamps the patch id of the branch diff"
git -C "$PEER_REPO" reset -q --hard HEAD~1; git -C "$PEER_REPO" branch -q -D pb-base
git -C "$PEER_REPO" config --unset agents.protectedBranches
rm -rf "$PEER_REPO/.git/agents"

# B1: --required stores agents.peerRequired; unavailable then prints BLOCKED (exit code unchanged).
assert_stdout_contains "$(peer 1 ok status)" "peer: codex (model gpt-test, effort medium)" "status without --required"
case "$(peer 1 ok status)" in *required*) fail "status prints required before --required is set";; *) pass;; esac
peer 1 ok enable codex:gpt-test claude --required >/dev/null
assert_eq "$(git -C "$PEER_REPO" config --get agents.peerRequired)" "true" "enable --required stores agents.peerRequired"
assert_stdout_contains "$(peer 1 ok status)" ", required" "status prints required"
PEER_OUT="$(peer 1 error run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/e.md")"; PEER_RC=$?
assert_eq "$PEER_RC" "3" "required mode keeps exit 3"
assert_stdout_contains "$PEER_OUT" "PARKED: peer review is required" "required mode parks the push when no peer answers"
assert_stdout_contains "$PEER_OUT" "Parked: peer review, retry after " "the park names the run-state line and the retry time"
assert_contains "$PEER_REPO/.git/agents/peer-parked.json" '"notified": "parked"' "the park is recorded in the checkout"
assert_stdout_lacks "$PEER_OUT" "ask the owner whether to keep waiting" "a fresh park does not ask the owner yet"
# The owner hears once when the park begins and once at 24 h; a saved reply ends the park.
PEER_NOTES="$WORKDIR/peer-notes.txt"; : > "$PEER_NOTES"
printf '#!/bin/sh\ncat >/dev/null\nfor a; do t=$a; done\necho "$t" >> %s\n' "$PEER_NOTES" > "$PEER_BIN/note"; chmod +x "$PEER_BIN/note"
rm "$PEER_REPO/.git/agents/peer-parked.json"
peer_err() { AGENTS_NOTIFY_CMD="$PEER_BIN/note" peer 1 error run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/e.md"; }
peer_err >/dev/null; peer_err >/dev/null
assert_eq "$(wc -l < "$PEER_NOTES" | tr -d ' ')" "1" "two failed tries of one park notify the owner once"
python3 - "$PEER_REPO/.git/agents/peer-parked.json" <<'PY'
import json, sys, time
data = json.load(open(sys.argv[1])); data["since"] = time.time() - 25 * 3600
json.dump(data, open(sys.argv[1], "w"))
PY
PEER_OUT="$(peer_err)"
assert_stdout_contains "$PEER_OUT" "ask the owner whether to keep waiting or to switch this checkout to warn" "after 24 h the park asks the owner"
peer_err >/dev/null
assert_eq "$(wc -l < "$PEER_NOTES" | tr -d ' ')" "2" "the 24 h mark notifies once more, and only once"
assert_contains "$PEER_NOTES" "peer review parked for 24 h" "the second notice names the 24 h mark"
peer 1 ok run --role plan-critic --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/pk.md" >/dev/null
assert_missing "$PEER_REPO/.git/agents/peer-parked.json" "a saved reply ends the park"
# The first timeout in a required gate asks for an immediate retry, silently; only a second one parks and notifies.
: > "$PEER_NOTES"
peer_hang() { AGENTS_NOTIFY_CMD="$PEER_BIN/note" peer 1 hang run --timeout 1 --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/e.md" "$@"; }
HANG_OUT="$(peer_hang --gate phase)"; PEER_RC=$?
assert_eq "$PEER_RC" "3" "a phase review that times out exits 3: it gates no push"
assert_stdout_lacks "$HANG_OUT" "PARKED" "a phase review never parks the push"
assert_missing "$PEER_REPO/.git/agents/peer-parked.json" "and leaves the gate's timeout count alone"
HANG_OUT="$(peer_hang)"; PEER_RC=$?
assert_eq "$PEER_RC" "7" "the first timeout in a required gate exits 7, not 3"
assert_stdout_contains "$HANG_OUT" "--timeout 2" "the first timeout says to retry now with twice the timeout"
assert_stdout_lacks "$HANG_OUT" "PARKED" "the first timeout does not park"
assert_eq "$(wc -l < "$PEER_NOTES" | tr -d ' ')" "0" "the first timeout sends no notice"
HANG_OUT="$(peer_hang)"; PEER_RC=$?
assert_eq "$PEER_RC" "3" "a second consecutive timeout parks"
assert_stdout_contains "$HANG_OUT" "PARKED: peer review is required" "the second timeout parks the push"
assert_stdout_lacks "$HANG_OUT" "ask the owner whether to keep waiting" "the park after a timeout starts its own 24 h clock"
assert_contains "$PEER_REPO/.git/agents/peer-parked.json" '"notified": "parked"' "the second timeout records the park"
assert_eq "$(wc -l < "$PEER_NOTES" | tr -d ' ')" "1" "the second timeout notifies the owner once"
rm -f "$PEER_REPO/.git/agents/peer-parked.json"
# at peer brief: the final peer brief is generated, with the range and the fixed lines.
git -C "$PEER_REPO" branch -q brief-base HEAD~1 2>/dev/null || git -C "$PEER_REPO" branch -q brief-base "$(git -C "$PEER_REPO" rev-list --max-parents=0 HEAD | tail -1)"
PEER_BRIEF="$PEER_REPO/.local/final-brief.md"
BRIEF_OUT="$(peer 1 ok brief --goal 'Add the export command' --base brief-base --criteria docs/task.md --out "$PEER_BRIEF")"; BRIEF_RC=$?
assert_eq "$BRIEF_RC" "0" "at peer brief writes the brief: $BRIEF_OUT"
assert_contains "$PEER_BRIEF" "Task description: Add the export command. Review the whole change once" "the brief holds the goal"
assert_contains "$PEER_BRIEF" "Diff: git diff $(git -C "$PEER_REPO" rev-parse brief-base)..$(git -C "$PEER_REPO" rev-parse HEAD)" "the brief names the full range"
assert_contains "$PEER_BRIEF" "Relevance: name every changed file or hunk that the goal and the acceptance criteria do not need" "the brief holds the fixed relevance line"
assert_contains "$PEER_BRIEF" "A [C] finding needs a reproducing input" "the brief asks for a reproducing input"
peer 1 ok brief --goal 'Again' --base brief-base --out "$PEER_BRIEF" >/dev/null; assert_eq "$?" "0" "a generated brief may be written again"
peer 1 ok brief --goal 'x' --base brief-base --out "$WORKDIR/peer-brief.md" >/dev/null 2>&1; assert_eq "$?" "2" "at peer brief refuses a path outside a run folder or .local/"
peer 1 ok brief --goal 'x' --base HEAD --out "$PEER_REPO/.local/b2.md" >/dev/null 2>&1; assert_eq "$?" "2" "at peer brief refuses an empty range"
git -C "$PEER_REPO" branch -q -D brief-base; rm -rf "$PEER_REPO/.local"
# Push gate budget: three saved replies. A dispatch that saves no reply uses no run; a fourth run exits 5.
peer_rev() { peer 1 ok run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/g.md" "$@"; }
peer 1 ok cap --report "$PEER_REPO/docs/tasks_manager/_runs/peer-out/pp.md" --followup T-9-F --early "no new reproduced [C]" >/dev/null 2>&1
assert_eq "$?" "5" "at peer cap --early refuses a gate with no saved reply"
assert_stdout_contains "$PEER_OUT" "peer: run 1 of 3 in this push gate" "the gate announces the run before the dispatch"
PEER_OUT="$(peer 1 mismatch run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/g.md" --rerun)"; PEER_RC=$?
assert_eq "$PEER_RC" "4" "a re-run with a count mismatch still exits 4"
assert_stdout_contains "$PEER_OUT" "peer: run 1 of 3 in this push gate" "a dispatch that saved no reply used no run"
PEER_OUT="$(peer_rev --rerun)"
assert_stdout_contains "$PEER_OUT" "peer: run 2 of 3 in this push gate" "a saved reply that exits 4 counts toward the gate"
assert_stdout_contains "$PEER_OUT" "(1 run(s) left in this push gate)" "a FAIL says how many runs are left"
PEER_CAP="$(peer 1 ok cap --report "$PEER_REPO/docs/tasks_manager/_runs/peer-out/g.md" --followup T-9-F)"; PEER_RC=$?
assert_eq "$PEER_RC" "5" "at peer cap refuses while the gate has a run left"
assert_stdout_contains "$PEER_CAP" "had 2 of 3 peer runs" "and says how many were used"
PEER_REPLY="$PEER_REPO/docs/tasks_manager/_runs/peer-out/g.md"
peer 1 ok cap --report "$PEER_REPLY" --followup T-9-F --early "looks fine" >/dev/null 2>&1; assert_eq "$?" "2" "at peer cap --early refuses a reason that is no owner ruling"
peer 1 ok cap --report "$PEER_REPLY" --followup T-9-F --early "Ruling: " >/dev/null 2>&1; assert_eq "$?" "2" "at peer cap --early refuses a ruling with no text"
PEER_CAP="$(peer 1 ok cap --report "$PEER_REPLY" --followup T-9-F --early "no new reproduced [C]")"; PEER_RC=$?
assert_eq "$PEER_RC" "0" "at peer cap --early stamps with a run left"
assert_stdout_contains "$PEER_CAP" "peer review: FAIL-AT-CAP early after 2 runs (no new reproduced [C]); open findings parked in T-9-F" "the early PR line names the reason"
assert_stdout_contains "$PEER_CAP" "- [C] src/a.py:3" "an early cap still prints every [C]"
EARLY_STAMP="$PEER_REPO/.git/agents/peer-reviewed/$(git -C "$PEER_REPO" rev-parse HEAD)"
if grep -q 'FAIL-AT-CAP follow-ups: T-9-F$' "$EARLY_STAMP"; then pass; else fail "the early stamp must end with the follow-up ids: $(cat "$EARLY_STAMP" 2>&1)"; fi
rm -f "$EARLY_STAMP"
PEER_OUT="$(peer_rev --rerun)"
assert_stdout_contains "$PEER_OUT" "peer: run 3 of 3 in this push gate" "re-run 3 is counted"
assert_stdout_contains "$PEER_OUT" "runs are spent, no review stamp. File each open finding as a follow-up task, then: at peer cap --report" \
  "a FAIL on the last run points at the follow-up path"
CALLS_BEFORE="$(wc -l < "$PEER_CALLS")"
PEER_OUT="$(peer_rev --rerun)"; PEER_RC=$?
assert_eq "$PEER_RC" "5" "a fourth run in one push gate exits 5"
assert_stdout_contains "$PEER_OUT" "at peer cap --report <last reply> --followup <ID>" "the cap names the next step"
assert_eq "$(wc -l < "$PEER_CALLS")" "$CALLS_BEFORE" "the capped run starts no peer CLI"
peer_rev >/dev/null; assert_eq "$?" "5" "omitting --rerun cannot reset the gate"
# FAIL-AT-CAP: the spent gate plus named follow-ups writes the stamp; the output lists the criticals for the PR.
CAP_HEAD="$(git -C "$PEER_REPO" rev-parse HEAD)"
assert_missing "$PEER_REPO/.git/agents/peer-reviewed/$CAP_HEAD" "three FAIL replies left no stamp"
peer 1 ok cap --report "$WORKDIR/peer-brief.md" --followup T-9-F >/dev/null 2>&1; assert_eq "$?" "2" "at peer cap refuses a file that is no saved reviewer reply"
peer 1 ok cap --report "$PEER_REPO/docs/tasks_manager/_runs/peer-out/g.md" --followup 'x y' >/dev/null 2>&1; assert_eq "$?" "2" "at peer cap refuses a follow-up that is no id"
PEER_CAP="$(peer 1 ok cap --report "$PEER_REPO/docs/tasks_manager/_runs/peer-out/g.md" --followup T-9-F T-10-F)"; PEER_RC=$?
assert_eq "$PEER_RC" "0" "at peer cap exits 0 once the gate's runs are spent"
assert_stdout_contains "$PEER_CAP" "peer review: FAIL-AT-CAP after 3 runs; open findings parked in T-9-F, T-10-F" "it prints the PR line"
assert_stdout_contains "$PEER_CAP" "- [C] src/a.py:3" "and the critical findings for the PR description"
assert_contains "$PEER_REPO/.git/agents/peer-reviewed/$CAP_HEAD" "FAIL-AT-CAP follow-ups: T-9-F, T-10-F" "the stamp names the follow-ups"
# A push of the reviewed branch keeps the budget; the reviewed commit on a protected branch starts a new one.
git -C "$PEER_REPO" update-ref "refs/remotes/origin/$(git -C "$PEER_REPO" symbolic-ref --short HEAD)" HEAD
git -C "$PEER_REPO" config agents.protectedBranches trunk
peer_rev --rerun >/dev/null; assert_eq "$?" "5" "a push of the reviewed branch does not reset the budget"
git -C "$PEER_REPO" update-ref refs/remotes/origin/trunk HEAD
assert_stdout_contains "$(peer_rev --rerun)" "peer: run 1 of 3 in this push gate" "the reviewed commit on a protected branch starts a new count"
git -C "$PEER_REPO" config --unset agents.protectedBranches
git -C "$PEER_REPO" update-ref -d refs/remotes/origin/trunk
peer 1 ok disable >/dev/null
peer 1 ok enable codex:gpt-test claude >/dev/null
assert_stdout_lacks "$(peer_rev --rerun)" "push gate" "a checkout that does not require the peer counts nothing"
peer 1 ok disable >/dev/null
assert_eq "$(git -C "$PEER_REPO" config --get agents.peerRequired || echo unset)" "unset" "disable clears agents.peerRequired"
peer 1 ok enable codex:gpt-test claude >/dev/null

# --role implementer: writable, gated by the run state (`implementer: <cli>`), not by agents.peers.
IMPL_DIR="$PEER_REPO/_runs/T-1"; IMPL_STATE="$IMPL_DIR/state.md"; IMPL_OUT="$PEER_REPO/docs/tasks_manager/_runs/peer-out/impl.md"
IMPL_BR="$(git -C "$PEER_REPO" branch --show-current)"; mkdir -p "$IMPL_DIR"
impl_state() { printf -- '---\ntask: T-1\n%s\n---\n# Run ledger\n' "$(printf '%s\n' "$@")" > "$IMPL_STATE"; }
printf -- '---\ntask: T-1\nruntime: claude\n---\n# Run ledger\n' > "$IMPL_STATE"
peer_impl() { local m="$1" sc="$2"; shift 2; peer "$m" "$sc" run --role implementer --brief "$WORKDIR/peer-brief.md" --out "$IMPL_OUT" "$@"; }
rm -f "$PEER_CALLS"
PEER_OUT="$(peer_impl 1 implement --phase 1)"; PEER_RC=$?
assert_eq "$PEER_RC" "2" "implementer needs --state"
PEER_OUT="$(peer_impl 1 implement --phase 1 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "2" "implementer refuses a run state without an implementer line"
assert_stdout_contains "$PEER_OUT" "only the owner's request for this run sets it" "the refusal says who sets the line"
printf -- '---\ntask: T-1\n---\n# Run ledger\nimplementer: codex\n' > "$IMPL_STATE"
PEER_OUT="$(peer_impl 1 implement --phase 1 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "2" "an implementer line outside the frontmatter does not count"
printf -- '---\ntask: T-1\nimplementer: codex\n# frontmatter never closed\n' > "$IMPL_STATE"
PEER_OUT="$(peer_impl 1 implement --phase 1 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "2" "an unclosed frontmatter does not count"
impl_state "implementer: claude" "branch: $IMPL_BR"
PEER_OUT="$(peer_impl 1 implement --phase 1 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "2" "implementer refuses the calling CLI"
impl_state "implementer: codex" "branch: $IMPL_BR"
PEER_OUT="$(peer_impl 1 implement --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "2" "implementer needs --phase"
impl_state "implementer: codex" "branch: unknown"
PEER_OUT="$(peer_impl 1 implement --phase 1 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "2" "implementer refuses branch: unknown"
assert_stdout_contains "$PEER_OUT" "is on branch \`$IMPL_BR\`, but the run state says branch: \`unknown\`" "the refusal names the branch seen"
impl_state "implementer: codex" "branch: other"
PEER_OUT="$(peer_impl 1 implement --phase 1 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "2" "implementer refuses a checkout on another branch"
assert_stdout_contains "$PEER_OUT" "fix: edit \`branch:\` in $IMPL_STATE" "the refusal names the fix"
assert_missing "$PEER_CALLS" "no CLI is started by a refused implementer run"
impl_state "implementer: codex" "branch: $IMPL_BR"
peer 1 ok disable >/dev/null
PEER_OUT="$(peer_impl 1 implement --phase 1 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "0" "implementer runs without agents.peers: $PEER_OUT"
assert_stdout_contains "$PEER_OUT" "peer codex (implementer): DONE -> $IMPL_OUT" "the implementer status is reported"
assert_contains "$IMPL_OUT" "role implementer" "the saved reply names the role"
assert_exists "$PEER_REPO/impl.txt" "the implementer edits the working tree"
assert_contains "$PEER_CALLS" "|implfenced" "the implementer brief carries the no-commit fence"
assert_contains "$PEER_CALLS" "|Code checkout: $(cd "$PEER_REPO" && pwd -P)" "the brief names the code checkout"
assert_contains "$PEER_CALLS" "-m gpt-6.1-terra" "a codex implementer defaults to the policy's implementer model"
rm -f "$PEER_REPO/impl.txt"; : > "$PEER_CALLS"
impl_state "implementer: claude" "branch: $IMPL_BR"
PEER_OUT="$(peer_impl "" implement --from codex --phase 2 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "0" "a codex session can dispatch a claude implementer: $PEER_OUT"
assert_contains "$PEER_CALLS" "--permission-mode acceptEdits" "a claude implementer may edit"
rm -f "$PEER_REPO/impl.txt"
impl_state "implementer: codex" "branch: $IMPL_BR"
IMPL_HEAD="$(git -C "$PEER_REPO" rev-parse HEAD)"
PEER_OUT="$(peer_impl 1 implcommit --phase 2 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "6" "an implementer that commits exits 6"
assert_stdout_contains "$PEER_OUT" "moved HEAD from $IMPL_HEAD" "the moved HEAD is named"
assert_exists "$IMPL_OUT" "the reply is still saved"
git -C "$PEER_REPO" reset -q --hard "$IMPL_HEAD"
# code_repo: the implementer runs in the code checkout on its branch, never in the hub.
IMPL_CODE="$WORKDIR/impl-code"; git init -q -b feat-x "$IMPL_CODE"
git -C "$IMPL_CODE" -c user.name=t -c user.email=t@t commit -q --allow-empty -m base
impl_state "implementer: codex" "code_repo: ../impl-code" "branch: $IMPL_BR"
PEER_OUT="$(peer_impl 1 implement --phase 3 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "2" "the hub's branch does not satisfy the code checkout"
assert_stdout_contains "$PEER_OUT" "code checkout $(cd "$IMPL_CODE" && pwd -P) is on branch \`feat-x\`" "the refusal names the code checkout"
impl_state "implementer: codex" "code_repo: ../impl-code" "branch: feat-x"
PEER_OUT="$(peer_impl 1 implement --phase 3 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "0" "a code_repo implementer runs: $PEER_OUT"
assert_exists "$IMPL_CODE/impl.txt" "the code_repo implementer edits the code checkout"
assert_missing "$PEER_REPO/impl.txt" "the code_repo implementer leaves the hub alone"
mkdir -p "$PEER_REPO/sub"; impl_state "implementer: codex" "code_repo: sub" "branch: $IMPL_BR"
PEER_OUT="$(peer_impl 1 implement --phase 3 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "2" "a subdirectory of another repo is not a code checkout"
assert_stdout_contains "$PEER_OUT" "is not a git repository" "the refusal says why"
impl_state "implementer: codex" "code_repo: ../impl-code" "branch: feat-x"
# A failed (timed-out) writable run is counted and exits 3.
PEER_OUT="$(peer_impl 1 hang --timeout 1 --phase 4 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "3" "a timed-out implementer is unavailable"
assert_contains "$IMPL_DIR/phase-4/implementer-runs" "FAILED" "a timed-out implementer run is counted"
# Fix-loop cap: three counted runs per phase (the first and two fix rounds); NEEDS_CONTEXT is not counted.
assert_eq "$(wc -l < "$IMPL_DIR/phase-3/implementer-runs" | tr -d ' ')" "1" "a DONE run is counted for its phase"
printf 'r\nr\n' > "$IMPL_DIR/phase-3/implementer-runs"
PEER_OUT="$(peer_impl 1 implneeds --phase 3 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "0" "a NEEDS_CONTEXT implementer run exits 0: $PEER_OUT"
assert_stdout_contains "$PEER_OUT" "peer codex (implementer): NEEDS_CONTEXT" "the NEEDS_CONTEXT status is reported"
assert_eq "$(wc -l < "$IMPL_DIR/phase-3/implementer-runs" | tr -d ' ')" "2" "a NEEDS_CONTEXT reply is not counted"
PEER_OUT="$(peer_impl 1 implement --phase 3 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$(wc -l < "$IMPL_DIR/phase-3/implementer-runs" | tr -d ' ')" "3" "a DONE reply is counted"
rm -f "$PEER_CALLS"
PEER_OUT="$(peer_impl 1 implement --phase 3 --state "$IMPL_STATE")"; PEER_RC=$?
assert_eq "$PEER_RC" "5" "a fourth counted implementer run is refused"
assert_stdout_contains "$PEER_OUT" "fix-loop cap reached: rule on the open findings (\`Ruling:\` lines), do not re-dispatch" "the cap says what to do"
assert_missing "$PEER_CALLS" "no CLI is started past the cap"
rm -rf "$PEER_REPO/_runs"
peer 1 ok enable codex:gpt-test claude >/dev/null

peer_doctor() { ( cd "$PEER_REPO" && PATH="$PEER_PATH" at doctor 2>&1 ); }
assert_stdout_contains "$(peer_doctor)" "peer check: codex is on PATH" "at doctor confirms a listed peer CLI"
rm "$PEER_BIN/codex"
PEER_DOCTOR="$(peer_doctor)"
if grep -qE '^WARN +peer check: agents\.peers lists codex, which is not on PATH' <<<"$PEER_DOCTOR"; then pass
else fail "at doctor warns about a listed peer CLI that is not installed: $PEER_DOCTOR"; fi
assert_stdout_contains "$(peer_doctor)" "peer check: claude is on PATH" "the other listed CLI is still reported ok"
PEER_OUT="$(peer 1 ok status)"; PEER_RC=$?
assert_eq "$PEER_RC" "3" "a listed CLI that is not installed is 'unavailable'"
assert_stdout_contains "$PEER_OUT" "codex is not on PATH" "the reason names the missing CLI"
peer 1 ok disable >/dev/null
assert_eq "$(git -C "$PEER_REPO" config --get agents.peers)" "" "disable removes the setting"
assert_stdout_lacks "$(peer_doctor)" "peer check" "at doctor says nothing about peers when the feature is off"
assert_eq "$(git -C "$PEER_REPO" status --porcelain -- . ':(exclude)docs/tasks_manager/_runs' | wc -l | tr -d ' ')" "0" "peer commands leave the working tree untouched"

# --- at dispatch: dispatch-first mode as a checkout default ------------------
DSP_REPO="$WORKDIR/dispatch-repo"; DSP_STATE="$WORKDIR/dispatch-state"
git init -q "$DSP_REPO"
dsp() { # dsp [session id] -- <at dispatch args...>: stdout+stderr
  local sid="$1"; shift 2
  (cd "$DSP_REPO" && env -u AGENTS_DISPATCH_DIR XDG_STATE_HOME="$DSP_STATE" CLAUDE_CODE_SESSION_ID="$sid" \
    GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 at dispatch "$@" 2>&1)
}
assert_eq "$(dsp "" -- status)" "dispatch-first: off (default)" "at dispatch status: off until the checkout opts in"
dsp "" -- frobnicate >/dev/null; assert_eq "$?" "2" "at dispatch rejects an unknown action"
DSP_OUT="$(dsp "" -- enable)"; assert_eq "$?" "0" "at dispatch enable exits 0: $DSP_OUT"
assert_eq "$(git -C "$DSP_REPO" config --local --get agents.dispatch)" "first" "enable writes local git config agents.dispatch=first"
assert_eq "$(dsp "" -- status)" "dispatch-first: on (this checkout, git config --local agents.dispatch first)" "status names the checkout as the source"
DSP_HOOK_OUT="$(jq -nc --arg c "$DSP_REPO" '{session_id:"s-dsp",cwd:$c}' | env -u AGENTS_SUPERVISOR -u AT_PEER_DEPTH -u CLAUDE_CODE_ENTRYPOINT \
  XDG_STATE_HOME="$DSP_STATE" AGENTS_RUN_GUARD_DIR="$DSP_STATE/guard" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 \
  bash "$REPO/plugins/agents-core/hooks/dispatch-mode.sh" session)"
assert_stdout_contains "$DSP_HOOK_OUT" "dispatch-first is on" "the session-start hook reads what enable wrote"
mkdir -p "$DSP_STATE/agents-template/dispatch"
printf 'off\n' > "$DSP_STATE/agents-template/dispatch/s-dsp"
assert_eq "$(dsp s-dsp -- status)" "dispatch-first: off (this session, typed \`dispatch off\`)" "a session's typed off wins over the checkout"
printf 'on\n' > "$DSP_STATE/agents-template/dispatch/s-dsp"; printf '4\n' > "$DSP_STATE/agents-template/dispatch/s-dsp.count"
DSP_OUT="$(dsp s-dsp -- status)"
assert_stdout_contains "$DSP_OUT" "dispatch-first: on (this session, typed \`dispatch on\`)" "a session's typed on is shown as the source"
assert_stdout_contains "$DSP_OUT" "dispatch-first: 4 direct work call(s) in this owner turn" "status shows the turn's direct-call count"
DSP_OUT="$(dsp "" -- disable)"; assert_eq "$?" "0" "at dispatch disable exits 0: $DSP_OUT"
assert_eq "$(git -C "$DSP_REPO" config --local --get agents.dispatch; echo "rc=$?")" "rc=1" "disable removes the setting"
dsp "" -- disable >/dev/null; assert_eq "$?" "0" "disable twice is not an error"
assert_eq "$(dsp "" -- status)" "dispatch-first: off (default)" "status is off again after disable"

# --- at addon: optional tools a repo switches on for itself -------------------
# Only files are written; `npx` and `codex` are empty stand-ins on a PATH that hides the real ones.
ADDON_REPO="$WORKDIR/addon-repo"; ADDON_BIN="$WORKDIR/addon-bin"
mkdir -p "$ADDON_REPO" "$ADDON_BIN"
git -C "$ADDON_REPO" init -q .
printf '#!/bin/sh\nexit 0\n' > "$ADDON_BIN/npx"; chmod +x "$ADDON_BIN/npx"
ADDON_PATH="$ADDON_BIN:$REPO/plugins/agents-core/bin:/usr/bin:/bin"
addon() { ( cd "$ADDON_REPO" && PATH="$ADDON_PATH" at addon "$@" 2>&1 ); }
addon_doctor() { ( cd "$ADDON_REPO" && PATH="$ADDON_PATH" at doctor 2>&1 ); }
mcp_args() { python3 -c "import json,sys;print(' '.join(json.load(open('$ADDON_REPO/.mcp.json'))['mcpServers'][sys.argv[1]]['args']))" "$1"; }

assert_stdout_contains "$(addon status)" "no add-on is enabled" "at addon status says so when nothing is enabled"
assert_stdout_lacks "$(addon_doctor)" "addon " "at doctor says nothing about add-ons when none is enabled"
addon enable figma >/dev/null; assert_eq "$?" "2" "at addon enable rejects an unknown add-on"
assert_missing "$ADDON_REPO/.mcp.json" "a rejected add-on writes nothing"

ADDON_OUT="$(addon enable browser)"; ADDON_RC=$?
assert_eq "$ADDON_RC" "0" "at addon enable browser succeeds: $ADDON_OUT"
case "$(mcp_args chrome-devtools)" in
  "-y chrome-devtools-mcp@"*" --no-usage-statistics --no-performance-crux --headless") pass ;;
  *) fail "the browser server is pinned and has its statistics off (got '$(mcp_args chrome-devtools)')" ;;
esac
assert_contains "$ADDON_REPO/.claude/settings.json" '"agents-extras@agents-template": true' "enable switches on the UI skills plugin"
assert_stdout_contains "$ADDON_OUT" "codex is not on PATH; Codex registration skipped" "without codex the Codex step is skipped and said"
assert_missing "$ADDON_REPO/.codex/config.toml" "and no Codex config is written"
assert_stdout_contains "$(addon_doctor)" "addon browser: enabled" "at doctor reports an enabled add-on"
assert_stdout_contains "$(addon list)" "browser  enabled " "at addon list marks it enabled"
assert_stdout_contains "$(addon list)" "shadcn   disabled" "and the other one disabled"
ADDON_BEFORE="$(cat "$ADDON_REPO/.mcp.json" "$ADDON_REPO/.claude/settings.json")"
assert_stdout_contains "$(addon enable browser)" "browser: .mcp.json kept" "a second enable changes nothing"
assert_eq "$(cat "$ADDON_REPO/.mcp.json" "$ADDON_REPO/.claude/settings.json")" "$ADDON_BEFORE" "and leaves both files byte-identical"

# With Codex installed the same server goes into the checkout's git-ignored Codex config.
printf '#!/bin/sh\nexit 0\n' > "$ADDON_BIN/codex"; chmod +x "$ADDON_BIN/codex"
ADDON_DOCTOR="$(addon_doctor)"  # captured first: `grep -q` on a pipe trips pipefail
if grep -qE '^WARN +addon browser: enabled, but not registered for Codex in this checkout; run: at addon enable browser' <<<"$ADDON_DOCTOR"; then pass
else fail "at doctor tells a Codex user to register an add-on the repo enabled: $ADDON_DOCTOR"; fi
printf '[features]\nfoo = true\n' > "$ADDON_REPO/.codex-own"; mkdir -p "$ADDON_REPO/.codex"; mv "$ADDON_REPO/.codex-own" "$ADDON_REPO/.codex/config.toml"
assert_stdout_contains "$(addon enable browser)" ".codex/config.toml is not git-ignored here" "an unignored Codex config is flagged"
assert_contains "$ADDON_REPO/.codex/config.toml" "[mcp_servers.chrome-devtools]" "enable registers the server for Codex"
printf '.codex/*\n' > "$ADDON_REPO/.gitignore"
assert_stdout_lacks "$(addon enable browser)" "not git-ignored" "and not flagged once the repo ignores it"
assert_contains "$ADDON_REPO/.codex/config.toml" "foo = true" "and keeps what the Codex config already held"
assert_eq "$(python3 -c "import tomllib;d=tomllib.load(open('$ADDON_REPO/.codex/config.toml','rb'));print(d['mcp_servers']['chrome-devtools']['command'], d['features']['foo'])")" \
  "npx True" "the Codex config is still valid TOML"
addon enable browser >/dev/null
assert_eq "$(grep -c 'mcp_servers.chrome-devtools' "$ADDON_REPO/.codex/config.toml")" "1" "a repeated enable does not duplicate the Codex block"
ADDON_DOCTOR="$(addon_doctor)"
if grep -qE '^OK +addon browser: enabled$' <<<"$ADDON_DOCTOR"; then pass
else fail "at doctor is satisfied once Codex is registered: $ADDON_DOCTOR"; fi

ADDON_OUT="$(addon enable shadcn)"
assert_stdout_contains "$ADDON_OUT" "shadcn needs components.json" "shadcn warns when the repo has no components.json"
assert_stdout_contains "$(addon status)" "addon shadcn: enabled, but the repo has no components.json" "and status keeps saying so"
: > "$ADDON_REPO/components.json"
assert_stdout_contains "$(addon status)" "OK   addon shadcn: enabled" "with components.json shadcn is fine"

# An older pin of ours is moved to the current one; a server someone else defined is never touched.
python3 - "$ADDON_REPO/.mcp.json" <<'PY'
import json, sys
data = json.load(open(sys.argv[1]))
data["mcpServers"]["shadcn"]["args"][1] = "shadcn@0.0.1"
data["mcpServers"]["other"] = {"command": "other-server"}
json.dump(data, open(sys.argv[1], "w"))
PY
assert_stdout_contains "$(addon enable shadcn)" "shadcn: .mcp.json updated to shadcn@" "an older pin is updated"
addon disable shadcn browser >/dev/null
assert_eq "$(python3 -c "import json;print(sorted(json.load(open('$ADDON_REPO/.mcp.json'))['mcpServers']))")" "['other']" \
  "disable removes our servers and keeps a foreign one"
assert_contains "$ADDON_REPO/.codex/config.toml" "foo = true" "disable keeps the rest of the Codex config"
assert_eq "$(grep -c 'mcp_servers' "$ADDON_REPO/.codex/config.toml")" "0" "and removes our Codex blocks"
python3 -c "import json;json.dump({'mcpServers': {'chrome-devtools': {'command': 'mine'}}}, open('$ADDON_REPO/.mcp.json','w'))"
ADDON_OUT="$(addon enable browser)"
assert_stdout_contains "$ADDON_OUT" "already defines a different \`chrome-devtools\` server" "a foreign server of the same name is reported"
assert_eq "$(python3 -c "import json;print(json.load(open('$ADDON_REPO/.mcp.json'))['mcpServers']['chrome-devtools']['command'])")" "mine" "and kept"
assert_stdout_contains "$(addon disable browser)" "was not written by at; kept" "disable does not remove it either"
rm "$ADDON_REPO/.mcp.json" "$ADDON_REPO/.codex/config.toml"
addon enable browser >/dev/null; addon disable browser >/dev/null
assert_missing "$ADDON_REPO/.mcp.json" "disabling the last add-on removes the .mcp.json at created"
assert_missing "$ADDON_REPO/.codex" "and the Codex config it created"
printf '{broken' > "$ADDON_REPO/.mcp.json"
ADDON_OUT="$(addon enable browser)"; ADDON_RC=$?
assert_eq "$ADDON_RC" "1" "an invalid .mcp.json stops enable"
assert_stdout_contains "$ADDON_OUT" "invalid JSON" "with a fix-by-hand message"
assert_eq "$(cat "$ADDON_REPO/.mcp.json")" "{broken" "and is left as it was"

# --- at version -------------------------------------------------------------
EXPECTED_VERSION="$(python3 -c "import json;print(json.load(open('$REPO/plugins/agents-core/.claude-plugin/plugin.json'))['version'])")"
assert_eq "$(at version 2>&1)" "$EXPECTED_VERSION" "at version prints the plugin version"
assert_eq "$(at seed-path 2>&1)" "$REPO/plugins/agents-core/seed/AGENTS.md" \
  "at seed-path prints the active agents-core seed"
if [[ "$EXPECTED_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then pass;
else fail "plugin version '$EXPECTED_VERSION' is not semver X.Y.Z"; fi

# --- usage errors -----------------------------------------------------------
at frobnicate >/dev/null 2>&1
assert_eq "$?" "2" "unknown subcommand exits 2"
MIGRATE_NOLEGACY="$(at migrate --yes 2>&1)"
MIGRATE_NOLEGACY_RC=$?
assert_eq "$MIGRATE_NOLEGACY_RC" "1" "at migrate refuses a repo with no legacy layout"
assert_stdout_contains "$MIGRATE_NOLEGACY" "at init" "the refusal points at at init"
at migrate --keep-tasks --no-tasks >/dev/null 2>&1
assert_eq "$?" "2" "at migrate rejects --keep-tasks with --no-tasks"

# --- at init without opt-in flags ------------------------------------------
PROJECT2="$WORKDIR/project2"
mkdir -p "$PROJECT2"
cd "$PROJECT2" || exit 1
git init -q .
git config user.email "test@example.com"
git config user.name "at test"
git commit -q --allow-empty -m init
cat > .gitattributes <<'LEGACY'
# BEGIN agents-template merge rules
AGENTS.md merge=template-keep-local
# END agents-template merge rules
LEGACY
at init >/dev/null 2>&1
assert_contains .gitattributes "# BEGIN agents-template merge rules" "a legacy merge-rules block is left for at migrate"
assert_contains .gitattributes "*.pdf binary" "the new managed block is appended alongside it"
assert_exists "$PROJECT2/AGENTS.md" "bare at init writes AGENTS.md"
assert_missing "$PROJECT2/docs/tasks_manager" "bare at init skips the tasks seed"
assert_missing "$PROJECT2/artifacts/README.md" "bare at init skips the artifacts seed"
BARE_TASKS="$(python3 -c 'import json;print("agents-tasks@agents-template" in json.load(open(".claude/settings.json"))["enabledPlugins"])')"
assert_eq "$BARE_TASKS" "False" "bare at init does not enable agents-tasks"

# --- broken managed files are a repair job, not a silent rewrite ---------------
PROJECT3="$WORKDIR/project3"
mkdir -p "$PROJECT3"
cd "$PROJECT3" || exit 1
git init -q .
git config user.email "test@example.com"
git config user.name "at test"
git commit -q --allow-empty -m init

printf 'node_modules/\n# BEGIN agents-template\nstale-body/\n' > .gitignore
BROKEN_BLOCK="$(at init 2>&1)"
BROKEN_BLOCK_RC=$?
assert_eq "$BROKEN_BLOCK_RC" "1" "at init refuses an unterminated managed block"
assert_stdout_contains "$BROKEN_BLOCK" "without a matching" "the error names the missing END marker"
assert_contains .gitignore "stale-body/" "at init leaves the broken file untouched"
printf 'node_modules/\n' > .gitignore

printf '{"permissions": {"deny": "nope"}}\n' > .claude/settings.json
BAD_DENY="$(at init 2>&1)"
BAD_DENY_RC=$?
assert_eq "$BAD_DENY_RC" "1" "at init refuses a non-list permissions.deny"
assert_stdout_contains "$BAD_DENY" 'permissions.deny` must be a list' "the error says how to fix it"

printf '{"enabledPlugins": []}\n' > .claude/settings.json
BAD_PLUGINS="$(at init 2>&1)"
BAD_PLUGINS_RC=$?
assert_eq "$BAD_PLUGINS_RC" "1" "at init refuses a non-object enabledPlugins"
assert_stdout_contains "$BAD_PLUGINS" 'enabledPlugins` must be a JSON object' "the error names the key"

# --- bootstrap: pure parts only (temp HOME, no real config touched) ---------
FAKEHOME="$WORKDIR/home"
mkdir -p "$FAKEHOME"

python3 - "$AT_PY" "$FAKEHOME" <<'PY'
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
at.write_resolver(pathlib.Path(sys.argv[2]))
PY
assert_exists "$FAKEHOME/.local/bin/at" "write_resolver writes ~/.local/bin/at"
if [[ -x "$FAKEHOME/.local/bin/at" ]]; then pass; else fail "resolver is executable"; fi

# newest cached version wins, numerically (1.10.0 > 1.9.0 > 1.2.0)
for v in 1.2.0 1.9.0 1.10.0; do
  d="$FAKEHOME/.claude/plugins/cache/agents-template/agents-core/$v/bin"
  mkdir -p "$d"
  printf '#!/usr/bin/env bash\necho "cache %s"\n' "$v" > "$d/at"
  chmod +x "$d/at"
done
RESOLVED="$(HOME="$FAKEHOME" AT_DEV_ROOT="" bash "$FAKEHOME/.local/bin/at" 2>&1)"
assert_eq "$RESOLVED" "cache 1.10.0" "resolver picks the newest cached version"

# A newer Codex cache wins across harnesses; Claude wins an exact-version tie.
CODEX_AT="$FAKEHOME/.codex/plugins/cache/agents-template/agents-core/1.11.0/bin"
mkdir -p "$CODEX_AT"
printf '#!/usr/bin/env bash\necho "codex cache 1.11.0"\n' > "$CODEX_AT/at"
chmod +x "$CODEX_AT/at"
RESOLVED_CODEX="$(HOME="$FAKEHOME" AT_DEV_ROOT="" bash "$FAKEHOME/.local/bin/at" 2>&1)"
assert_eq "$RESOLVED_CODEX" "codex cache 1.11.0" "resolver considers the versioned Codex cache"
CLAUDE_TIE="$FAKEHOME/.claude/plugins/cache/agents-template/agents-core/1.11.0/bin"
mkdir -p "$CLAUDE_TIE"
printf '#!/usr/bin/env bash\necho "claude cache 1.11.0"\n' > "$CLAUDE_TIE/at"
chmod +x "$CLAUDE_TIE/at"
RESOLVED_TIE="$(HOME="$FAKEHOME" AT_DEV_ROOT="" bash "$FAKEHOME/.local/bin/at" 2>&1)"
assert_eq "$RESOLVED_TIE" "claude cache 1.11.0" "resolver keeps Claude as the equal-version tie-breaker"

# stale global skill symlinks: only those pointing into a legacy template repo
LEGACY="$WORKDIR/legacy-repo"
mkdir -p "$LEGACY/_base" "$LEGACY/.claude/skills/old-skill" "$LEGACY/playbooks"
printf '# old\n' > "$LEGACY/.claude/skills/old-skill/SKILL.md"
LEGACY2="$WORKDIR/legacy-repo-2"
mkdir -p "$LEGACY2/playbooks" "$LEGACY2/skills/misc/legacy-wrapper"
printf '# old\n' > "$LEGACY2/skills/misc/legacy-wrapper/SKILL.md"
PLAIN="$WORKDIR/plain-repo"
mkdir -p "$PLAIN/skills/misc/keep-me"
printf '# keep\n' > "$PLAIN/skills/misc/keep-me/SKILL.md"
mkdir -p "$FAKEHOME/.claude/skills" "$FAKEHOME/.agents/skills" "$FAKEHOME/.codex/skills"
ln -sfn "$LEGACY/.claude/skills/old-skill" "$FAKEHOME/.claude/skills/old-skill"
ln -sfn "$LEGACY2/skills/misc/legacy-wrapper" "$FAKEHOME/.agents/skills/legacy-wrapper"
ln -sfn "$PLAIN/skills/misc/keep-me" "$FAKEHOME/.codex/skills/keep-me"
mkdir -p "$FAKEHOME/.claude/skills/hand-written"

# Dangling case: once a downstream repo has been `at migrate`d, its
# _base/playbooks/skills dirs are deleted -- so a leftover global symlink
# into its old skill path no longer resolves into anything at all. It must
# still be flagged as stale even though _is_legacy_template_repo() can no
# longer find a _base/playbooks ancestor (there's nothing left to find).
# This exact shape was reproduced live on this machine: after
# ~/repos/project_technical_writing was migrated, 26 symlinks in
# ~/.claude/skills and 26 in ~/.codex/skills pointed into its now-deleted
# .claude/skills/<name> paths, and `at bootstrap --clean-global-skills`
# silently reported "no stale global skill symlinks found".
ln -sfn "$WORKDIR/does-not-exist-anymore/.claude/skills/old-skill" "$FAKEHOME/.claude/skills/dangling-example"

CANDIDATES="$(python3 - "$AT_PY" "$FAKEHOME" <<'PY'
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
for link in at.stale_skill_symlinks(pathlib.Path(sys.argv[2])):
    print(link)
PY
)"
assert_stdout_contains "$CANDIDATES" "$FAKEHOME/.claude/skills/old-skill" "symlink into a legacy .claude/skills tree is a candidate"
assert_stdout_contains "$CANDIDATES" "$FAKEHOME/.agents/skills/legacy-wrapper" "symlink into a legacy skills/<bucket>/ tree is a candidate"
assert_stdout_contains "$CANDIDATES" "$FAKEHOME/.claude/skills/dangling-example" "a symlink whose target no longer exists at all (post-migrate) is a candidate"
assert_stdout_lacks "$CANDIDATES" "keep-me" "symlink into a non-template repo is not a candidate"
assert_stdout_lacks "$CANDIDATES" "hand-written" "a real directory is not a candidate"

# Same bug, exercised through the actual `at bootstrap --clean-global-skills`
# CLI path (not just the pure stale_skill_symlinks() function). `_run` shells
# out to the real `claude`/`codex` CLIs to add/install plugins -- stub it to
# a no-op so this stays hermetic (this file's own contract: "nothing touches
# the real machine config"), while still driving the real cmd_bootstrap()
# code, including the --yes removal path and the os.path.realpath() print
# line for a target that no longer exists.
BOOT_DRY="$(HOME="$FAKEHOME" python3 - "$AT_PY" "$FAKEHOME" "$REPO" <<'PY'
import argparse, importlib.util, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
at._run = lambda cmd: True  # never shell out to the real claude/codex CLIs
args = argparse.Namespace(local=sys.argv[3], claude=False, codex=False, tasks=False,
                           extras=False, personal=False, clean_global_skills=True, yes=False)
at.cmd_bootstrap(args)
PY
)"
assert_stdout_contains "$BOOT_DRY" "$FAKEHOME/.claude/skills/dangling-example" \
  "at bootstrap --clean-global-skills lists the dangling symlink"
assert_stdout_lacks "$BOOT_DRY" "no stale global skill symlinks found" \
  "at bootstrap --clean-global-skills does not claim a clean bill of health"

BOOT_YES="$(HOME="$FAKEHOME" python3 - "$AT_PY" "$FAKEHOME" "$REPO" <<'PY'
import argparse, importlib.util, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
at._run = lambda cmd: True
args = argparse.Namespace(local=sys.argv[3], claude=False, codex=False, tasks=False,
                           extras=False, personal=False, clean_global_skills=True, yes=True)
at.cmd_bootstrap(args)
PY
)"
CANDIDATE_COUNT="$(printf '%s\n' "$CANDIDATES" | grep -c .)"
assert_stdout_contains "$BOOT_YES" "removed $CANDIDATE_COUNT symlink(s)" \
  "at bootstrap --yes removes every stale candidate, including the dangling one"
assert_symlink_gone "$FAKEHOME/.claude/skills/dangling-example" "the dangling symlink is gone after --yes"

# bootstrap installs the caveman companion for exactly the harnesses it sets up
BOOT_CMDS="$(HOME="$FAKEHOME" python3 - "$AT_PY" "$FAKEHOME" "$REPO" <<'PY'
import argparse, importlib.util, sys
spec = importlib.util.spec_from_file_location("at", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)
at.claude_plugin_installed = lambda plugin_id: False
at.shutil.which = lambda name: f"/fake/{name}"
CODEX_CMD = "npx --yes skills@1 add JuliusBrussee/caveman --skill caveman -g -a codex -y"
def case(run=None, **flags):
    commands = []
    at._run = run or (lambda cmd: commands.append(" ".join(cmd)) or True)
    args = argparse.Namespace(local=sys.argv[3], tasks=False, extras=False, personal=False,
                              clean_global_skills=False, yes=False, **flags)
    rc = at.cmd_bootstrap(args)
    return rc, commands
rc, both = case(claude=False, codex=False)
assert rc == 0
assert "claude plugin marketplace add JuliusBrussee/caveman" in both
assert "claude plugin install caveman@caveman" in both
assert CODEX_CMD in both
assert both.index("claude plugin install caveman@caveman") > both.index("claude plugin install agents-core@agents-template")
rc, only_claude = case(claude=True, codex=False)
assert rc == 0 and "claude plugin install caveman@caveman" in only_claude
assert not any(cmd.startswith("npx") or cmd.startswith("codex") for cmd in only_claude)
rc, only_codex = case(claude=False, codex=True)
assert rc == 0 and CODEX_CMD in only_codex
assert not any(cmd.startswith("claude") for cmd in only_codex)
# a failing companion command does not fail bootstrap; a failing marketplace command still does
rc, _ = case(run=lambda cmd: "caveman" not in " ".join(cmd), claude=False, codex=False)
assert rc == 0, "companion failure must not fail bootstrap"
rc, _ = case(run=lambda cmd: "agents-core" not in " ".join(cmd), claude=True, codex=False)
assert rc == 1, "a failed agents-core install still fails bootstrap"
print("bootstrap-companions-ok")
PY
)"
assert_stdout_contains "$BOOT_CMDS" "bootstrap-companions-ok" \
  "at bootstrap installs the caveman companion per selected harness: $BOOT_CMDS"

# _leaked_untracked_paths: the last-resort safety check `at migrate --commit`
# runs right before it commits. Exercise the pure function directly with a
# synthetic staged list — this legitimately drives its die-branch logic
# (a genuinely leaked path) alongside the exclusion that stops it from
# false-positiving on migrate's own managed paths (see IMPORTANT 3 below).
LEAK_CHECK="$(python3 - "$(dirname "$AT_PY")/migrate.py" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("migrate", sys.argv[1])
at = importlib.util.module_from_spec(spec)
spec.loader.exec_module(at)

staged = ["CLAUDE.md", "wip.txt", "data/blob.bin", ".codex/agents/plan-critic.toml"]
own_paths = {"CLAUDE.md", ".codex/agents/plan-critic.toml"}
untracked_before = ["wip.txt", "data/", ".codex/"]
for path in at._leaked_untracked_paths(staged, own_paths, untracked_before):
    print(path)
PY
)"
assert_eq "$LEAK_CHECK" "$(printf 'data/blob.bin\nwip.txt')" \
  "_leaked_untracked_paths flags genuinely leaked paths and excludes migrate's own managed path"

# --- at migrate: real legacy downstreams (read-only clones) ------------------
# Sources are only ever `git clone`d; the originals are never touched. Each case
# is skipped with a SKIP line when its source is not present on this machine.
#
# All four downstreams have since been migrated for real, so their default
# branch no longer has the legacy `_base/`/`playbooks/` tree. Each call site
# below pins `clone_legacy` to a specific historical commit/branch that still
# has the pre-migration shape this test needs. Those pinned refs are matched
# to these specific *_SRC paths — if you override an AT_TEST_*_SRC env var to
# point at a different repo, you'll need a different pinned ref too.
LIGHT_SRC="${AT_TEST_LIGHT_SRC:-/home/vi/work/vitalii/repos/models_playground}"
HEAVY_SRC="${AT_TEST_HEAVY_SRC:-/home/vi/work/ratio1/projects/project_r1_redmesh}"
FOREIGN_SRC="${AT_TEST_FOREIGN_SRC:-/home/vi/work/ratio1/projects/project_r1_edge_node}"
WRITING_SRC="${AT_TEST_WRITING_SRC:-/home/vi/work/vitalii/repos/project_technical_writing}"
LEDGER_SCRIPT="$REPO/plugins/agents-tasks/skills/task-ledger/scripts/sync_todo_ledgers.py"

# Pinned refs, resolved to full 40-char SHAs. LIGHT_REF and HEAVY_REF were
# originally pinned to backup branch names -- those backup branches are
# local-only (never pushed) and could be silently deleted by a routine
# `git branch -D`, so the branch name is kept only as a comment and the
# pin itself is the commit it resolved to.
LIGHT_REF="9249ccecc2a671d3d1c4aa259c228d59c373823e"     # was branch backup/pre-plugin-migration-20260819-134111
HEAVY_REF="c32011c672c4f7599d6fe08ec8a1a326ec62c6ab"     # was branch backup/pre-plugin-migration-20260818-230258
FOREIGN_REF="a3462ddab7bb58aa071bcdb077a6cb34f81e0ad0"
WRITING_REF="82039a9044f8e9e80604884425aa5310f701cef6"

clone_legacy() { # clone_legacy <src> <dst> [<ref>]
  GIT_LFS_SKIP_SMUDGE=1 git clone -q "$1" "$2" || return 1
  # Set up identity/remote/merge-driver before the optional checkout below,
  # so a failed pin (fatal, see below) never leaves behind a half-configured
  # clone that a later step could pick up and run against with the real
  # developer's global git identity instead of test@example.com.
  git -C "$2" config user.email "test@example.com"
  git -C "$2" config user.name "at test"
  # a clone has no `template` remote of its own; the real downstreams do
  git -C "$2" remote add template git@github.com:toderian/project_template.git
  git -C "$2" config merge.template-keep-local.driver "true"
  if [[ -n "${3:-}" ]]; then
    # `at migrate` refuses to run unless the current branch is a default
    # branch (master/main) — a plain `checkout <ref>` would either switch
    # onto a differently-named branch or leave a detached HEAD (branch name
    # "HEAD"), and either way migrate would abort on the branch precondition
    # before ever reaching the legacy-tree logic this test wants to exercise.
    # Reset the clone's own default branch (whatever `git clone` checked
    # out, matching the source's HEAD) to point at the pinned ref instead,
    # so the working tree ends up on the historical content while still
    # sitting on a branch migrate accepts.
    default_branch="$(git -C "$2" symbolic-ref --short HEAD)" || return 1
    # A plain `checkout <ref>` also DWIMs an unqualified branch name (with
    # no matching local branch) onto the matching `origin/<ref>` remote-
    # tracking branch; `checkout -B <name> <start-point>` does not apply
    # that same DWIM to its start-point, so resolve it explicitly — first
    # as given (a raw SHA already resolves), falling back to `origin/<ref>`
    # (a bare branch name, which `git clone` only fetched as a remote-
    # tracking branch, not a local one).
    start_point="$(git -C "$2" rev-parse -q --verify "$3^{commit}" 2>/dev/null \
      || git -C "$2" rev-parse -q --verify "origin/$3^{commit}" 2>/dev/null)" || {
      echo "FATAL: pinned ref '$3' not found in $1 — the fixture is stale, update the pin in test-at.sh" >&2
      return 1
    }
    GIT_LFS_SKIP_SMUDGE=1 git -C "$2" checkout -q -B "$default_branch" "$start_point" || {
      echo "FATAL: pinned ref '$3' not found in $1 — the fixture is stale, update the pin in test-at.sh" >&2
      return 1
    }
  fi
}

# --- light downstream (no task ledger) --------------------------------------
LIGHT="$WORKDIR/light"
if [[ -d "$LIGHT_SRC/.git" ]] && clone_legacy "$LIGHT_SRC" "$LIGHT" "$LIGHT_REF"; then
  cd "$LIGHT" || exit 1

  DRY_OUT="$(at migrate 2>&1)"; DRY_RC=$?
  assert_eq "$DRY_RC" "0" "at migrate is a dry run by default: $DRY_OUT"
  assert_stdout_contains "$DRY_OUT" "dry run" "the default run says nothing changed"
  assert_stdout_contains "$DRY_OUT" "_base/" "the plan names the legacy trees it would remove"
  assert_eq "$(git status --porcelain | wc -l | tr -d ' ')" "0" "a dry run leaves the tree clean"
  assert_exists "$LIGHT/_base" "a dry run keeps _base/"
  assert_eq "$(git branch --list 'backup/pre-plugin-migration-*' | wc -l | tr -d ' ')" "0" \
    "a dry run creates no backup branch"
  assert_eq "$(git remote | grep -c '^template$')" "1" "a dry run keeps the template remote"
  assert_eq "$(git config --get merge.template-keep-local.driver)" "true" \
    "a dry run keeps the template merge drivers"

  printf 'scratch\n' > dirty.txt
  DIRTY_OUT="$(at migrate --yes 2>&1)"; DIRTY_RC=$?
  assert_eq "$DIRTY_RC" "1" "at migrate refuses a dirty working tree"
  assert_stdout_contains "$DIRTY_OUT" "working tree" "the refusal names the dirty working tree"
  assert_exists "$LIGHT/_base" "the refused run changed nothing"
  rm dirty.txt

  # a downstream's own subagent, its own .agents/ entry, and a template CONTEXT.md stub
  mkdir -p .claude/agents .agents/plugins
  printf -- '---\nname: custom-role\ndescription: a local subagent\n---\n\nBody.\n' \
    > .claude/agents/custom-role.md
  printf '{"name": "local-marketplace"}\n' > .agents/plugins/marketplace.json
  printf '# Context\n\nSeeded from the template; replace with real domain terms.\n' > CONTEXT.md
  git remote add templates https://github.com/toderian/project_template.git
  git remote add upstream-tpl git@github.com:toderian/project_template.git
  git add -A >/dev/null 2>&1
  git commit -qm "local additions"

  MIG_OUT="$(at migrate --yes --commit 2>&1)"; MIG_RC=$?
  assert_eq "$MIG_RC" "0" "at migrate --yes --commit exits 0 on a light downstream: $MIG_OUT"
  for p in _base playbooks skills .claude/hooks .claude/skills .claude-plugin \
           .agents/skills .agents/skill-library.json .agents/skills.enabled.json \
           .claude/agents/implementer.md; do
    assert_missing "$LIGHT/$p" "migrate removes $p"
  done
  assert_eq "$(git remote | grep -c '^template$')" "0" "migrate drops the template remote"
  assert_eq "$(git remote | grep -c '^templates$')" "0" "migrate drops a templates-named remote"
  assert_eq "$(git remote | grep -c '^upstream-tpl$')" "0" "migrate drops a remote by its template URL"
  assert_eq "$(git remote | grep -c '^origin$')" "1" "migrate keeps the project's own remote"
  assert_eq "$(git config --get merge.template-keep-local.driver)" "" \
    "migrate unsets the template merge drivers"
  assert_eq "$(grep -c 'template-keep' .gitattributes)" "0" "migrate strips the merge-driver rules"
  assert_contains .gitattributes "*.pdf binary" "migrate applies the managed .gitattributes block"
  assert_contains .gitignore "# BEGIN agents-template" "migrate applies the managed .gitignore block"
  assert_eq "$(head -n 1 CLAUDE.md)" "@AGENTS.md" "migrate writes CLAUDE.md"
  LIGHT_LINES="$(wc -l < AGENTS.md | tr -d ' ')"
  if [[ "$LIGHT_LINES" -le 200 ]]; then pass; else fail "migrated AGENTS.md is $LIGHT_LINES lines (> 200)"; fi
  assert_eq "$(head -n 1 README.md)" "# light" "an all-template README is replaced by a project stub"
  assert_exists "$LIGHT/.no-commit/AGENTS.md.pre-migration" "migrate keeps the old AGENTS.md"
  assert_exists "$LIGHT/.no-commit/README.md.pre-migration" "migrate keeps the old README.md"
  assert_eq "$(git ls-files .no-commit | wc -l | tr -d ' ')" "0" "the pre-migration copies stay untracked"
  assert_exists "$LIGHT/docs/_plans/.gitkeep" "migrate seeds docs/_plans/"
  assert_exists "$LIGHT/.caveman.json" "migrate seeds the local .caveman.json"
  assert_eq "$(git ls-files .caveman.json | wc -l | tr -d ' ')" "0" \
    "migrate --commit never stages the local .caveman.json"
  assert_exists "$LIGHT/.claude/agents/custom-role.md" "migrate keeps a downstream's own subagent"
  assert_exists "$LIGHT/.agents/plugins/marketplace.json" "migrate keeps other .agents/ entries"
  assert_missing "$LIGHT/CONTEXT.md" "migrate removes a template CONTEXT.md stub"
  assert_eq "$(grep -c '.claude/hooks/' .claude/settings.json)" "0" \
    "migrate drops settings.json hooks that point at .claude/hooks/"
  LIGHT_PLUGINS="$(python3 -c 'import json;d=json.load(open(".claude/settings.json"))["enabledPlugins"];print(d.get("agents-core@agents-template"), "agents-tasks@agents-template" in d)')"
  assert_eq "$LIGHT_PLUGINS" "True False" "migrate enables agents-core only (no task ledger here)"
  if diff -q .codex/agents/implementer.toml "$REPO/plugins/agents-core/codex/agents/implementer.toml" >/dev/null; then
    pass
  else
    fail "migrate regenerates .codex/agents/*.toml from the plugin"
  fi
  assert_eq "$(git branch --list 'backup/pre-plugin-migration-*' | wc -l | tr -d ' ')" "1" \
    "migrate creates one backup branch"
  assert_eq "$(git status --porcelain | wc -l | tr -d ' ')" "0" "migrate --commit leaves a clean tree"
  assert_eq "$(git log -1 --format=%s)" "chore: migrate to agents-template plugins" \
    "migrate --commit uses the documented subject"
  assert_stdout_lacks "$(git log -1 --format=%B)" "Co-Authored-By" "the migration commit carries no agent trailer"
  at doctor >/dev/null 2>&1
  assert_eq "$?" "0" "at doctor exits 0 on the migrated light downstream"
else
  echo "SKIP: light downstream migration (no clone source, or pinned ref unavailable, at $LIGHT_SRC)"
fi

# --- at migrate --commit on a downstream that locally gitignores .claude/ ---
# A downstream's own `.gitignore` may ignore a path migrate itself manages
# (its own local convention, unrelated to the managed block) — `--commit`
# must still stage and commit that path; it is force-added on purpose.
GITIGNORED="$WORKDIR/light-gitignored-claude"
if [[ -d "$LIGHT_SRC/.git" ]] && clone_legacy "$LIGHT_SRC" "$GITIGNORED" "$LIGHT_REF"; then
  cd "$GITIGNORED" || exit 1
  printf '\n.claude/\n' >> .gitignore
  git add .gitignore
  git commit -qm "locally ignore .claude/ (simulates a downstream's own rule)"
  GI_OUT="$(at migrate --yes --commit 2>&1)"; GI_RC=$?
  assert_eq "$GI_RC" "0" \
    "migrate succeeds when the downstream's own .gitignore ignores .claude/: $GI_OUT"
  assert_stdout_contains "$(git show --name-only HEAD)" ".claude/settings.json" \
    "the migration commit includes .claude/settings.json even though it is locally gitignored
--- migrate output:
$GI_OUT
--- git show --stat HEAD:
$(git show --stat --format='%H %s' HEAD | head -20)
--- git status --porcelain:
$(git status --porcelain)"
else
  echo "SKIP: migrate with a locally gitignored .claude/ (no clone source, or pinned ref unavailable, at $LIGHT_SRC)"
fi

# --- at migrate --allow-untracked: untracked-only dirtiness -----------------
# Real targets carry untracked paths that must never be committed or removed
# (a multi-GB untracked attachments tree, a WIP task file mid-draft). `at
# migrate` must be usable there without stashing or committing them first.
UNTRACKED="$WORKDIR/light-untracked"
if [[ -d "$LIGHT_SRC/.git" ]] && clone_legacy "$LIGHT_SRC" "$UNTRACKED" "$LIGHT_REF"; then
  cd "$UNTRACKED" || exit 1

  printf 'scratch\n' > wip.txt
  mkdir -p data
  printf '\x00\x01' > data/blob.bin

  NOFLAG_OUT="$(at migrate --yes 2>&1)"; NOFLAG_RC=$?
  assert_eq "$NOFLAG_RC" "1" "untracked-only dirtiness still refuses without --allow-untracked"
  assert_stdout_contains "$NOFLAG_OUT" "working tree" \
    "the refusal without --allow-untracked names the dirty working tree"
  assert_exists "$UNTRACKED/_base" "the refused run changed nothing"
  assert_exists "$UNTRACKED/wip.txt" "the refused run left the untracked file alone"

  ALLOW_OUT="$(at migrate --allow-untracked --yes --commit 2>&1)"; ALLOW_RC=$?
  assert_eq "$ALLOW_RC" "0" \
    "--allow-untracked --yes --commit succeeds with untracked-only dirtiness: $ALLOW_OUT"
  assert_stdout_contains "$ALLOW_OUT" "2 untracked path(s)" \
    "migrate prints the count of untracked paths it is leaving alone"
  assert_exists "$UNTRACKED/wip.txt" "wip.txt is still on disk after migrate"
  assert_exists "$UNTRACKED/data/blob.bin" "data/blob.bin is still on disk after migrate"
  assert_eq "$(git ls-files wip.txt data | wc -l | tr -d ' ')" "0" \
    "wip.txt and data/ are still untracked after migrate"
  LEAKED_IN_COMMIT="$(git show --name-only HEAD | grep -cE '^(wip\.txt|data/)' || true)"
  assert_eq "$LEAKED_IN_COMMIT" "0" "the migration commit does not contain wip.txt or data/"
  UNTRACKED_STATUS="$(git status --porcelain)"
  assert_eq "$UNTRACKED_STATUS" "$(printf '?? data/\n?? wip.txt')" \
    "after migrate, git status --porcelain shows exactly the pre-existing untracked paths"
  assert_eq "$(git ls-files .no-commit | wc -l | tr -d ' ')" "0" \
    "the pre-migration copies stay untracked even with --allow-untracked"
  assert_contains .gitignore ".no-commit/" \
    "the managed .gitignore block still ignores .no-commit/ (pre-migration copies stay ignored)"
  assert_eq "$(git log -1 --format=%s)" "chore: migrate to agents-template plugins" \
    "the --allow-untracked migration still commits under the documented subject"
else
  echo "SKIP: at migrate --allow-untracked (no clone source, or pinned ref unavailable, at $LIGHT_SRC)"
fi

# a tracked modification alongside --allow-untracked still refuses (only
# untracked-only dirtiness is exempt from the clean-tree precondition)
TRACKEDDIRTY="$WORKDIR/light-tracked-dirty"
if [[ -d "$LIGHT_SRC/.git" ]] && clone_legacy "$LIGHT_SRC" "$TRACKEDDIRTY" "$LIGHT_REF"; then
  cd "$TRACKEDDIRTY" || exit 1

  printf '\nlocal edit\n' >> README.md
  TRACKED_OUT="$(at migrate --allow-untracked --yes 2>&1)"; TRACKED_RC=$?
  assert_eq "$TRACKED_RC" "1" \
    "a tracked modification still refuses even with --allow-untracked"
  assert_stdout_contains "$TRACKED_OUT" "working tree" \
    "the refusal with a tracked modification names the dirty working tree"
  assert_exists "$TRACKEDDIRTY/_base" "the refused run changed nothing"
else
  echo "SKIP: at migrate --allow-untracked tracked-dirty refusal (no clone source, or pinned ref unavailable, at $LIGHT_SRC)"
fi

# --- heavy downstream (task ledger, LFS, project rules) ---------------------
HEAVY="$WORKDIR/heavy"
if [[ -d "$HEAVY_SRC/.git" ]] && clone_legacy "$HEAVY_SRC" "$HEAVY" "$HEAVY_REF"; then
  cd "$HEAVY" || exit 1

  LFS_BEFORE="$(grep -c 'filter=lfs' .gitattributes)"
  TODOS_BEFORE="$(find docs/tasks_manager/_todos -type f | wc -l | tr -d ' ')"
  LEDGER_ERR_BEFORE="$(python3 "$LEDGER_SCRIPT" --check --root "$HEAVY" 2>&1 | grep -c 'ERROR' || true)"

  HEAVY_OUT="$(at migrate --yes --commit 2>&1)"; HEAVY_RC=$?
  assert_eq "$HEAVY_RC" "0" "at migrate --yes --commit exits 0 on a heavy downstream: $HEAVY_OUT"
  for p in _base playbooks skills .claude/hooks .claude/skills .claude-plugin \
           .agents/skills .agents/skill-library.json .agents/skills.enabled.json; do
    assert_missing "$HEAVY/$p" "heavy migrate removes $p"
  done
  assert_eq "$(git remote | grep -c '^template$')" "0" "heavy migrate drops the template remote"
  assert_eq "$(grep -c 'template-keep' .gitattributes)" "0" "heavy migrate strips the merge-driver rules"
  assert_eq "$(grep -c 'filter=lfs' .gitattributes)" "$LFS_BEFORE" \
    "heavy migrate keeps every project Git LFS rule"
  assert_eq "$(grep -c '.claude/hooks/' .claude/settings.json)" "0" \
    "heavy migrate drops settings.json hooks that point at .claude/hooks/"
  assert_contains AGENTS.md "docs/resources/CONTEXT.md" "heavy migrate preserves the project rules"
  assert_contains AGENTS.md "at ledger check" "a preserved rule is repointed at the at CLI"
  assert_eq "$(grep -c '_base/' AGENTS.md)" "0" "no preserved rule still points into _base/"
  HEAVY_LINES="$(wc -l < AGENTS.md | tr -d ' ')"
  if [[ "$HEAVY_LINES" -le 200 ]]; then pass; else fail "migrated AGENTS.md is $HEAVY_LINES lines (> 200)"; fi
  assert_exists "$HEAVY/.no-commit/AGENTS.md.pre-migration" "heavy migrate keeps the old AGENTS.md"
  assert_eq "$(find docs/tasks_manager/_todos -type f | wc -l | tr -d ' ')" "$TODOS_BEFORE" \
    "heavy migrate leaves the task ledger alone"
  HEAVY_PLUGINS="$(python3 -c 'import json;d=json.load(open(".claude/settings.json"))["enabledPlugins"];print(d.get("agents-core@agents-template"), d.get("agents-tasks@agents-template"))')"
  assert_eq "$HEAVY_PLUGINS" "True True" "heavy migrate enables agents-core and agents-tasks"
  assert_exists "$HEAVY/CONTEXT.md" "heavy migrate keeps a CONTEXT.md that is not the template stub"
  assert_exists "$HEAVY/.config/repos.project.md" "heavy migrate keeps the repo registry"
  assert_exists "$HEAVY/workbooks/README.md" "heavy migrate keeps the workbooks registry"
  assert_eq "$(git branch --list 'backup/pre-plugin-migration-*' | wc -l | tr -d ' ')" "1" \
    "heavy migrate creates one backup branch"
  assert_eq "$(git status --porcelain | wc -l | tr -d ' ')" "0" "heavy migrate --commit leaves a clean tree"
  LEDGER_ERR_AFTER="$(at ledger check 2>&1 | grep -c 'ERROR' || true)"
  assert_eq "$LEDGER_ERR_AFTER" "$LEDGER_ERR_BEFORE" "heavy migrate adds no ledger errors"
  at doctor >/dev/null 2>&1
  assert_eq "$?" "0" "at doctor exits 0 on the migrated heavy downstream"
else
  echo "SKIP: heavy downstream migration (no clone source, or pinned ref unavailable, at $HEAVY_SRC)"
fi

# --- downstream with foreign files under skills/ ----------------------------
FOREIGN="$WORKDIR/foreign"
if [[ -d "$FOREIGN_SRC/.git" ]] && clone_legacy "$FOREIGN_SRC" "$FOREIGN" "$FOREIGN_REF"; then
  cd "$FOREIGN" || exit 1

  FOREIGN_OUT="$(at migrate --yes 2>&1)"; FOREIGN_RC=$?
  assert_eq "$FOREIGN_RC" "1" "at migrate aborts on foreign files under skills/"
  assert_stdout_contains "$FOREIGN_OUT" "skills/watch.py" "the abort names the first foreign file"
  assert_stdout_contains "$FOREIGN_OUT" "skills/run_container_app.py" "the abort names the second foreign file"
  assert_exists "$FOREIGN/_base" "the aborted run changed nothing"
  assert_eq "$(git status --porcelain | wc -l | tr -d ' ')" "0" "the aborted run leaves the tree clean"
  assert_eq "$(git branch --list 'backup/pre-plugin-migration-*' | wc -l | tr -d ' ')" "0" \
    "the aborted run creates no backup branch"
else
  echo "SKIP: foreign-file migration abort (no clone source, or pinned ref unavailable, at $FOREIGN_SRC)"
fi

# --- at migrate: synthetic legacy repos --------------------------------------
SEED_AGENTS="$REPO/plugins/agents-core/seed/AGENTS.md"
SEED_H2="$(grep -c '^## ' "$SEED_AGENTS")"

make_legacy_repo() { # make_legacy_repo <dir>
  mkdir -p "$1/_base" "$1/playbooks"
  printf '# base contract\n' > "$1/_base/AGENTS.md"
  printf '# Playbooks\n' > "$1/playbooks/README.md"
  git -C "$1" init -q .
  git -C "$1" config user.email "test@example.com"
  git -C "$1" config user.name "at test"
}

# a legacy AGENTS.md with title-case headings (bootstrap_work's shape)
TITLECASE="$WORKDIR/legacy-titlecase"
make_legacy_repo "$TITLECASE"
cat > "$TITLECASE/AGENTS.md" <<'LEGACY'
# AGENTS.md

> Auto-loaded entrypoint for the agent operating contract. Both Claude Code and
> Codex load this file automatically at session start.
>
> Before acting, also read [`_base/AGENTS.md`](./_base/AGENTS.md).

## Project-Specific Overrides

### Repository Purpose

- Bootstrap rule: `workspace.yml` defines the workspace manifest.

## Per-Directory Overrides

For monorepos, place an `AGENTS.md` in any subdirectory to override the root contract.
LEGACY
git -C "$TITLECASE" add -A >/dev/null 2>&1
git -C "$TITLECASE" commit -qm init
cd "$TITLECASE" || exit 1
TITLE_OUT="$(at migrate --yes 2>&1)"; TITLE_RC=$?
assert_eq "$TITLE_RC" "0" "at migrate handles a title-case overrides heading: $TITLE_OUT"
assert_contains AGENTS.md "workspace.yml" "a project rule under a title-case heading survives"
assert_eq "$(grep -c 'Auto-loaded entrypoint' AGENTS.md)" "0" "the template preamble blockquote is dropped"
assert_eq "$(grep -ci 'per-directory overrides' AGENTS.md)" "0" "the per-directory section is dropped"
assert_contains AGENTS.md "### People and coordination" "the seed's later project slots survive"
assert_eq "$(grep -c '^## ' AGENTS.md)" "$SEED_H2" "no extra H2 is injected into the seed"
TITLE_LINES="$(wc -l < AGENTS.md | tr -d ' ')"
if [[ "$TITLE_LINES" -le 200 ]]; then pass; else fail "migrated AGENTS.md is $TITLE_LINES lines (> 200)"; fi

# a legacy AGENTS.md with no overrides heading at all
NOHEADING="$WORKDIR/legacy-noheading"
make_legacy_repo "$NOHEADING"
cat > "$NOHEADING/AGENTS.md" <<'LEGACY'
# AGENTS.md

> Auto-loaded entrypoint for the agent operating contract.

## House rules

- Never rewrite the published vault history.
LEGACY
git -C "$NOHEADING" add -A >/dev/null 2>&1
git -C "$NOHEADING" commit -qm init
cd "$NOHEADING" || exit 1
NOHEAD_OUT="$(at migrate --yes 2>&1)"; NOHEAD_RC=$?
assert_eq "$NOHEAD_RC" "0" "at migrate survives an AGENTS.md with no overrides heading: $NOHEAD_OUT"
assert_stdout_contains "$NOHEAD_OUT" "WARN" "migrate warns when it can not tell rules from boilerplate"
# `  WARN` (2 leading spaces) is migrate's own warning line; unindented `WARN`
# further down is unrelated output from the `at doctor` run migrate triggers.
assert_eq "$(printf '%s\n' "$NOHEAD_OUT" | grep -c '^  WARN')" "1" \
  "the migrate WARN line is printed exactly once, not once in the plan and again in the summary"
assert_stdout_contains "$NOHEAD_OUT" ".no-commit/AGENTS.md.pre-migration" \
  "the warning points at the saved copy to hand-merge"
assert_eq "$(grep -c 'published vault history' AGENTS.md)" "0" \
  "nothing is preserved when the overrides heading is missing"
if diff -q AGENTS.md "$SEED_AGENTS" >/dev/null; then pass; else fail "AGENTS.md is the untouched seed"; fi
assert_exists "$NOHEADING/.no-commit/AGENTS.md.pre-migration" "the old AGENTS.md is still saved"

# downstream-authored content inside playbooks/ aborts the migration
FOREIGNPB="$WORKDIR/legacy-foreign-playbook"
make_legacy_repo "$FOREIGNPB"
mkdir -p "$FOREIGNPB/playbooks/skills/personal/my-thing/scripts" \
         "$FOREIGNPB/playbooks/skills/engineering" "$FOREIGNPB/playbooks/conventions"
printf '# My Thing\n' > "$FOREIGNPB/playbooks/skills/personal/my-thing.md"
printf 'echo hi\n' > "$FOREIGNPB/playbooks/skills/personal/my-thing/scripts/run.sh"
printf '# tdd\n' > "$FOREIGNPB/playbooks/skills/engineering/tdd.md"
printf '# todo\n' > "$FOREIGNPB/playbooks/conventions/todo-convention.md"
git -C "$FOREIGNPB" add -A >/dev/null 2>&1
git -C "$FOREIGNPB" commit -qm init
cd "$FOREIGNPB" || exit 1
PB_OUT="$(at migrate --yes 2>&1)"; PB_RC=$?
assert_eq "$PB_RC" "1" "at migrate aborts on downstream-authored playbooks"
assert_stdout_contains "$PB_OUT" "playbooks/skills/personal/my-thing.md" "the abort names the foreign playbook"
assert_stdout_contains "$PB_OUT" "playbooks/skills/personal/my-thing/scripts/run.sh" \
  "the abort names the foreign playbook's sidecar"
assert_stdout_lacks "$PB_OUT" "playbooks/skills/engineering/tdd.md" "a template playbook is not flagged"
assert_stdout_lacks "$PB_OUT" "conventions/todo-convention.md" "a template convention is not flagged"
assert_exists "$FOREIGNPB/_base" "the aborted playbook run changed nothing"
assert_eq "$(git branch --list 'backup/pre-plugin-migration-*' | wc -l | tr -d ' ')" "0" \
  "the aborted playbook run creates no backup branch"

# an untracked file living inside a tree migrate deletes must refuse instead
# of being silently destroyed by `_remove()`/`shutil.rmtree`
UNTRACKEDINSIDE="$WORKDIR/legacy-untracked-inside-removal"
make_legacy_repo "$UNTRACKEDINSIDE"
mkdir -p "$UNTRACKEDINSIDE/.claude/hooks"
printf '#!/bin/bash\necho legacy\n' > "$UNTRACKEDINSIDE/.claude/hooks/legacy-hook.sh"
git -C "$UNTRACKEDINSIDE" add -A >/dev/null 2>&1
git -C "$UNTRACKEDINSIDE" commit -qm init
cd "$UNTRACKEDINSIDE" || exit 1
printf 'private notes\n' > _base/local-notes.md
printf '#!/bin/bash\necho mine\n' > .claude/hooks/my-own-hook.sh
GUARD_OUT="$(at migrate --allow-untracked --yes 2>&1)"; GUARD_RC=$?
assert_eq "$GUARD_RC" "1" \
  "migrate refuses when an untracked file lives inside a tree it deletes"
assert_stdout_contains "$GUARD_OUT" "_base/local-notes.md" \
  "the refusal names the untracked file under _base/"
assert_stdout_contains "$GUARD_OUT" ".claude/hooks/my-own-hook.sh" \
  "the refusal names the untracked file under .claude/hooks/"
assert_exists "$UNTRACKEDINSIDE/_base/local-notes.md" \
  "the untracked file under _base/ was not deleted"
assert_exists "$UNTRACKEDINSIDE/.claude/hooks/my-own-hook.sh" \
  "the untracked file under .claude/hooks/ was not deleted"
assert_exists "$UNTRACKEDINSIDE/_base" "the refused run left _base/ in place"
assert_eq "$(git branch --list 'backup/pre-plugin-migration-*' | wc -l | tr -d ' ')" "0" \
  "no backup branch is created when migrate refuses on an untracked file inside a removed tree"

# bidirectional containment: when a wholly-untracked ANCESTOR collapses to one
# entry (`?? .claude/`) that is a strict PARENT of a removal target
# (`.claude/hooks/`), the guard must still fire — checking only "untracked
# entry inside a removal" misses this shape (the removal is inside the
# untracked entry, not the other way around).
UNTRACKEDANCESTOR="$WORKDIR/legacy-untracked-ancestor"
make_legacy_repo "$UNTRACKEDANCESTOR"
git -C "$UNTRACKEDANCESTOR" add -A >/dev/null 2>&1
git -C "$UNTRACKEDANCESTOR" commit -qm init
cd "$UNTRACKEDANCESTOR" || exit 1
mkdir -p .claude/hooks
printf '#!/bin/bash\necho legacy\n' > .claude/hooks/legacy-hook.sh
printf '#!/bin/bash\necho mine\n' > .claude/hooks/my-own-hook.sh
if [[ "$(git status --porcelain)" == "?? .claude/" ]]; then
  pass
else
  fail ".claude/ collapses to one wholly-untracked entry (fixture assumption)"
fi
ANCESTOR_OUT="$(at migrate --allow-untracked --yes 2>&1)"; ANCESTOR_RC=$?
assert_eq "$ANCESTOR_RC" "1" \
  "migrate refuses when a wholly-untracked ancestor contains a removal target"
assert_stdout_contains "$ANCESTOR_OUT" ".claude/" \
  "the refusal names the untracked ancestor directory"
assert_exists "$UNTRACKEDANCESTOR/.claude/hooks/my-own-hook.sh" \
  "the untracked file under the collapsed ancestor was not deleted"
assert_exists "$UNTRACKEDANCESTOR/.claude/hooks/legacy-hook.sh" \
  "the template hook file under the collapsed ancestor was not deleted"
assert_eq "$(git branch --list 'backup/pre-plugin-migration-*' | wc -l | tr -d ' ')" "0" \
  "no backup branch is created when migrate refuses on a collapsed untracked ancestor"

# the .agents/ analogue: `?? .agents/` containing skill-library.json
UNTRACKEDAGENTS="$WORKDIR/legacy-untracked-agents-ancestor"
make_legacy_repo "$UNTRACKEDAGENTS"
git -C "$UNTRACKEDAGENTS" add -A >/dev/null 2>&1
git -C "$UNTRACKEDAGENTS" commit -qm init
cd "$UNTRACKEDAGENTS" || exit 1
mkdir -p .agents
printf '{"skills": []}\n' > .agents/skill-library.json
if [[ "$(git status --porcelain)" == "?? .agents/" ]]; then
  pass
else
  fail ".agents/ collapses to one wholly-untracked entry (fixture assumption)"
fi
AGENTSANCESTOR_OUT="$(at migrate --allow-untracked --yes 2>&1)"; AGENTSANCESTOR_RC=$?
assert_eq "$AGENTSANCESTOR_RC" "1" \
  "migrate refuses when a wholly-untracked .agents/ ancestor contains a removal target"
assert_stdout_contains "$AGENTSANCESTOR_OUT" ".agents/" \
  "the refusal names the untracked .agents/ ancestor directory"
assert_exists "$UNTRACKEDAGENTS/.agents/skill-library.json" \
  "skill-library.json under the collapsed ancestor was not deleted"

# a foreign untracked file sharing a not-yet-tracked .codex/ directory with
# the six .codex/agents/*.toml migrate itself seeds must not false-positive
# the leak check (IMPORTANT 3): migrate created those paths itself.
LEAKCODEX="$WORKDIR/legacy-leak-codex"
make_legacy_repo "$LEAKCODEX"
git -C "$LEAKCODEX" add -A >/dev/null 2>&1
git -C "$LEAKCODEX" commit -qm init
cd "$LEAKCODEX" || exit 1
mkdir -p .codex/agents
printf 'not a template file\n' > .codex/agents/README.txt
if [[ "$(git status --porcelain)" == "?? .codex/" ]]; then
  pass
else
  fail ".codex/ collapses to one untracked entry before migrate runs (fixture assumption)"
fi
LEAKCODEX_OUT="$(at migrate --allow-untracked --yes --commit 2>&1)"; LEAKCODEX_RC=$?
assert_eq "$LEAKCODEX_RC" "0" \
  "migrate succeeds when a foreign untracked file shares a collapsed dir with paths it seeds: $LEAKCODEX_OUT"
LEAKCODEX_COMMIT="$(git show --name-only HEAD)"
assert_stdout_contains "$LEAKCODEX_COMMIT" ".codex/agents/plan-critic.toml" \
  "the six generated .codex/agents/*.toml are in the commit"
assert_stdout_lacks "$LEAKCODEX_COMMIT" ".codex/agents/README.txt" \
  "the foreign untracked file is not in the commit"
assert_eq "$(git ls-files .codex/agents/README.txt | wc -l | tr -d ' ')" "0" \
  ".codex/agents/README.txt is still untracked after migrate"
assert_exists "$LEAKCODEX/.codex/agents/README.txt" \
  ".codex/agents/README.txt still exists on disk"

# an untracked WIP task file sharing a not-yet-tracked docs/tasks_manager/
# tree with the ledger files migrate seeds must survive untouched — proves
# the leak-check exclusion holds across a whole freshly-seeded tree, not
# just a single directory. The process exit code is not asserted here:
# `at doctor`'s embedded ledger check correctly flags the freshly-added,
# never-synced task as stale (run `at ledger sync`) — an orthogonal, correct
# signal unrelated to the leak check. "Succeeds" here means the migration
# commit happens and the leak check does not false-positive on its own
# seeded files.
LEAKWIP="$WORKDIR/legacy-leak-wip-task"
make_legacy_repo "$LEAKWIP"
git -C "$LEAKWIP" add -A >/dev/null 2>&1
git -C "$LEAKWIP" commit -qm init
cd "$LEAKWIP" || exit 1
mkdir -p docs/tasks_manager/_todos
printf '# scratch WIP notes, not a real task file\n' > docs/tasks_manager/_todos/WIP-999-F_wip.md
LEAKWIP_OUT="$(at migrate --allow-untracked --yes --commit 2>&1)"
assert_stdout_contains "$LEAKWIP_OUT" "committed" \
  "migrate commits despite an untracked WIP file sharing the freshly-seeded docs/tasks_manager/ tree"
assert_stdout_lacks "$LEAKWIP_OUT" "refusing to commit" \
  "the leak check does not false-positive on migrate's own freshly-seeded ledger files"
LEAKWIP_COMMIT="$(git show --name-only HEAD)"
assert_stdout_lacks "$LEAKWIP_COMMIT" "WIP-999-F_wip.md" \
  "the untracked WIP task file is not in the commit"
assert_eq "$(git ls-files docs/tasks_manager/_todos/WIP-999-F_wip.md | wc -l | tr -d ' ')" "0" \
  "the WIP task file is still untracked after migrate"
assert_exists "$LEAKWIP/docs/tasks_manager/_todos/WIP-999-F_wip.md" \
  "the WIP task file still exists on disk"

# adoption (overwrite category): an untracked, hand-edited .codex/agents/*.toml
# at a path migrate itself regenerates must be backed up before being
# overwritten, not silently discarded.
ADOPTOVERWRITE="$WORKDIR/legacy-adopt-overwrite"
make_legacy_repo "$ADOPTOVERWRITE"
git -C "$ADOPTOVERWRITE" add -A >/dev/null 2>&1
git -C "$ADOPTOVERWRITE" commit -qm init
cd "$ADOPTOVERWRITE" || exit 1
mkdir -p .codex/agents
printf 'hand edited content, not the plugin template\n' > .codex/agents/implementer.toml
DRY_ADOPT_OUT="$(at migrate --allow-untracked 2>&1)"
assert_eq "$(printf '%s\n' "$DRY_ADOPT_OUT" | grep -c '^  adopt    .codex/agents/implementer.toml')" "1" \
  "the dry-run plan prints the adopt line for the hand-edited toml exactly once"
ADOPT_OUT="$(at migrate --allow-untracked --yes --commit 2>&1)"; ADOPT_RC=$?
assert_eq "$ADOPT_RC" "0" "migrate succeeds adopting an untracked hand-edited .codex/agents/*.toml: $ADOPT_OUT"
assert_eq "$(printf '%s\n' "$ADOPT_OUT" | grep -c '^  adopt    .codex/agents/implementer.toml')" "1" \
  "the adopt line for the hand-edited toml is printed exactly once"
assert_contains .no-commit/pre-migration/.codex/agents/implementer.toml \
  "hand edited content, not the plugin template" \
  "the pre-existing untracked content is saved under .no-commit/pre-migration/ before being overwritten"
if diff -q .codex/agents/implementer.toml \
     "$REPO/plugins/agents-core/codex/agents/implementer.toml" >/dev/null; then
  pass
else
  fail "the committed toml equals the plugin's generated version"
fi
assert_stdout_contains "$(git show --name-only HEAD)" ".codex/agents/implementer.toml" \
  "the adopted toml is in the migration commit"
assert_eq "$(git ls-files .no-commit | wc -l | tr -d ' ')" "0" \
  "the pre-migration backup stays untracked"

# adoption (merge category): an untracked .claude/settings.json with a user
# key must be merged (managed keys added) and committed, not silently
# discarded — the user's own key must survive in the committed file.
ADOPTMERGE="$WORKDIR/legacy-adopt-merge"
make_legacy_repo "$ADOPTMERGE"
git -C "$ADOPTMERGE" add -A >/dev/null 2>&1
git -C "$ADOPTMERGE" commit -qm init
cd "$ADOPTMERGE" || exit 1
mkdir -p .claude
printf '{"model": "opus"}\n' > .claude/settings.json
ADOPTMERGE_OUT="$(at migrate --allow-untracked --yes --commit 2>&1)"; ADOPTMERGE_RC=$?
assert_eq "$ADOPTMERGE_RC" "0" "migrate succeeds adopting an untracked .claude/settings.json: $ADOPTMERGE_OUT"
assert_eq "$(printf '%s\n' "$ADOPTMERGE_OUT" | grep -c '^  adopt    .claude/settings.json')" "1" \
  "the adopt line for .claude/settings.json is printed exactly once"
ADOPTMERGE_MODEL="$(python3 -c 'import json;print(json.load(open(".claude/settings.json")).get("model"))')"
assert_eq "$ADOPTMERGE_MODEL" "opus" \
  "the user's own settings.json key survives the merge"
assert_stdout_contains "$(git show --name-only HEAD)" ".claude/settings.json" \
  "the adopted settings.json is in the migration commit"

# --- downstream with its own playbook skill (real repo) ---------------------
WRITING="$WORKDIR/writing"
if [[ -d "$WRITING_SRC/.git" ]] && clone_legacy "$WRITING_SRC" "$WRITING" "$WRITING_REF"; then
  cd "$WRITING" || exit 1
  WRITING_OUT="$(at migrate --dry-run 2>&1)"; WRITING_RC=$?
  assert_eq "$WRITING_RC" "1" "at migrate aborts on a downstream that authored its own playbook"
  assert_stdout_contains "$WRITING_OUT" "google-docs-refine" "the abort names the downstream's own skill"
  assert_eq "$(git status --porcelain | wc -l | tr -d ' ')" "0" "the aborted dry run leaves the tree clean"
else
  echo "SKIP: downstream-authored playbook abort (no clone source, or pinned ref unavailable, at $WRITING_SRC)"
fi

# --- at grant: the owner-grant store and the shared matchers ------------------
GA="$WORKDIR/grant-hub"; GA_STATE="$WORKDIR/grant-state"; GA_CODE="$WORKDIR/grant-code"
mkdir -p "$GA/docs/tasks_manager/_todos" "$GA_CODE" "$GA_STATE/sup/p1/packs"
git -C "$GA" init -q; git -C "$GA_CODE" init -q
touch "$GA/docs/tasks_manager/_todos/GAT-001-F_x.md" "$GA/docs/tasks_manager/_todos/GAT-002-F_y.md"
printf '{"hub": "%s"}\n' "$GA" > "$GA_STATE/sup/p1/config.json"
printf '{"name": "px", "tasks": ["GAT-001", "GAT-002"], "state": "running"}\n' > "$GA_STATE/sup/p1/packs/px.json"
ga() { # ga <args...>: `at grant` in the hub checkout with the test store; stdout+stderr, then "rc=<code>"
  (cd "$GA" && env -u AGENTS_SUPERVISOR XDG_STATE_HOME="$GA_STATE" AGENTS_SUP_DIR="$GA_STATE/sup" \
    GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 "$REPO/plugins/agents-core/bin/at" grant "$@" 2>&1; echo "rc=$?")
}
assert_eq "$(ga merge pack px)" $'Recorded for pack px: merge allowed\nrc=0' "at grant merge pack records the pack grant"
assert_eq "$(ga level full pack px | tail -1)" "rc=0" "at grant level full pack"
assert_eq "$(ga level decide profile p1 | tail -1)" "rc=0" "at grant level on a profile"
assert_eq "$(ga merge profile p1)" $'at: grant: a merge grant is per task or pack, never per profile\nrc=1' \
  "a profile merge grant is refused with exit 1"
assert_eq "$(ga show GAT-001)" $'grant GAT-001: merge allowed; level full (merge: pack px, level: pack px)\nrc=0' \
  "a task inherits merge and level from its pack"
ga revoke GAT-001 >/dev/null; ga level strict GAT-001 >/dev/null
assert_eq "$(ga show GAT-001 | head -1)" "grant GAT-001: merge not granted; level strict (merge: GAT-001, level: GAT-001)" \
  "the task's own file overrides the pack"
assert_stdout_contains "$(ga show GAT-002)" "merge allowed; level full" "another task of the pack keeps the pack grant"
assert_stdout_contains "$(ga show)" "grant pack px: merge allowed; level full (by owner, command: at grant level full pack px)" \
  "at grant show lists the grants in force with the owner line"
GA_RG="$(cd "$GA" && XDG_STATE_HOME="$GA_STATE" AGENTS_SUP_DIR="$GA_STATE/sup" AGENTS_RUN_GUARD_DIR="$WORKDIR/ga-guard" \
  CLAUDE_CODE_SESSION_ID=sess-ga "$REPO/plugins/agents-core/bin/at" run-guard status 2>&1)"
assert_stdout_contains "$GA_RG" "run-guard: grant GAT-001: merge revoked; level strict" "at run-guard status prints the grants in force"
GA_SUP="$(cd "$GA" && XDG_STATE_HOME="$GA_STATE" AGENTS_SUP_DIR="$GA_STATE/sup" "$REPO/plugins/agents-core/bin/at" sup status --profile p1 2>&1)"
assert_stdout_contains "$GA_SUP" "grant pack px: merge allowed" "at sup status prints the grants in force"
mv "$GA/docs/tasks_manager/_todos/GAT-001-F_x.md" "$WORKDIR/"
assert_stdout_lacks "$(ga show)" "grant GAT-001" "an archived task's grant is no longer in force"
sed -i 's/"running"/"closed"/' "$GA_STATE/sup/p1/packs/px.json"
assert_stdout_contains "$(ga show GAT-002)" "merge not granted; level unset" "a closed pack's grant ends"
assert_eq "$(ga merge GAT-999 | tail -1)" "rc=1" "at grant on a task that is not open exits 1"
assert_eq "$(ga merge | tail -1)" "rc=2" "at grant without a scope is a usage error"
assert_eq "$(cd "$WORKDIR" && XDG_STATE_HOME="$GA_STATE" "$REPO/plugins/agents-core/bin/at" grant merge GAT-002 >/dev/null 2>&1; echo $?)" "1" \
  "at grant outside a git checkout exits 1"
# owner_only_match: whole items only
OO='Owner only: production deploy; rotate the API keys, anything that loses data or evidence'
oo() { ga check owner-only --reason "$1" --line "$OO" | tail -1; }
assert_eq "$(oo 'Production  Deploy')" "rc=0" "owner-only: a whole item matches (case and spaces normalised)"
assert_eq "$(oo 'rotate the API keys: staging first')" "rc=0" "owner-only: a whole item with details after a colon matches"
assert_eq "$(oo 'deploy')" "rc=1" "owner-only: a substring of an item does not match"
assert_eq "$(oo 'anything that loses data')" "rc=1" "owner-only: quoting the generic item does not match"
assert_eq "$(oo 'data-loss: rm -rf build/')" "rc=0" "owner-only: data-loss: with the command matches the generic item"
assert_eq "$(oo 'data-loss:')" "rc=1" "owner-only: data-loss: naming nothing does not match"
assert_eq "$(ga check owner-only --reason 'data-loss: rm x' --line 'production deploy' | tail -1)" "rc=1" \
  "owner-only: data-loss: needs the generic item on the line"
assert_eq "$(ga check owner-only --reason 'push' --line '**Owner only:** merge, push' | tail -1)" "rc=0" \
  "owner-only: a bold label still matches its items"
# is_hub: fail closed
hub() { (cd "$GA" && printf '%s\n' "${@:3}" | env -u AGENTS_SUPERVISOR $1 XDG_STATE_HOME="$GA_STATE" AGENTS_SUP_DIR="$GA_STATE/sup" \
  GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 "$REPO/plugins/agents-core/bin/at" grant check hub --repo "$2" \
  --pr "${HUB_PR:-https://github.com/acme/none/pull/1}" --state "$WORKDIR/ga-state.md" >/dev/null 2>&1; echo $?); }
printf -- '---\ncode_repo: %s\n---\n' "$GA_CODE" > "$WORKDIR/ga-state.md"
assert_eq "$(hub X=1 "$GA" docs/tasks_manager/a.md .config/b.md)" "0" "is_hub: ledger repo, code elsewhere, docs-only PR touching the ledger -> hub"
assert_eq "$(hub X=1 "$GA" docs/a.md .config/b.md)" "1" "is_hub: a docs-only PR that does not touch docs/tasks_manager/ -> not hub"
assert_eq "$(hub X=1 "$GA" docs/a.md src/main.py)" "1" "is_hub: the same repo with a PR that touches code -> not hub"
assert_eq "$(hub AGENTS_SUPERVISOR=p1 "$GA" src/main.py)" "1" "is_hub: the supervisor profile's hub alone no longer makes a hub PR"
# the slug differs from the checkout's directory name (dash vs underscore): only .local/repos.map decides
GA_MIX="$WORKDIR/grant_mixed"; mkdir -p "$GA_MIX/docs/tasks_manager"; git -C "$GA_MIX" init -q
printf -- '---\ntask: GAT-002\n---\n| Repos | grant-mixed |\n' > "$WORKDIR/ga-state.md"
assert_eq "$(hub X=1 "$GA_MIX" docs/a.md)" "1" "is_hub: a mixed repo whose slug is not mapped -> not hub"
mkdir -p "$GA_MIX/.local"; printf '# map\ngrant-mixed: %s\n' "$GA_MIX" > "$GA_MIX/.local/repos.map"
assert_eq "$(hub X=1 "$GA_MIX" docs/a.md)" "1" "is_hub: a mixed repo whose slug maps to itself -> not hub"
printf '| Repos | grant-mixed, grant-code |\n' > "$WORKDIR/ga-state.md"
assert_eq "$(hub X=1 "$GA_MIX" docs/a.md)" "1" "is_hub: an unmapped second slug is not code elsewhere"
git -C "$GA_MIX" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m init
git -C "$GA_MIX" worktree add -q "$WORKDIR/grant-mixed-wt" 2>/dev/null
printf 'grant-mixed: %s\ngrant-code: %s\n' "$GA_MIX" "$WORKDIR/grant-mixed-wt" > "$GA_MIX/.local/repos.map"
assert_eq "$(hub X=1 "$GA_MIX" docs/a.md)" "1" "is_hub: a worktree of the same repo mapped as the slug -> not hub"
printf -- '---\ncode_repo: %s\n---\n' "$WORKDIR/grant-mixed-wt" > "$WORKDIR/ga-state.md"
assert_eq "$(hub X=1 "$GA_MIX" docs/a.md)" "1" "is_hub: code_repo naming a worktree of the same repo -> not hub"
printf '| Repos | grant-mixed, grant-code |\n' > "$WORKDIR/ga-state.md"
printf 'grant-mixed: %s\ngrant-code: %s\n' "$GA_MIX" "$GA_CODE" > "$GA_MIX/.local/repos.map"
assert_eq "$(hub X=1 "$GA_MIX" docs/tasks_manager/a.md)" "0" "is_hub: a Repos slug mapped to another checkout counts as code elsewhere"
assert_eq "$(hub X=1 "$GA_CODE" docs/a.md)" "1" "is_hub: a single repo without the ledger -> not hub"
git -C "$GA_CODE" config agents.hubRepo true
assert_eq "$(hub X=1 "$GA_CODE" src/main.py)" "1" "is_hub: a git config marker no longer counts"
assert_eq "$(ga hub "$GA_CODE" | tail -1)" "rc=1" "at grant hub refuses a checkout with no origin to read the identity from"
git -C "$GA_CODE" remote add origin git@github.com:Acme/grant-code.git
assert_eq "$(ga hub "$GA_CODE")" $'Recorded for '"$GA_CODE"$': this repo (github.com/acme/grant-code) is the hub\nrc=0' \
  "at grant hub records the origin's host/owner/name"
assert_eq "$(HUB_PR=https://github.com/acme/grant-code/pull/3 hub X=1 "$GA_CODE" src/main.py)" "0" "is_hub: a PR of the recorded repo -> hub"
assert_eq "$(HUB_PR=https://ghe.example.com/acme/grant-code/pull/3 hub X=1 "$GA_CODE" src/main.py)" "1" \
  "is_hub: the same owner/name on another host -> not hub"
assert_eq "$(hub X=1 "$GA_CODE" src/main.py)" "1" "is_hub: a PR of another repo, whatever checkout it is checked in -> not hub"
ga unhub "$GA_CODE" >/dev/null
# marking a repo that also tracks code records the mark, with a warning that its PRs merge without a grant
GA_BOTH="$WORKDIR/grant-both"; mkdir -p "$GA_BOTH/src" "$GA_BOTH/docs"; git -C "$GA_BOTH" init -q
git -C "$GA_BOTH" remote add origin https://github.com/acme/grant-both.git
: > "$GA_BOTH/src/x.py"; : > "$GA_BOTH/docs/a.md"; git -C "$GA_BOTH" add src/x.py docs/a.md
GA_OUT="$(ga hub "$GA_BOTH")"
assert_stdout_contains "$GA_OUT" "this repo (github.com/acme/grant-both) is the hub" "at grant hub on a repo with code still records the mark"
assert_stdout_contains "$GA_OUT" "Warning: this repo also tracks 1 file(s) outside docs/ and .config/ (for example src/x.py)" \
  "at grant hub warns when the repo tracks files outside docs/ and .config/"
assert_stdout_contains "$GA_OUT" "rc=0" "at grant hub: ... and exits 0"
ga unhub "$GA_BOTH" >/dev/null
assert_eq "$(HUB_PR=https://github.com/acme/grant-code/pull/3 hub X=1 "$GA_CODE" src/main.py)" "1" "is_hub: at grant unhub removes the marker"
assert_eq "$(ga check hub --repo "$GA" --state "$WORKDIR/missing.md" | tail -1)" "rc=1" "check hub: an unreadable state file fails closed"
# sessions the supervisor starts carry AGENTS_NO_OWNER_INPUT=1
assert_eq "$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import sup_workers as w, sup_guard as g
print(w.clean_env()["AGENTS_NO_OWNER_INPUT"], g.launcher_env({"PATH": "/usr/bin"})["AGENTS_NO_OWNER_INPUT"])' "$REPO/plugins/agents-core/lib")" \
  "1 1" "supervisor workers and supervisor sessions get AGENTS_NO_OWNER_INPUT=1"

# --- at pr merge | stack | status: the merge gate, with gh stubbed ------------
# Ledger checkout .../hub (gh names it acme/hub, origin github.com/acme/hub), code checkout .../code (acme/code) with a
# local bare origin. The stub logs `GH_HOST=<host> <args>` per call.
PRD="$WORKDIR/pr"; PRH="$PRD/hub"; PRC="$PRD/code"; PR_GH="$PRD/gh"; PR_XDG="$PRD/xdg"; PR_LOG="$PRD/notes.log"
mkdir -p "$PRH/docs/tasks_manager/_todos" "$PRH/docs/tasks_manager/_runs/PRT-001" "$PRH/docs/tasks_manager/_runs/PRT-002" \
  "$PR_GH" "$PRD/bin" "$PRD/guard" "$PR_XDG"
git -C "$PRH" init -q; git -C "$PRH" remote add origin https://github.com/acme/hub.git
git init -q --bare -b main "$PRD/origin.git"; git clone -q "$PRD/origin.git" "$PRC" 2>/dev/null
prg() { git -C "$PRC" -c user.email=t@example.com -c user.name=t "$@"; }
prg switch -q -c main; echo a > "$PRC/a.txt"; prg add a.txt; prg commit -qm base; prg push -q origin main
git -C "$PRC" remote set-head origin main  # a clone of an empty bare repo has no origin/HEAD; the lease push needs it
prg switch -q -c feat; echo b > "$PRC/b.txt"; prg add b.txt; prg commit -qm feat; prg push -q origin feat
FEAT_SHA="$(git -C "$PRC" rev-parse feat)"; prg switch -q main
printf '# PRT-001\n\n## Execution log\n\n### 2026-12-01T12:00:00Z - Verification\n\nVerdict: PASS\n' > "$PRH/docs/tasks_manager/_todos/PRT-001-F_x.md"
touch "$PRH/docs/tasks_manager/_todos/PRT-002-F_y.md"
PR_STATE="$PRH/docs/tasks_manager/_runs/PRT-001/state.md"; PR_STATE2="$PRH/docs/tasks_manager/_runs/PRT-002/state.md"
CODE=https://github.com/acme/code/pull; HUB=https://github.com/acme/hub/pull
{ printf -- '---\ntask: PRT-001\ncode_repo: %s\n---\n| 1 | committed |\n' "$PRC"
  for n in 1 2 3 5 6 23; do echo "PR: $HUB/$n"; done
  for n in 6 7 8 9 10 11 12 13 14 16 17 18 19 20 21 27 30; do echo "PR: $CODE/$n"; done; } > "$PR_STATE"
printf -- '---\ntask: PRT-002\n---\n| 1 | committed |\nPR: %s/4\nPR: %s/24\n' "$HUB" "$CODE" > "$PR_STATE2"
cat > "$PRD/bin/gh" <<'SH'
#!/bin/bash
echo "GH_HOST=$GH_HOST $*" >> "$GH_DIR/calls.log"
[ -f "$GH_DIR/broken" ] && { echo 'not json'; exit 0; }
case "$1 $2" in
  "repo view") if [ "${3#-}" != "$3" ]; then printf '{"nameWithOwner":"%s"}\n' "$(cat .gh-repo 2>/dev/null || echo "acme/$(basename "$PWD")")"
    else printf '{"nameWithOwner":"%s","defaultBranchRef":{"name":"main"},"viewerDefaultMergeMethod":"SQUASH","mergeCommitAllowed":true,"squashMergeAllowed":true,"rebaseMergeAllowed":false}\n' "$3"; fi ;;
  "pr view") n=${3##*/}; [ -f "$GH_DIR/pr-$n.json" ] || { echo "no PR $n" >&2; exit 1; }
    if [ -f "$GH_DIR/pr-$n.next" ]; then c=$(( $(cat "$GH_DIR/count-$n" 2>/dev/null || echo 0) + 1 )); echo "$c" > "$GH_DIR/count-$n"
      [ "$c" -ge 2 ] && mv "$GH_DIR/pr-$n.next" "$GH_DIR/pr-$n.json"; fi
    if [ -f "$GH_DIR/merged-$n" ]; then [ -f "$GH_DIR/fail-after" ] && { echo "HTTP 502" >&2; exit 1; }
      echo '{"state":"MERGED","mergeCommit":{"oid":"3e59ed0"}}'; else cat "$GH_DIR/pr-$n.json"; fi ;;
  "pr merge") touch "$GH_DIR/merged-${3##*/}" ;;
  "api -X") ;;
  *) exit 1 ;;
esac
SH
printf '#!/bin/sh\n{ echo "$1"; cat; } >> "%s"\n' "$PR_LOG" > "$PRD/bin/note"; chmod +x "$PRD/bin/gh" "$PRD/bin/note"
prj() { # prj <n|n.next> [key=<json>]...: an open, mergeable, green PR of acme/code from feat, then the overrides
  python3 - "$PR_GH/pr-$1" "${1%.*}" "$FEAT_SHA" "${@:2}" <<'PY'
import json, sys
path = sys.argv[1] if sys.argv[1].endswith(".next") else sys.argv[1] + ".json"
d = {"url": f"https://github.com/acme/code/pull/{sys.argv[2]}", "number": int(sys.argv[2]), "state": "OPEN",
     "mergeable": "MERGEABLE", "isCrossRepository": False, "headRefName": "feat", "headRefOid": sys.argv[3],
     "baseRefName": "main", "files": [{"path": "src/a.py"}], "changedFiles": 1, "commits": [{"committedDate": "2026-12-01T10:00:00Z"}],
     "statusCheckRollup": [{"name": "ci", "status": "COMPLETED", "conclusion": "SUCCESS"}], "mergeCommit": None}
for kv in sys.argv[4:]:
    k, v = kv.split("=", 1)
    d[k] = json.loads(v)
json.dump(d, open(path, "w"))
PY
}
pr_at() { # pr_at <args...>: `at pr` in the ledger checkout; stdout+stderr, then "rc=<code>". PR_SID, PR_NOTE override.
  (cd "$PRH" && env -u AGENTS_SUPERVISOR PATH="$PRD/bin:$PATH" GH_DIR="$PR_GH" XDG_STATE_HOME="$PR_XDG" AT_PR_POLL_SECONDS=0.1 \
    AGENTS_SUP_DIR="$PR_XDG/sup" AGENTS_RUN_GUARD_DIR="$PRD/guard" AGENTS_NOTIFY_CMD="${PR_NOTE-$PRD/bin/note}" \
    CLAUDE_CODE_SESSION_ID="${PR_SID:-}" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_COMMITTER_NAME=t \
    GIT_COMMITTER_EMAIL=t@example.com "$REPO/plugins/agents-core/bin/at" pr "$@" 2>&1
    echo "rc=$?")
}
pr_owner() { (cd "$PRH" && XDG_STATE_HOME="$PR_XDG" AGENTS_SUP_DIR="$PR_XDG/sup" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 \
  "$REPO/plugins/agents-core/bin/at" grant "$@" 2>&1); }
# hub PRs: the owner's marker records the repo identity; no grant needed
assert_stdout_contains "$(pr_owner hub "$PRH")" "this repo (github.com/acme/hub) is the hub" "at grant hub records and shows the hub's host/owner/name"
prj 1 url="\"$HUB/1\"" headRefName='"docs-x"' statusCheckRollup='[]'
PR_OUT="$(pr_at merge "$HUB/1" --task PRT-001)"
assert_stdout_contains "$PR_OUT" "merged $HUB/1 (hub)" "pr merge: a clean hub PR (recorded identity) with no checks merges without a grant"
assert_stdout_contains "$PR_OUT" "rc=0" "pr merge: a hub merge exits 0"
assert_contains "$PR_GH/calls.log" "GH_HOST=github.com pr merge $HUB/1 --squash --match-head-commit $FEAT_SHA" \
  "pr merge: the repo's default method (squash, with merge commits also allowed), on the url's host, pinned to the head"
assert_contains "$PR_GH/calls.log" "api -X DELETE repos/acme/hub/git/refs/heads/docs-x" "pr merge: the remote branch is deleted"
assert_contains "$PR_STATE" "Merged: $HUB/1 3e59ed0 " "pr merge: Merged: is written to state.md"
: > "$PR_LOG"
prj 2 url="\"$HUB/2\"" mergeable='"CONFLICTING"'
PR_OUT="$(pr_at merge "$HUB/2" --task PRT-001)"
assert_stdout_contains "$PR_OUT" "refused $HUB/2 (hub): conflicts" "pr merge: a hub PR with a conflict is refused"
assert_stdout_contains "$PR_OUT" "rc=3" "pr merge: a hub refusal exits 3"
prj 3 url="\"$HUB/3\"" statusCheckRollup='[{"name":"lint","status":"COMPLETED","conclusion":"FAILURE"}]'
assert_stdout_contains "$(pr_at merge "$HUB/3" --task PRT-001)" "(hub): checks failed: lint" "pr merge: a hub PR with a failed check is refused"
assert_eq "$(grep -c "^Merge pending: $HUB/" "$PR_STATE")" "0" "pr merge: a hub refusal writes no Merge pending: (D6)"
assert_eq "$(grep -c . "$PR_LOG")" "0" "pr merge: a hub refusal never notifies the owner (D6)"
# a hub PR right after its push: pending checks and an unknown mergeable state are waited for, then decided
prj 5 url="\"$HUB/5\"" mergeable='"UNKNOWN"' statusCheckRollup='[{"name":"ci","status":"IN_PROGRESS","conclusion":""}]'
prj 5.next url="\"$HUB/5\""
assert_stdout_contains "$(pr_at merge "$HUB/5" --task PRT-001)" "merged $HUB/5 (hub)" "pr merge: a hub PR that turns green while polled merges"
prj 6 url="\"$HUB/6\"" statusCheckRollup='[{"name":"ci","status":"QUEUED","conclusion":""}]'
assert_stdout_contains "$(pr_at merge "$HUB/6" --task PRT-001 --wait-max 0)" "(hub): checks pending: ci" "pr merge: a hub PR still pending after the wait is refused"
prj 22 url="\"$HUB/22\""
assert_stdout_contains "$(pr_at merge "$HUB/22" --task PRT-001)" "(hub): no \`PR: <url>\` line in state.md" "pr merge: a hub PR with no PR: line is refused"
prj 23 url="\"$HUB/23\"" isCrossRepository=true
assert_stdout_contains "$(pr_at merge "$HUB/23" --task PRT-001)" "fork PR (head in another repo)" "pr merge: a fork PR is refused"
# the hub checkout repointed at the code repo (gh repo set-default): its checkout matches, but the identity does not
echo acme/code > "$PRH/.gh-repo"; prj 24
assert_stdout_contains "$(pr_at merge "$CODE/24" --task PRT-002)" "(code): " "pr merge: a code PR whose checkout's remote was repointed is not hub"
rm "$PRH/.gh-repo"
pr_owner unhub "$PRH" >/dev/null
# the mixed ledger and code repo (no marker, no code elsewhere) is a code repo: no grant, refused
prj 4 url="\"$HUB/4\""
assert_stdout_contains "$(pr_at merge "$HUB/4" --task PRT-002)" "(code): " "pr merge: a mixed ledger and code repo with no marker is a code PR"
assert_stdout_contains "$(pr_at merge "$HUB/4" --task PRT-002)" "no merge grant for PRT-002" "pr merge: ... refused without a grant"
# hub rule 2 (no marker): a docs-only PR of the ledger whose code lives elsewhere merges as hub ...
printf 'PR: %s/31\nPR: %s/32\n' "$HUB" "$HUB" >> "$PR_STATE"
prj 32 url="\"$HUB/32\"" files='[{"path":"docs/tasks_manager/x.md"}]'
assert_stdout_contains "$(pr_at merge "$HUB/32" --task PRT-001)" "merged $HUB/32 (hub)" "pr merge: a docs-only ledger PR with the code elsewhere merges as hub"
# ... but a push during the checks wait that adds a code file is decided again at the new head: a code PR
prj 31 url="\"$HUB/31\"" files='[{"path":"docs/tasks_manager/x.md"}]' statusCheckRollup='[{"name":"ci","status":"IN_PROGRESS","conclusion":""}]'
prj 31.next url="\"$HUB/31\"" files='[{"path":"src/x.py"}]' headRefOid="\"$(printf '%040d' 31)\""
PR_OUT="$(pr_at merge "$HUB/31" --task PRT-001)"
assert_stdout_contains "$PR_OUT" "refused $HUB/31 (code): " "pr merge: a hub PR whose new head adds a file outside docs/ during the wait is a code PR"
assert_stdout_contains "$PR_OUT" "no merge grant for PRT-001" "pr merge: ... and meets the code gates"
assert_eq "$(grep -c "pr merge $HUB/31 " "$PR_GH/calls.log")" "0" "pr merge: ... and is never merged"
# a code PR without a grant: refused, Merge pending:, one notification for any number of refusals
: > "$PR_LOG"
prj 7; PR_OUT="$(pr_at merge "$CODE/7" --task PRT-001)"
assert_stdout_contains "$PR_OUT" "rc=3" "pr merge: a refused code PR exits 3"
assert_stdout_contains "$PR_OUT" "at pr stack $CODE/7 --branch <next> --task PRT-001" "pr merge: the refusal carries the stacking hint"
assert_contains "$PR_STATE" "Merge pending: $CODE/7 feat no merge grant for PRT-001" "pr merge: the code refusal writes Merge pending:"
pr_at merge "$CODE/7" --task PRT-001 >/dev/null
assert_eq "$(grep -c "^Merge waits for you: $CODE/7" "$PR_LOG")" "1" "pr merge: one notification per PR, however often it is refused"
assert_eq "$(grep -c "^Merge pending: $CODE/7 " "$PR_STATE")" "1" "pr merge: the same refusal is written once"
prj 6; pr_at merge "$CODE/6" --task PRT-001 >/dev/null  # stays pending for the status check below
# stacking: the next branch starts at the PR head; its PR is opened on the PR's branch
PR_OUT="$(pr_at stack "$CODE/7" --branch next --task PRT-001)"
assert_eq "$(git -C "$PRC" rev-parse next 2>/dev/null)" "$FEAT_SHA" "pr stack: the new branch starts at the pending PR's head"
assert_stdout_contains "$PR_OUT" "gh pr create --base feat --head next" "pr stack: its PR uses the pending PR's branch as base"
assert_contains "$PR_STATE" "Stack: next $CODE/7 feat $FEAT_SHA" "pr stack: the Stack: line is written"
assert_stdout_contains "$(pr_at stack "$CODE/7" --branch main --task PRT-001)" "rc=1" "pr stack: never names the default branch"
for b in refs/heads/main heads/main tags/v1 notes/x origin/main HEAD @; do
  assert_stdout_contains "$(pr_at stack "$CODE/7" --branch "$b" --task PRT-001)" "is not a plain branch name" \
    "pr stack: refuses the ref path or symbolic name $b"
done
git -C "$PRC" remote add upstream "$PRD/origin.git"
assert_stdout_contains "$(pr_at stack "$CODE/7" --branch upstream/x --task PRT-001)" "starts with a remote name" \
  "pr stack: refuses a branch whose first part is a remote name"
git -C "$PRC" remote remove upstream
# the owner squash-merges the base: --rebase moves next onto the default branch in a temporary worktree
prg switch -q next; echo c > "$PRC/c.txt"; prg add c.txt; prg commit -qm next; prg push -q origin next; prg switch -q main
prg merge -q --squash feat >/dev/null; prg commit -qm "feat (squash)"; prg push -q origin main
prj 7 state='"MERGED"' mergeCommit='{"oid":"5c0a54ed"}' mergedAt='"2026-12-01T12:00:00Z"'
PR_HEAD_BEFORE="$(git -C "$PRC" rev-parse HEAD) $(git -C "$PRC" symbolic-ref HEAD)"
PR_OUT="$(pr_at stack --rebase next --task PRT-001)"
assert_stdout_contains "$PR_OUT" "rebased next onto origin/main" "pr stack --rebase: rebases after a squash merge of the base"
assert_eq "$(git -C "$PRC" rev-parse next~1)" "$(git -C "$PRC" rev-parse origin/main)" "pr stack --rebase: next sits on the new default branch"
assert_eq "$(git -C "$PRC" log --format=%s origin/main..next | tr '\n' ' ')" "next " "pr stack --rebase: only next's own commit is left"
assert_eq "$(git -C "$PRC" rev-parse HEAD) $(git -C "$PRC" symbolic-ref HEAD)" "$PR_HEAD_BEFORE" "pr stack --rebase: the main checkout's HEAD is unchanged"
assert_eq "$(git -C "$PRC" worktree list | wc -l | tr -d ' ')" "1" "pr stack --rebase: the temporary worktree is gone"
# --push: the lease push goes through the push hook; it passes only for this session's armed run
PR_OUT="$(pr_at stack --push next --task PRT-001)"
assert_stdout_contains "$PR_OUT" "the push gate refused" "pr stack --push: refused by the push hook without an armed run"
printf 'state\t%s\n' "$PR_STATE" > "$PRD/guard/sess-pr"
PR_OUT="$(PR_SID=sess-pr pr_at stack --push next --task PRT-001)"
assert_stdout_contains "$PR_OUT" "pushed next with lease" "pr stack --push: the armed run's stacked branch is pushed with lease"
assert_eq "$(git -C "$PRD/origin.git" rev-parse next)" "$(git -C "$PRC" rev-parse next)" "pr stack --push: origin has the rebased branch"
assert_stdout_contains "$(pr_at stack --rebase main --task PRT-001)" "main is not a stacked branch of this run" \
  "pr stack --rebase: a branch with no Stack: line is refused"
# the owner merged the pending PR: at pr status writes Merged:
PR_OUT="$(pr_at status --task PRT-001)"
assert_contains "$PR_STATE" "Merged: $CODE/7 5c0a54ed 2026-12-01T12:00:00Z" "pr status: an owner merge writes Merged:"
assert_stdout_lacks "$PR_OUT" "pending $CODE/7" "pr status: the merged PR no longer counts as pending"
assert_stdout_contains "$PR_OUT" "pending $CODE/6" "pr status: a PR still open is listed"
assert_stdout_contains "$PR_OUT" "rc=3" "pr status: exit 3 while a merge waits"
# a code PR with every gate: grant, its PR: line, a successful check, the review stamp, verify PASS
pr_owner merge PRT-001 >/dev/null
git -C "$PRC" config agents.peerRequired true
mkdir -p "$PRC/.git/agents/peer-reviewed"; touch "$PRC/.git/agents/peer-reviewed/$FEAT_SHA"
: > "$PR_LOG"; prj 8
PR_OUT="$(pr_at merge "$CODE/8" --task PRT-001)"
assert_stdout_contains "$PR_OUT" "merged $CODE/8 (code, under grant PRT-001)" "pr merge: a code PR with every gate merges under the grant"
assert_contains "$PR_STATE" "Merged: $CODE/8 3e59ed0 " "pr merge: the code merge writes Merged:"
assert_contains "$PR_STATE" " grant=PRT-001" "pr merge: Merged: names the grant"
assert_contains "$PR_LOG" "merged $CODE/8 under grant PRT-001" "pr merge: a granted code merge notifies the owner"
# after the merge call returned 0, a failing follow-up still records the merge and notifies
touch "$PR_GH/fail-after"; prj 20
PR_OUT="$(pr_at merge "$CODE/20" --task PRT-001)"
assert_stdout_contains "$PR_OUT" "merged $CODE/20 (code" "pr merge: gh pr view failing after the merge is no refusal"
assert_contains "$PR_STATE" "Merged: $CODE/20 - " "pr merge: ... Merged: is still written"
assert_contains "$PR_LOG" "merged $CODE/20 under grant PRT-001" "pr merge: ... and the owner still notified"
rm "$PR_GH/fail-after"
prj 21; PR_NOTE=false pr_at merge "$CODE/21" --task PRT-001 >/dev/null
assert_contains "$PR_STATE" "Note: merge notice failed for $CODE/21" "pr merge: a failed merge notice is noted in state.md"
prj 27; PR_NOTE= pr_at merge "$CODE/27" --task PRT-001 >/dev/null
assert_contains "$PR_STATE" "Merged: $CODE/27 " "pr merge: merges with no notify command configured"
assert_stdout_lacks "$(cat "$PR_STATE")" "Note: merge notice failed for $CODE/27" "pr merge: no notify command configured is no failed notice"
# gh pr view failing before the PR's kind is known: a url of a code repo still waits for the owner (line, one notice)
: > "$PR_LOG"; PR_OUT="$(pr_at merge "$CODE/30" --task PRT-001)"
assert_stdout_contains "$PR_OUT" "refused $CODE/30 (code): gh pr view failed" "pr merge: a gh failure on a code repo's PR is a code refusal"
assert_stdout_contains "$PR_OUT" "rc=3" "pr merge: ... exits 3"
assert_contains "$PR_STATE" "Merge pending: $CODE/30 - gh pr view failed" "pr merge: ... writes Merge pending: with branch -"
pr_at merge "$CODE/30" --task PRT-001 >/dev/null
assert_eq "$(grep -c "^Merge waits for you: $CODE/30" "$PR_LOG")" "1" "pr merge: ... notifies once, keyed by the url"
assert_eq "$(grep -c "^Merge pending: $CODE/30 " "$PR_STATE")" "1" "pr merge: ... and writes the line once"
# the ledger checkout's own repo may hold a docs-only hub PR: its kind stays unknown, nothing for the owner
: > "$PR_LOG"; PR_OUT="$(pr_at merge "$HUB/33" --task PRT-001)"
assert_stdout_contains "$PR_OUT" "refused $HUB/33 (kind unknown)" "pr merge: a gh failure on the ledger repo's PR stays kind unknown"
assert_stdout_lacks "$(cat "$PR_STATE")" "Merge pending: $HUB/33" "pr merge: ... writes no Merge pending:"
assert_eq "$(grep -c . "$PR_LOG")" "0" "pr merge: ... sends no notice"
gate() { # gate <n> <expected gate text> <desc> [key=<json>]...
  prj "$1" "${@:4}"; local out; out="$(pr_at merge "$CODE/$1" --task PRT-001)"
  assert_stdout_contains "$out" "$2" "$3"; assert_stdout_contains "$out" "rc=3" "$3 (exit 3)"
}
gate 9 "checks failed: ci" "pr merge: red CI is refused" statusCheckRollup='[{"name":"ci","status":"COMPLETED","conclusion":"FAILURE"}]'
gate 10 "checks pending: ci" "pr merge: pending CI is refused" statusCheckRollup='[{"name":"ci","status":"IN_PROGRESS","conclusion":""}]'
gate 11 "no successful CI check" "pr merge: a code PR with no checks is refused" statusCheckRollup='[]'
gate 18 "no successful CI check" "pr merge: all-skipped checks are refused" \
  statusCheckRollup='[{"name":"ci","status":"COMPLETED","conclusion":"SKIPPED"},{"name":"e2e","status":"COMPLETED","conclusion":"NEUTRAL"}]'
gate 12 "mergeable state unknown" "pr merge: an unknown mergeable state is refused" mergeable='"UNKNOWN"'
gate 15 "no \`PR: <url>\` line in state.md" "pr merge: a PR not in state.md is refused"
gate 19 "fork PR (head in another repo)" "pr merge: a fork code PR is refused" isCrossRepository=true
prj 16 url='"https://github.com/acme/other/pull/16"'
assert_stdout_contains "$(pr_at merge https://github.com/acme/other/pull/16 --task PRT-001)" "repo is not the run's code_repo: or in its Repos row" \
  "pr merge: a repo outside the run's repos is refused"
rm "$PRC/.git/agents/peer-reviewed/$FEAT_SHA"
gate 13 "no peer review stamp for ${FEAT_SHA:0:9}" "pr merge: a missing stamp under agents.peerRequired is refused"
PID="$(git -C "$PRC" diff "$(git -C "$PRC" merge-base origin/main "$FEAT_SHA")" "$FEAT_SHA" -- :/ ':(top,exclude)docs/tasks_manager/' \
  | git -C "$PRC" patch-id --verbatim | cut -d' ' -f1)"
touch "$PRC/.git/agents/peer-reviewed/patch-$PID"; echo "PR: $CODE/25" >> "$PR_STATE"; prj 25
assert_stdout_contains "$(pr_at merge "$CODE/25" --task PRT-001)" "merged $CODE/25 (code" "pr merge: a patch-id stamp of the diff against the PR base counts"
git -C "$PRC" config agents.peerRequired false
sed -i 's/^Verdict: PASS/Verdict: GAPS/' "$PRH/docs/tasks_manager/_todos/PRT-001-F_x.md"
gate 14 "verify: latest Verification verdict is GAPS" "pr merge: verify GAPS is refused"
printf '# PRT-001\n\n### 2026-12-01T09:00:00Z - Verification\n\nVerdict: PASS\n' > "$PRH/docs/tasks_manager/_todos/PRT-001-F_x.md"
gate 14 "verify: the latest Verification PASS is older than the PR head commit" "pr merge: a task-file PASS older than the head commit is refused"
printf '# PRT-001\n\n### 2026-12-02 - Verification\n\nVerdict: PASS\n' > "$PRH/docs/tasks_manager/_todos/PRT-001-F_x.md"
gate 14 "has no \`<date>T<time>\` in its heading" "pr merge: a Verification entry with a date and no time does not count"
printf '# PRT-001\n' > "$PRH/docs/tasks_manager/_todos/PRT-001-F_x.md"
gate 14 "verify: no \`### … - Verification\` entry" "pr merge: a missing verify is refused"
# a plan without the ledger: Verified: PASS must be readable and newer than the head commit
mkdir -p "$PRH/docs/_plans/_runs/plan-x"; PLAN_STATE="$PRH/docs/_plans/_runs/plan-x/state.md"
printf -- '---\ncode_repo: %s\n---\nPR: %s/17\nVerified: PASS yesterday\n' "$PRC" "$CODE" > "$PLAN_STATE"
prj 17
assert_stdout_contains "$(pr_at merge "$CODE/17" --task plan-x)" "verify: no readable \`Verified: PASS <ISO time>\` line" \
  "pr merge: an unreadable Verified: line is refused"
echo "Verified: PASS 2026-12-01T09:00:00+00:00" >> "$PLAN_STATE"
assert_stdout_contains "$(pr_at merge "$CODE/17" --task plan-x)" "older than the PR head commit" "pr merge: a Verified: line older than the head is refused"
# fail closed: gh missing or returning unparseable JSON is a refusal, never a merge
mkdir -p "$PRD/nogh"; for t in git python3 bash dirname readlink; do ln -sf "$(command -v "$t")" "$PRD/nogh/$t"; done
PR_OUT="$(cd "$PRH" && PATH="$PRD/nogh" XDG_STATE_HOME="$PR_XDG" "$PRD/nogh/bash" "$REPO/plugins/agents-core/bin/at" pr merge "$CODE/8" --task PRT-001 2>&1; echo "rc=$?")"
assert_stdout_contains "$PR_OUT" "gh is not on PATH" "pr merge: no gh is refused"
assert_stdout_contains "$PR_OUT" "rc=3" "pr merge: no gh exits 3"
touch "$PR_GH/broken"
assert_stdout_contains "$(pr_at merge "$CODE/26" --task PRT-001)" "returned unparseable JSON" "pr merge: unparseable gh JSON is refused"
rm "$PR_GH/broken"
assert_stdout_contains "$(pr_at merge not-a-url --task PRT-001)" "rc=2" "pr merge: a PR that is not a url is a usage error"
assert_stdout_contains "$(pr_at merge "$CODE/8" --task NOPE-9)" "rc=1" "pr merge: no state.md for the task exits 1"
PR_OUT="$(pr_at merge "$CODE/8" --task PRT-001 --state "$PRH/docs/tasks_manager/_runs/PRT-002/state.md")"
assert_stdout_contains "$PR_OUT" "is the run of PRT-002, not of --task PRT-001" "pr merge: a --state of another task's run is refused"
assert_stdout_contains "$PR_OUT" "rc=1" "pr merge: ... with exit 1"
assert_stdout_contains "$(pr_at merge "$CODE/8" --task PRT-001 --wait-max 3601)" "rc=2" "pr merge: --wait-max above 3600 is a usage error"
assert_stdout_contains "$(pr_at merge https://github.com/../code/pull/8 --task PRT-001)" "rc=2" "pr merge: a .. owner is not a PR url"
# parse_pending: the one reader of Merge pending: lines keeps only a PR url and a plain branch, unmerged
assert_eq "$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import pr_merge
print(pr_merge.parse_pending("""Merge pending: https://github.com/a/b/pull/1 feat no grant
Merge pending: https://github.com/a/b/pull/2
Merge pending: https://github.com/a/$(id)/pull/3 feat g
Merge pending: https://github.com/a/b/pull/4 f;x g
Merge pending: https://github.com/a/b/pull/5 f g
Merged: https://github.com/a/b/pull/5 abc"""))' "$REPO/plugins/agents-core/lib")" "{'https://github.com/a/b/pull/1': 'feat'}" \
  "parse_pending: a line with no branch, an injected url or branch, and a merged PR are ignored"
# the owner's merge rules (lib/git_rules.py) in merge_gated: allow, deny over a grant, ask with a grant or a one-use yes
printf '# PRT-001\n\n### 2026-12-02T09:00:00Z - Verification\n\nVerdict: PASS\n' > "$PRH/docs/tasks_manager/_todos/PRT-001-F_x.md"
mprj() { echo "PR: $CODE/$1" >> "$PR_STATE"; prj "$1"; }
pr_rule() { pr_owner rule github.com/acme/code merge main "$1" >/dev/null; }
pr_owner revoke PRT-001 >/dev/null; pr_rule deny; mprj 40
PR_OUT="$(pr_at merge "$CODE/40" --task PRT-001)"
assert_stdout_contains "$PR_OUT" "git rule (github.com/acme/code merge main) denies this merge" "merge rule: deny refuses with no grant"
pr_owner merge PRT-001 >/dev/null; mprj 41; PR_OUT="$(pr_at merge "$CODE/41" --task PRT-001)"
assert_stdout_contains "$PR_OUT" "git rule (github.com/acme/code merge main) denies this merge" "merge rule: deny beats a merge grant"
assert_stdout_contains "$PR_OUT" "rc=3" "merge rule: ... and exits 3"
pr_rule allow; pr_owner revoke PRT-001 >/dev/null; mprj 42
assert_stdout_contains "$(pr_at merge "$CODE/42" --task PRT-001)" "merged $CODE/42 (code" "merge rule: allow merges with no grant"
pr_rule ask; pr_owner merge PRT-001 >/dev/null; mprj 43
assert_stdout_contains "$(pr_at merge "$CODE/43" --task PRT-001)" "merged $CODE/43 (code, under grant PRT-001)" "merge rule: ask is satisfied by a merge grant"
pr_owner revoke PRT-001 >/dev/null
# the one-use yes needs a process named claude above the CLI (the harness) and an owner session: sess-at and sess-yes run inside one
FAKEB="$PRD/fakebin"; mkdir -p "$FAKEB"; ln -sf "$(command -v bash)" "$FAKEB/claude"
SESS_ENV=(-u AGENTS_SUPERVISOR -u AGENTS_NO_OWNER_INPUT -u AGENTS_SUP_TASK -u AT_PEER_DEPTH -u CLAUDE_CODE_ENTRYPOINT)
printf '#!/bin/bash\ncd "%s" && env %s PATH="%s/bin:$PATH" GH_DIR="%s" XDG_STATE_HOME="%s" AT_PR_POLL_SECONDS=0.1 AGENTS_SUP_DIR="%s/sup" AGENTS_RUN_GUARD_DIR="%s/guard" AGENTS_NOTIFY_CMD="%s/bin/note" CLAUDE_CODE_SESSION_ID="$SM" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com "%s/plugins/agents-core/bin/at" pr "$@" 2>&1\necho "rc=$?"\n' \
  "$PRH" "${SESS_ENV[*]}" "$PRD" "$PR_GH" "$PR_XDG" "$PR_XDG" "$PRD" "$PRD" "$REPO" > "$PRD/sess-at"
printf '#!/bin/bash\njq -n --arg c "%s" --arg s "$SM" --arg p "$1" '"'"'{session_id:$s,prompt:$p,cwd:$c}'"'"' | env %s XDG_STATE_HOME="%s" AGENTS_NOTIFY_CMD= bash "%s/plugins/agents-core/hooks/owner-grant.sh" >/dev/null\n' \
  "$PRH" "${SESS_ENV[*]}" "$PR_XDG" "$REPO" > "$PRD/sess-yes"
chmod +x "$PRD/sess-at" "$PRD/sess-yes"
sess() { SM="$2" "$FAKEB/claude" -c "$1; :" | grep -o 'or reply yes\|merged https[^ ]*\|rc=[0-9]\|no merge grant\|another question is pending' | tr '\n' ' '; }
A="'$PRD/sess-at'"; Y="'$PRD/sess-yes'"
pr_rule ask; mprj 44; mprj 45; mprj 46; mprj 47
assert_eq "$(sess "$A merge $CODE/44 --task PRT-001; $Y Yes.; $A merge $CODE/44 --task PRT-001; $A merge $CODE/45 --task PRT-001" sa)" \
  "no merge grant or reply yes rc=3 merged $CODE/44 rc=0 no merge grant or reply yes rc=3 " \
  "merge rule: ask parks, a plain yes merges that PR once, a yes never covers another PR"
assert_eq "$(sess "$A merge $CODE/45 --task PRT-001; $Y yes; $A merge $CODE/45 --task PRT-001 --no-ask; $A merge $CODE/45 --task PRT-001" sb)" \
  "no merge grant or reply yes rc=3 no merge grant rc=3 merged $CODE/45 rc=0 " "merge rule: --no-ask neither parks nor takes a yes, which stays for the plain call"
assert_eq "$(sess "$A merge $CODE/46 --task PRT-001; $A merge $CODE/47 --task PRT-001; $Y yes; $A merge $CODE/46 --task PRT-001" sc)" \
  "no merge grant or reply yes rc=3 no merge grant another question is pending rc=3 merged $CODE/46 rc=0 " \
  "merge rule: a second PR cannot park over a pending question, the yes answers the first"
pr_owner rule unset github.com/acme/code merge main >/dev/null
# the seed allows the gated commands and keeps asking for a raw gh pr merge
assert_eq "$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["permissions"]; print(d["allow"], "Bash(gh pr merge*)" in d["ask"])' \
  "$REPO/plugins/agents-core/seed/settings.json")" "['Bash(at pr merge:*)', 'Bash(at pr stack:*)', 'Bash(at pr status:*)'] True" \
  "seed settings allow at pr merge|stack|status, not ready (it runs checks.json commands), and keep the gh pr merge ask rule"

# --- supervisor autonomy levels: the tick prompt, the escalation filter, the tick table, ready --pack ------
# Hub .../lv-hub, profile lp, pack lpk (LVT-001 with its own `Owner only:` line, LVT-002 without). Levels are written
# through grants.record, as `at grant level` does.
LV="$WORKDIR/lv-hub"; LV_STATE="$WORKDIR/lv-state"
mkdir -p "$LV/docs/tasks_manager/_todos" "$LV_STATE/sup/lp/packs"; git -C "$LV" init -q
printf '# LVT-001\n\n### Unattended run\n\n- **Owner only:** release, rotate the API keys, merge conflicts in the schema\n- Defaults: none\n' \
  > "$LV/docs/tasks_manager/_todos/LVT-001-F_x.md"
printf '# LVT-002\n' > "$LV/docs/tasks_manager/_todos/LVT-002-F_y.md"
printf '# LVT-003\n\n| Parent | LVT-001 |\n' > "$LV/docs/tasks_manager/_todos/LVT-003-F_z.md"  # a child: inherits the section
printf '{"hub": "%s"}\n' "$LV" > "$LV_STATE/sup/lp/config.json"
printf '{"name": "lpk", "tasks": ["LVT-001", "LVT-002"], "state": "running"}\n' > "$LV_STATE/sup/lp/packs/lpk.json"
lv_py() { # lv_py <python code>: run against the lib with the test stores; prints what the code prints
  env -u AGENTS_SUPERVISOR -u AGENTS_SUP_TASK -u AGENTS_SUP_TOPIC XDG_STATE_HOME="$LV_STATE" AGENTS_SUP_DIR="$LV_STATE/sup" \
    GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import grants, sup_ask, sup_tick
$1" "$REPO/plugins/agents-core/lib" "$LV" 2>&1
}
lv_set() { lv_py "grants.record(sys.argv[2], [('$1', '$2', None, '$3')], 'command', 'test')" >/dev/null; }
lv_esc() { # lv_esc <task> <text>: `at sup escalate` as the tick runs it; stdout+stderr, then "rc=<code>"
  (cd "$LV" && env -u AGENTS_SUPERVISOR -u AGENTS_SUP_TASK -u AGENTS_SUP_TOPIC XDG_STATE_HOME="$LV_STATE" \
    AGENTS_SUP_DIR="$LV_STATE/sup" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 \
    "$REPO/plugins/agents-core/bin/at" sup escalate "$2" --task "$1" --profile lp 2>&1; echo "rc=$?")
}
LV_PROMPT='e = [{"id": 1, "kind": "ask", "task": "LVT-001", "q": "Q1"}, {"id": 2, "kind": "ask", "task": "LVT-002", "q": "Q2"}]
sup_tick._digest = lambda *a, **k: "(digest)"
print(sup_tick._prompt("lp", sys.argv[2], e))'
# nothing set: a task of an open pack is an owner-started run and reads decide; a task outside it reads strict
assert_eq "$(lv_py 'print(grants.level(sys.argv[2], "LVT-001", profile="lp"), grants.level(sys.argv[2], "LVT-003", profile="lp"))')" \
  "decide strict" "levels: nothing set, a pack task reads decide and a task outside any pack strict"
# strict (set by the owner): today's prompt and today's escalations
lv_set pack lpk strict
LV_OUT="$(lv_py "$LV_PROMPT")"
assert_stdout_lacks "$LV_OUT" '"level"' "levels: at strict no event line carries a level"
assert_stdout_lacks "$LV_OUT" "Autonomy levels" "levels: at strict the tick prompt has no level rules (today's prompt)"
assert_stdout_contains "$(lv_esc LVT-002 'which threshold applies here')" "rc=0" "levels: at strict a question outside Defaults is escalated"
assert_eq "$(lv_py "$LV_PROMPT
import sup_state as st
print(sup_tick._prompt('lp', sys.argv[2], e) == (chr(10) * 2).join(['Standing instructions:' + chr(10) + (st.instructions('lp').strip() or '(none)'),
      'Digest:' + chr(10) + '(digest)', 'Unhandled events (ids only, one JSON line each):' + chr(10) + chr(10).join(map(sup_tick._line, e)),
      sup_tick.TICK_RULES]))" | tail -1)" "True" "levels: the strict tick prompt equals today's join (TICK_RULES, events with no level keys)"
# decide on the pack: the tick is told to answer with a Decision:, and the escalation filter applies
lv_set pack lpk decide
LV_OUT="$(lv_py "$LV_PROMPT")"
assert_stdout_contains "$LV_OUT" '{"id": 1, "kind": "ask", "task": "LVT-001", "q": "Q1", "level": "decide"}' \
  "levels: at decide the event line carries the level"
assert_stdout_contains "$LV_OUT" "'Decision: <choice>, because <reason> (level decide)'" \
  "levels: at decide the tick answers a worker question with the Decision: text"
LV_OUT="$(lv_esc LVT-001 'which threshold applies here')"
assert_stdout_contains "$LV_OUT" "refused: at level decide the owner keeps only" "levels: at decide a plain escalation is refused"
assert_stdout_contains "$LV_OUT" "rc=3" "levels: ... with exit 3"
assert_stdout_contains "$LV_OUT" "or set \`autonomy strict\` for the task" "levels: ... and the refusal names the owner's way back"
assert_stdout_contains "$(lv_py "$LV_PROMPT")" "--state $LV/docs/tasks_manager/_runs/<TASK>/state.md" \
  "levels: the tick's hub merge names the run's state.md, so it works from the conf dir"
assert_stdout_contains "$(lv_esc LVT-001 'merge conflicts in the schema: which side wins')" "rc=0" \
  "levels: at decide an Owner only: item that starts with merge still escalates"
assert_stdout_contains "$(lv_esc LVT-002 'data-loss: rm -rf data/: drop the old runs')" "rc=0" "levels: at decide a data-loss item is escalated"
lv_set task LVT-003 decide
assert_stdout_contains "$(lv_esc LVT-003 'rotate the API keys: now')" "rc=0" "levels: a child escalates an item of its parent's Owner only: line"
assert_stdout_contains "$(lv_esc LVT-003 'deploy: to production')" "refused: at level decide" \
  "levels: ... and the default line does not apply when the parent has one"
assert_stdout_contains "$(lv_esc LVT-001 'release: tag v2 now')" "rc=0" "levels: at decide an Owner only: item is escalated"
assert_stdout_contains "$(lv_esc LVT-002 'deploy: to production')" "rc=0" \
  "levels: at decide a task without an Owner only: line uses the default line"
assert_stdout_contains "$(lv_esc LVT-001 'code-repo merge (unless granted): PR 7')" "a merge is never escalated" \
  "levels: at decide a merge is never escalated"
# a level on the task overrides the pack's
lv_set task LVT-001 full
assert_eq "$(lv_py 'print(grants.level(sys.argv[2], "LVT-001", profile="lp"), grants.level(sys.argv[2], "LVT-002", profile="lp"))')" \
  "full decide" "levels: a level set on a task overrides the pack's"
assert_stdout_contains "$(lv_py "$LV_PROMPT")" '"task": "LVT-001", "q": "Q1", "level": "full"}' "levels: the tick prompt shows the task's own level"
assert_stdout_contains "$(lv_esc LVT-001 'release: tag v3 now')" "refused: at level full the owner keeps only" \
  "levels: at full an Owner only: item is decided, not escalated"
assert_stdout_contains "$(lv_esc LVT-001 'data-loss: rm -rf data/: drop the old runs')" "rc=0" "levels: at full a data-loss item is escalated"
assert_stdout_contains "$(lv_esc LVT-001 'code-repo merge (unless granted): PR 7')" "a merge is never escalated" \
  "levels: at full a merge is refused"
# the default Owner only: line lives in grants.py only; the supervisor reads it and holds every default class
assert_eq "$(lv_py 'import sup_ask as s
line = s.owner_only_line(None, None)
print(line == grants.DEFAULT_OWNER_ONLY, [c for c in grants.OWNER_CLASSES if not grants.owner_only_match(c + ": x", line)],
      grants.owner_only_match("review cap: gate 5", line))')" "True [] True" \
  "levels: the supervisor's default line accepts every owner class, and review cap"
# the lookup fails to strict
assert_eq "$(lv_py 'grants.effective = lambda *a, **k: 1 / 0
print(grants.level(sys.argv[2], "LVT-001", profile="lp"))')" "strict" "levels: a failing grant lookup reads strict"
# the tick table holds the merge gate at every level
assert_eq "$(lv_py 'import sup_guard as g
t = {"main": g.DEFAULT_MAIN}
for c in ("at pr merge https://github.com/acme/code/pull/7 --task LVT-001", "at pr merge https://github.com/acme/code/pull/7 --task LVT-001 --state /h/docs/tasks_manager/_runs/LVT-001/state.md",
          "at pr merge https://github.com/acme/code/pull/7", "at pr merge https://github.com/acme/code/pull/7 --task LVT-001 --state /h/../docs/tasks_manager/_runs/LVT-001/state.md",
          "at pr merge not-a-url --task LVT-001", "at pr merge https://github.com/../code/pull/7 --task LVT-001",
          "at pr merge https://github.com/acme/./pull/7 --task LVT-001"):
    print(g.decide(c, None, t)[0])')" $'True\nTrue\nFalse\nFalse\nFalse\nFalse\nFalse' "levels: at pr merge (url, --task) is in the tick table; nothing looser"
# ready --pack plays back the level and the merge grant
LV_OUT="$(cd "$LV" && env -u AGENTS_SUPERVISOR XDG_STATE_HOME="$LV_STATE" AGENTS_SUP_DIR="$LV_STATE/sup" GIT_CONFIG_GLOBAL=/dev/null \
  "$REPO/plugins/agents-core/bin/at" sup ready --pack lpk --profile lp 2>&1 >/dev/null)"
assert_stdout_contains "$LV_OUT" "grants: pack lpk: level decide, merge not granted (level: pack lpk)" "ready --pack: prints the pack's level and merge grant"
assert_stdout_contains "$LV_OUT" "grants: LVT-001: level full, merge not granted (level: LVT-001)" "ready --pack: ... and a task whose own grant differs"

# --- landing beside another session's files ----------------------------------
LAND="$WORKDIR/land"; mkdir -p "$LAND/hub"
land_at() { (cd "$LAND/hub" && AGENTS_SUP_DIR="$LAND/sup" AGENTS_LEASE_DIR="$LAND/leases" at "$@" 2>&1); }
land_git() { git -C "$LAND/hub" "$@"; }
land_git init -q -b main; land_git config user.name t; land_git config user.email t@t; land_git config core.hooksPath .git/hooks
echo base > "$LAND/hub/README.md"; land_git add -A; land_git commit -q -m base
LAND_WT="$(land_at sup worktree TST-001 | tail -1)"
mkdir -p "$LAND_WT/docs/tasks_manager/_todos_archived" "$LAND_WT/src"
printf '## Add thing\n' > "$LAND_WT/docs/tasks_manager/_todos_archived/TST-001-F_x.md"; echo new > "$LAND_WT/src/new.txt"
git -C "$LAND_WT" add -A; git -C "$LAND_WT" commit -q -m work
echo half > "$LAND_WT/half.txt"
LAND_OUT="$(land_at sup land TST-001)"; assert_eq "$?" "3" "land keeps the strict rule for the worker checkout: an untracked file refuses"
assert_stdout_contains "$LAND_OUT" "task worktree" "land names the worker checkout"
rm "$LAND_WT/half.txt"
mkdir -p "$LAND/hub/notes"; echo theirs > "$LAND/hub/notes/other.txt"
echo staged > "$LAND/hub/staged.txt"; land_git add staged.txt
LAND_OUT="$(land_at sup land TST-001)"; assert_eq "$?" "3" "land refuses a staged file"
assert_stdout_contains "$LAND_OUT" "uncommitted changes" "land names the staged refusal"
land_git rm -q -f staged.txt
echo edited >> "$LAND/hub/README.md"
LAND_OUT="$(land_at sup land TST-001)"; assert_eq "$?" "3" "land refuses a modified tracked file"
assert_stdout_contains "$LAND_OUT" "README.md" "land names the modified file"
land_git checkout -q -- README.md
mkdir -p "$LAND/hub/src"; echo mine > "$LAND/hub/src/new.txt"
LAND_OUT="$(land_at sup land TST-001)"; assert_eq "$?" "3" "land refuses an untracked file the merge would overwrite"
assert_stdout_contains "$LAND_OUT" "src/new.txt" "land names the overlapping file"
assert_eq "$(cat "$LAND/hub/src/new.txt")" "mine" "the overlapping untracked file is untouched"
rm -rf "$LAND/hub/src"
printf '#!/bin/sh\necho clobbered > notes/other.txt\nexit 1\n' > "$LAND/hub/.git/hooks/pre-commit"; chmod +x "$LAND/hub/.git/hooks/pre-commit"
LAND_OUT="$(land_at sup land TST-001)"; assert_eq "$?" "3" "a landing whose commit fails refuses: $LAND_OUT"
assert_eq "$(cat "$LAND/hub/notes/other.txt")" "clobbered" "a failed landing never writes an untracked file back over a newer edit"
assert_stdout_contains "$LAND_OUT" "changed during the landing, left as they are: notes/other.txt" "a failed landing reports what changed"
echo theirs > "$LAND/hub/notes/other.txt"
assert_missing "$LAND/hub/src/new.txt" "a failed landing removes what the merge added"
assert_eq "$(land_git status --porcelain --untracked-files=all)" "?? notes/other.txt" "a failed landing leaves only the other session's file"
printf '#!/bin/sh\necho late > "%s/late.txt"\n' "$LAND_WT" > "$LAND/hub/.git/hooks/pre-commit"
mkdir -p "$LAND/hub/docs/areas"; echo page > "$LAND/hub/docs/areas/theirs.md"
LAND_OUT="$(land_at sup land TST-001)"; assert_eq "$?" "3" "a worker checkout that turns dirty during the landing is not removed: $LAND_OUT"
assert_stdout_contains "$LAND_OUT" "left alone in $LAND/hub: " "land lists what it left alone"
assert_stdout_contains "$LAND_OUT" "notes/other.txt" "the left-alone line names the file"
assert_eq "$(cat "$LAND_WT/late.txt")" "late" "the dirty worker checkout survives cleanup untouched"
assert_eq "$(land_git ls-files docs/areas)" "" "an existing untracked ledger page stays outside the landing commit"
assert_eq "$(cat "$LAND/hub/docs/areas/theirs.md")" "page" "the untracked ledger page is untouched"
rm "$LAND/hub/.git/hooks/pre-commit" "$LAND_WT/late.txt"
LAND_OUT="$(land_at sup land TST-001)"; assert_eq "$?" "0" "land succeeds beside an unrelated untracked file: $LAND_OUT"
assert_eq "$(cat "$LAND/hub/notes/other.txt")" "theirs" "an unrelated untracked file survives the landing"
assert_eq "$(land_git ls-files notes)" "" "the landing commit does not take the other session's file"

# --- at task status --all ----------------------------------------------------
ALL="$WORKDIR/all"; mkdir -p "$ALL/guard" "$ALL/leases" "$ALL/jobs" "$ALL/repo/docs/tasks_manager/_runs/AAA-001" "$ALL/other"
git init -q "$ALL/repo"
all_status() { (cd "$ALL/other" && AGENTS_RUN_GUARD_DIR="$ALL/guard" AGENTS_LEASE_DIR="$ALL/leases" AGENTS_JOB_DIR="$ALL/jobs" at task status --all 2>&1); }
assert_eq "$(all_status)" "no armed run on this machine" "status --all with nothing armed is one line"
printf -- '---\nrun: AAA-001\n---\n| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit |\n|---|---|---|---|---|---|---|---|\n| 1 | committed | 1 | | | | 0 | abc |\n| 2 | parked | 1 | | | | 0 | |\n\nNote: parked phase 2: which region?\n' \
  > "$ALL/repo/docs/tasks_manager/_runs/AAA-001/state.md"
printf 'task\t%s\tAAA-001\n' "$ALL/repo" > "$ALL/guard/sess-one-1234"
printf 'task\t%s\tBBB-001\n' "$ALL/repo" > "$ALL/guard/sess-done"; printf 'kind=DONE\n' > "$ALL/guard/sess-done.status"
mkdir -p "$ALL/jobs/checks"
sleep 30 & ALL_PID=$!
printf '{"name": "checks", "pid": %s, "repo": "%s"}' "$ALL_PID" "$ALL/repo" > "$ALL/jobs/checks/meta.json"
printf '{"pid": 0, "start": %s, "ttl": 60, "service": true, "session": "sess-one-1234", "task": "AAA-001"}' "$(date +%s)" > "$ALL/leases/preview.json"
ALL_OUT="$(all_status)"
kill "$ALL_PID"; wait "$ALL_PID" 2>/dev/null
assert_eq "$ALL_OUT" "session sess-one · AAA-001 phase 2 parked (1/2) · job checks · Needs you: which region? · holds preview (AAA-001)" \
  "status --all: one line per armed run of any repo, with job, question and leases; a DONE run is left out"
sed -i 's/| 2 | parked |/| 2 | implementing |/' "$ALL/repo/docs/tasks_manager/_runs/AAA-001/state.md"
assert_stdout_lacks "$(all_status)" "Needs you" "a park note with no parked row is answered"

# --- at peer: a failed run is classed so a caller can act on it
PEER_REPO="$WORKDIR/peer-class-repo"; mkdir -p "$PEER_REPO"
git -C "$PEER_REPO" init -q .
git -C "$PEER_REPO" -c user.name=t -c user.email=t@t commit -q --allow-empty -m base
cp "$REPO/scripts/tests/fixtures/fake-peer.py" "$PEER_BIN/codex"; chmod +x "$PEER_BIN/codex"  # removed by earlier cases
PEER_OUT="$(peer 1 ok enable codex)"; assert_eq "$?" "0" "enable for the failure class: $PEER_OUT"
PEER_OUT="$(peer 1 error run --role reviewer --brief "$WORKDIR/peer-brief.md" --out "$PEER_REPO/docs/tasks_manager/_runs/peer-out/class.md")"
assert_stdout_contains "$PEER_OUT" "peer: failure class: login" "a login failure is classed from the CLI's stderr: $PEER_OUT"

# --- settings adoption, contract drift, statusline -------------------------------------------------
AD="$WORKDIR/adopt"; AD_HOME="$WORKDIR/adopt-home"
mkdir -p "$AD" "$AD_HOME/bin" "$AD_HOME/.claude/plugins/cache/agents-template/agents-core/0.0.1"
# the harness stub: the inventory query fails (so the cache is read), every other command succeeds
printf '#!/bin/sh\ncase "$*" in *list*) exit 1;; esac\nexit 0\n' > "$AD_HOME/bin/claude"; chmod +x "$AD_HOME/bin/claude"
cd "$AD" || exit 1
git init -q .
ad_update() { HOME="$AD_HOME" PATH="$AD_HOME/bin:$PATH" AGENTS_NOTIFY_CMD=true at update --claude "$@" 2>&1; }
ad_rules() { python3 -c 'import json,sys;print("\n".join(json.load(open(".claude/settings.json"))["permissions"].get(sys.argv[1],[])))' "$1"; }
at init >/dev/null 2>&1
AD_SEED="$REPO/plugins/agents-core/seed"
AD_FRESH="$(at doctor 2>&1)"
assert_stdout_lacks "$AD_FRESH" "contradicts the seed" "contract drift: the seed contract contradicts nothing"
assert_stdout_lacks "$AD_FRESH" "seed bullet" "contract drift: a fresh seed misses no bullet"
assert_stdout_lacks "$(ad_rules deny)" 'Bash(git push --force*)' "seed: no deny that also matches --force-with-lease"
for rule in 'Bash(git push --force)' 'Bash(git push --force *)' 'Bash(git push * --force)' 'Bash(git push * --force *)' \
            'Bash(git push * -f)' 'Bash(git push * -f *)'; do
  assert_stdout_contains "$(ad_rules deny)" "$rule" "seed: denies $rule"
done
ad_stale() {
  python3 - <<'PY'
import json, pathlib
p = pathlib.Path(".claude/settings.json")
p.write_text(json.dumps({"model": "opus", "permissions": {
    "allow": ["Bash(at pr merge:*)", "Bash(at pr ready:*)"],
    "ask": ["Bash(at pr merge:*)", "Bash(at pr stack:*)", "Bash(git *agents.allowProtectedPush*)", "Bash(mine *)"],
    "deny": ["Bash(git push --force*)", "Bash(mine-deny *)"]}}))
PY
}
ad_stale
assert_stdout_contains "$(at doctor 2>&1)" "ask: Bash(git *agents.allowProtectedPush*)" "at doctor names a retired ask rule"
assert_stdout_contains "$(at doctor 2>&1)" '`Bash(at pr stack:*)` is in `ask` and asks even in bypass mode' \
  "at doctor warns on an ask rule the seed allows"
cp .claude/settings.json "$AD_HOME/settings.before"; cp AGENTS.md "$AD_HOME/AGENTS.before"
assert_stdout_contains "$(at doctor 2>&1)" "deny: Bash(git push --force*)" "at doctor names the retired force deny"
assert_eq "$(cmp .claude/settings.json "$AD_HOME/settings.before" && echo same)" "same" "at doctor leaves settings.json alone"
ad_update >/dev/null; assert_eq "$?" "0" "at update exits 0 with a stubbed harness"
assert_stdout_contains "$(cat "$AD_HOME/.claude/CLAUDE.md")" "Decide before you spawn" "at update writes the shared rules"
assert_eq "$(cmp .claude/settings.json "$AD_HOME/settings.before" && cmp AGENTS.md "$AD_HOME/AGENTS.before" && echo same)" "same" \
  "at update edits nothing in a repository"
AD_INIT="$(at init 2>&1)"
assert_stdout_contains "$AD_INIT" 'removed the deny rule `Bash(git push --force*)`, wrote `Bash(git push --force)`, ' \
  "at init names the deny rule it replaced and what it wrote"
assert_stdout_contains "$(ad_rules ask)" 'Bash(at pr merge:*)' "at init keeps an ask rule no seed shipped, though the seed allows it"
assert_stdout_lacks "$(ad_rules ask)" 'allowProtectedPush' "at init drops the retired protected-push ask rule"
assert_stdout_contains "$(ad_rules ask)" "Bash(mine *)" "at init keeps the repository's own ask rule"
assert_stdout_contains "$(ad_rules allow)" "Bash(at pr merge:*)" "at init keeps the pr allow rule"
assert_stdout_lacks "$(ad_rules allow)" "Bash(at pr ready:*)" "at init removes the retired pr ready allow rule"
assert_stdout_contains "$AD_INIT" 'removed the allow rule `Bash(at pr ready:*)`' "at init says it removed the allow rule"
assert_stdout_contains "$(ad_rules deny)" 'Bash(git push * --force)' "at init replaces the retired force deny"
assert_stdout_contains "$(ad_rules deny)" 'Bash(mine-deny *)' "at init keeps the repository's own deny"
assert_stdout_lacks "$(ad_rules deny)" 'Bash(git push --force*)' "at init removes the retired force deny"
assert_stdout_lacks "$(at doctor 2>&1)" "the seed dropped" "at doctor is quiet about retired rules afterwards"

# the add-on path merges a partial seed: only the replacement can give it the new force denies
printf '{"permissions":{"deny":["Bash(git push --force*)"]}}\n' > .claude/settings.json
HOME="$AD_HOME" at addon enable browser >/dev/null 2>&1
printf '{"permissions":{"allow":["Bash(at pr ready:*)","Bash(mine *)"]}}\n' > "$AD_HOME/addon-settings.json"
cp .claude/settings.json "$AD_HOME/addon-denied.json"; cp "$AD_HOME/addon-settings.json" .claude/settings.json
assert_stdout_contains "$(HOME="$AD_HOME" at addon enable browser 2>&1)" 'removed the allow rule `Bash(at pr ready:*)`' \
  "at addon enable says it removed the allow rule"
assert_eq "$(ad_rules allow)" "Bash(mine *)" "at addon enable removes the retired pr ready allow rule only"
cp "$AD_HOME/addon-denied.json" .claude/settings.json
assert_eq "$(ad_rules deny)" "$(printf '%s\n' 'Bash(git push --force)' 'Bash(git push --force *)' 'Bash(git push * --force)' \
  'Bash(git push * --force *)' 'Bash(git push * -f)' 'Bash(git push * -f *)')" "at addon enable replaces the retired force deny"

# a permissions value that is no object is reported, not a crash
printf '{"permissions":["x"]}\n' > .claude/settings.json
assert_stdout_lacks "$(at doctor 2>&1)" "Traceback" "at doctor survives a permissions list"
cp "$AD_HOME/settings.before" .claude/settings.json; at init >/dev/null 2>&1

# only an unqualified "never push" contradicts the seed
cp AGENTS.md "$AD_HOME/AGENTS.seeded"
printf '\nNever push to master.\nNever push secrets.\nNever push\nsecrets to a remote.\n' >> AGENTS.md
assert_stdout_lacks "$(at doctor 2>&1)" "contradicts the seed" "a qualified never-push rule is no contradiction"
printf '\n- Never push.\n- Never pushes; ask.\n- Agents never push\n- Next rule.\n' >> AGENTS.md
assert_eq "$(at doctor 2>&1 | grep -c 'contradicts the seed')" "3" "an unqualified never-push line is one"
printf '## Autonomy and git\n\n- Own rule.\n' > AGENTS.md
assert_stdout_contains "$(at doctor 2>&1)" "misses the seed bullet" "bullets are compared without a routing table"
cp "$AD_HOME/AGENTS.seeded" AGENTS.md

# the previous seed's autonomy line and plain push bans, each inside the section of a freshly seeded contract
AD_N="$(($(grep -nx '## Autonomy and git' "$AD_HOME/AGENTS.seeded" | cut -d: -f1) + 2))"
for line in '- Default autonomy is **L1** (local development): inspect, edit, and commit locally; no pushes and no' \
            '- No pushes.' '- Never push.' '- Push only when the owner asks.' 'All pushes require owner approval.'; do
  sed "$((AD_N - 1))r /dev/stdin" "$AD_HOME/AGENTS.seeded" <<<"$line" > AGENTS.md
  assert_stdout_contains "$(at doctor 2>&1)" "AGENTS.md:$AD_N contradicts the seed: $line" "at doctor flags: $line"
done
for line in '- Never push to `main`.' '- Never force-push a protected branch.'; do
  sed "$((AD_N - 1))r /dev/stdin" "$AD_HOME/AGENTS.seeded" <<<"$line" > AGENTS.md
  assert_stdout_lacks "$(at doctor 2>&1)" "contradicts the seed" "at doctor accepts: $line"
done
cp "$AD_HOME/AGENTS.seeded" AGENTS.md

# contract drift: an older, contradicting downstream contract
python3 - <<'PY'
import pathlib, re
p = pathlib.Path("AGENTS.md")
text = p.read_text()
start = text.index("- **An authorisation in chat counts.**")
end = text.index("\n- ", start + 2)
text = text[:start] + text[end + 1:]
text = re.sub(r"(?m)^- Commit after each coherent.*\n(  .*\n)*", "", text)
text = text.replace("## Routing table", "- Pushes are human actions; agents commit locally at L1.\n\n## Routing table")
text += "\nNever push without the owner.\n"
p.write_bytes(text.replace("\n", "\r\n").encode())
PY
cp AGENTS.md "$AD_HOME/AGENTS.before"
AD_DOC="$(at doctor 2>&1)"
assert_eq "$(grep -c '^WARN .*misses the seed bullet' <<<"$AD_DOC")" "2" "at doctor: one WARN per missing seed bullet: $AD_DOC"
assert_stdout_contains "$AD_DOC" 'misses the seed bullet "An authorisation in chat counts."' "at doctor names a bullet by its bold lead"
assert_stdout_contains "$AD_DOC" 'misses the seed bullet "Commit after each coherent, reviewable slice' "... else by its first six words"
assert_stdout_contains "$AD_DOC" "$(grep -A1 -F -- '- **An authorisation in chat counts.**' "$AD_SEED/AGENTS.md")" \
  "at doctor gives the exact text to insert"
AD_LINE="$(grep -n 'human actions' AGENTS.md | cut -d: -f1)"
assert_stdout_contains "$AD_DOC" "AGENTS.md:$AD_LINE contradicts the seed: - Pushes are human actions" "at doctor gives file:line"
assert_stdout_contains "$AD_DOC" "Never push without the owner." "at doctor scans the whole file"
assert_eq "$(cmp AGENTS.md "$AD_HOME/AGENTS.before" && echo same)" "same" "at doctor changes nothing"
printf '# AGENTS\n\n## Routing table\n\n| Your task | Use |\n|---|---|\n| x | y |\n' > AGENTS.md
assert_stdout_contains "$(at doctor 2>&1)" 'no "## Autonomy and git" section' "at doctor reports a missing section once"
cp "$AD_SEED/AGENTS.md" AGENTS.md

# statusline: at doctor reports, at init refreshes an unedited older copy
git -C "$REPO" show 1a5c485:plugins/agents-core/seed/statusline.sh > "$AD_HOME/old-statusline" 2>/dev/null
if [[ -s "$AD_HOME/old-statusline" ]]; then  # a shallow CI clone has no history
  cp "$AD_HOME/old-statusline" .claude/statusline.sh
  assert_stdout_contains "$(at doctor 2>&1)" "older template statusline" "at doctor reports an older template statusline"
  assert_eq "$(cmp .claude/statusline.sh "$AD_HOME/old-statusline" && echo same)" "same" "... and writes nothing"
  assert_stdout_contains "$(at init 2>&1)" "updated  .claude/statusline.sh" "at init refreshes an older template statusline"
  assert_eq "$(cmp .claude/statusline.sh "$AD_SEED/statusline.sh" && echo same)" "same" "... to the current seed"
fi
sed 's/$/\r/' "$AD_SEED/statusline.sh" > .claude/statusline.sh
assert_stdout_lacks "$(at doctor 2>&1)" "statusline" "a current statusline with CRLF line endings is current"
if [[ -s "$AD_HOME/old-statusline" ]]; then
  cp "$AD_HOME/old-statusline" "$AD_HOME/linked-statusline"
  ln -sf "$AD_HOME/linked-statusline" .claude/statusline.sh
  at init >/dev/null 2>&1
  assert_eq "$(cmp "$AD_HOME/linked-statusline" "$AD_HOME/old-statusline" && echo same)" "same" "at init writes through no statusline link"
  rm .claude/statusline.sh
fi
printf '#!/bin/sh\necho mine\n' > .claude/statusline.sh
assert_stdout_contains "$(at doctor 2>&1)" "customised statusline: run row missing" "at doctor warns on a customised statusline"
at init >/dev/null 2>&1
assert_contains .claude/statusline.sh "echo mine" "at init leaves a customised statusline alone"
printf '#!/bin/sh\nat run-guard status --line\n' > .claude/statusline.sh
assert_stdout_lacks "$(at doctor 2>&1)" "statusline:" "a customised statusline with the run row is quiet"
assert_contains "$REPO/plugins/agents-core/lib/at.py" "\"$(sha256sum "$AD_SEED/statusline.sh" | cut -d' ' -f1)\"" \
  "a changed seed statusline must add its hash to STATUSLINE_SEED_HASHES"

# --- summary ----------------------------------------------------------------
cd "$REPO" || exit 1
echo "test-at: ${PASS_COUNT} passed, ${FAIL_COUNT} failed"
[[ "$FAIL_COUNT" -eq 0 ]]
