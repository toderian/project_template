"""`at task run <TASK-ID>` — drive the execute-plan loop from a script, no orchestrator context.

One `claude -p` or `codex exec` process per implementer or reviewer dispatch; the same
`docs/tasks_manager/_runs/<TASK-ID>/` files as the skill; the script commits each phase. This is
the tier-2 runtime from the `agents-core:execute-plan` skill: it needs no session, so nothing
accumulates in a context window, and a stopped run resumes from `state.md` like any other.

Not covered on purpose: adjudication. When a phase does not converge within the fix-loop cap, the
row is set to `blocked` with the open findings and the script exits 1; a person or an orchestrating
agent records `Ruling:` lines and reruns.

Python 3 stdlib only. Imported by lib/at.py; do not run directly.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import model_policy  # lib/model_policy.py: the provider, model and effort of each role
import task_objective
import task_run_evidence as evidence

import task_size  # lib/task_size.py, next to this file

STATUS_RE = re.compile(r"^\s*(?:#+\s*)?Status:\s*(DONE_WITH_CONCERNS|DONE|NEEDS_CONTEXT|BLOCKED)\b", re.M)
VERDICT_RE = re.compile(r"^\s*(?:#+\s*)?Verdict:\s*(PASS|FAIL)\b", re.M)
# `1. [C] text`, and the P-tag form some reviewers use: `1. **[P1]** text` (P1 critical, P2 important, P3 minor)
FINDING_RE = re.compile(r"^\s*\d+\.\s*(?:\*\*)?\[(C|I|M|P[123])\](?:\*\*)?\s*(.+?)\s*$", re.M)
P_SEVERITY = {"P1": "C", "P2": "I", "P3": "M"}
# `[C] (adjacent) path:line — text`: where the finding lives. An untagged finding counts as `diff`, so a reply
# without tags fails safe; only a `diff` finding can block (plan W2).
ORIGIN_RE = re.compile(r"^(?:\{F-[0-9a-f]{12}\}\s*)?\((diff|adjacent|pre-existing)\)\s*", re.I)
# Text that makes a non-critical finding blocking: an unmet acceptance criterion or a failed required check.
BLOCKING_RE = re.compile(r"unmet (?:acceptance )?criterion|criterion(?: absent| not met|:)|acceptance criterion"
                         r"|fail(?:ed|s|ing) (?:required )?check", re.I)
# `## Findings: 5 (C:3 I:2 M:0)`
FINDINGS_HEADER_RE = re.compile(r"^\s*#+\s*Findings:\s*(\d+)(?:\s*\(([^)]*)\))?(.*)$", re.M)
PHASE_REVIEW_PATHS = 40  # a phase diff past this many paths gets a split-or-freeze note (plan W2, phase-size cap)
TIERS = ("small", "normal", "risky")  # review tiers, lowest first
TIER_ALIASES = {"large": "risky"}  # state.md of runs started before the tiers
SECURITY_PATH_RE = re.compile(r"auth|credential|secret|token|password|permission|crypt|session|login|security|"
                              r"(^|/)(hooks?|policy|policies)(/|\.|$)", re.I)
DONE = ("committed",)  # `--no-commit` also counts `reviewing` (Runner.done_rows): the only run whose rows stay reviewed, uncommitted
CARD_ROLES = ("implementer", "reviewer", "security-auditor")
STATUS_REMINDER = ("Your previous reply was missing the report block. Finish with, last and exactly:\n"
                   "## Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED\n## Summary: <one line>\n\n")


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class RunError(Exception):
    pass


# Every harness process leads its own process group (one process tree per dispatch, so per lane). On SIGINT or
# SIGTERM the driver starts no new dispatch, terminates every running group, and unwinds; `Runner.run` then
# releases the lock. The lock is re-entrant because the handler runs on the main thread, which may hold it.
_LIVE: set[subprocess.Popen] = set()
_LIVE_LOCK = threading.RLock()
_STOPPING = threading.Event()
_SIGNAL: list[int] = []  # the signal that stopped the run: the exit code is 128 + it


def stop_harnesses(signum=signal.SIGINT, frame=None) -> None:
    with _LIVE_LOCK:
        _STOPPING.set()
        _SIGNAL.append(signum)
        for p in _LIVE:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    raise KeyboardInterrupt


class DispatchError(RunError):
    """One dispatch failed or timed out: that phase is set aside and the run goes on. Any other RunError aborts it."""


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def sh(args: list[str], cwd: Path, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=str(cwd), capture_output=True, text=True, check=False, **kw)


def last_output_line(proc: subprocess.CompletedProcess) -> str:
    return ((proc.stderr or proc.stdout).strip().splitlines() or ["no output"])[-1][:300]


def objective_files(repo: Path, objective_repo: Path, taskid: str) -> list[Path]:
    """The task's objective record and its pointer: driver files, never part of a reviewed diff."""
    record = repo / task_objective.locate(objective_repo, taskid)[0].relative_to(objective_repo)
    return list(dict.fromkeys([record, task_objective.store(repo) / f"{taskid}.json"]))


def stage_tree(repo: Path, objective_paths: list[Path], runs_rel: str, reports_rel: str, task_rel: str = ""):
    """Stage everything outside the driver's files (`task_rel` too, in a lane); returns the `git add` and
    `git write-tree` results. The index is left staged: the tree-changed-since-review check reads it."""
    keep_out = [f":(exclude){p.relative_to(repo)}" for p in objective_paths]
    # every task's run directory, not only this one's: another task's dirty run state is not this phase's work
    keep_out.extend([f":(exclude){Path(runs_rel).parent.as_posix()}", f":(exclude){reports_rel}"])
    if task_rel:
        keep_out.append(f":(exclude){task_rel}")
    return sh(["git", "add", "-A", "--", ".", *keep_out], repo), sh(["git", "write-tree"], repo)


def tree_patch(repo: Path, tree: str, left: str, runs_rel: str, objective_rel: Path, run_base: str | None = None):
    """The review evidence of a staged `tree`: (binary patch from `left`, changed paths, fell back to `run_base`).
    With `run_base` and an empty patch, the patch is the whole run's diff instead (a phase that changed nothing)."""
    diff_args = ["--", ".", f":(exclude){runs_rel}", f":(exclude){objective_rel}"]
    diff = sh(["git", "diff", "--binary", "--end-of-options", left, tree, *diff_args], repo).stdout
    fell_back = bool(run_base) and not diff.strip()
    if fell_back:
        diff = (f"# No changes since BASE {left}; reviewing phase criteria against prior work.\n" +
                sh(["git", "diff", "--end-of-options", run_base, tree, *diff_args], repo).stdout)
    paths = sh(["git", "diff", "--name-only", "-z", "--end-of-options", left, tree, *diff_args], repo).stdout.split("\0")
    return diff, paths, fell_back


def card_body(core_root: Path, role: str) -> str:
    text = (core_root / "agents" / f"{role}.md").read_text(encoding="utf-8")
    if text.startswith("---"):
        text = text.split("\n---", 1)[1]
    # Claude Code expands this variable in a card it loads itself; a card sent as a prompt arrives
    # literal, and a Codex auditor could not open the skill files the card points to.
    return text.strip().replace("${CLAUDE_PLUGIN_ROOT}", str(core_root))


# Models and efforts come from the model policy (`at models resolve <role>`): the implementer role for
# routine dispatches, the escalation role for reviewers and fix round 3; --model/--effort outrank it. A
# claude dispatch never runs the owner's default, which may be a top-tier model reserved for the
# orchestrator. A Codex dispatch passes --cyber-access-program only when the policy sets `codex_cyber`:
# the server refuses Daybreak Blue with 403 on a model that does not offer it (gpt-6.2-sol, gpt-6.1-terra).

# GLM through OpenCode: `oc-glm` is a local OpenCode wrapper bound to the Z.ai coding plan, whose provider reads
# the API key from its own config (the key is never in the environment of its tools). Opt-in only: `--harness
# oc-glm` runs implementers on it and every other role on the native harness; a GLM reply never stamps or
# satisfies a review gate (peer.GATE_CLIS). The synced `implementer` and `reviewer` agents carry the role cards.
GLM_CLI = "oc-glm"
GLM_PROVIDER = "zai-coding-plan"
GLM_MODEL = "glm-5.3"  # fallback only: the model comes from model-policy.json (tiers.glm), overridable per repo
GLM_COOLDOWN_SECONDS = 3600  # Z.ai plan windows are hours long; one hour keeps a run off a spent quota
GLM_KEY_ENV = ("ZHIPU_API_KEY", "ZAI_API_KEY", "Z_AI_API_KEY")  # never handed to a GLM session's tools
GLM_QUOTA_HINTS = ("rate limit", "quota", "429", "usage limit", "too many requests")
GLM_SESSION = re.compile(r"ses_[A-Za-z0-9]{8,64}")
# Per-role tool permissions, layered over the wrapper's config. Implementers keep a shell but never commit,
# push, reset or stash, never print the environment, never browse, and stay inside --dir.
GLM_PERMISSION = {
    True: {"edit": "allow", "webfetch": "deny", "websearch": "deny", "task": "deny", "external_directory": "deny",
           "bash": {"*": "allow", "git commit*": "deny", "git push*": "deny", "git reset*": "deny",
                    "git stash*": "deny", "env": "deny", "env *": "deny", "printenv*": "deny"}},
    False: {"edit": "deny", "bash": "deny", "webfetch": "deny", "websearch": "deny", "task": "deny",
            "external_directory": "deny"},
}
GLM_FALLBACK = ("\nAn earlier implementer attempt on another model failed and may have left partial edits in the "
                "working tree: check `git status` and `git diff` first and keep only what the brief needs.")


def glm_cooldown_file(repo: Path) -> Path | None:
    proc = sh(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], repo)
    return Path(proc.stdout.strip()) / "agents" / "oc-glm-cooldown" if proc.returncode == 0 and proc.stdout.strip() else None


def glm_cooling(repo: Path) -> str | None:
    """The ISO time a quota cooldown ends, while one is active in this repository; else None."""
    marker = glm_cooldown_file(repo)
    try:
        until = datetime.fromisoformat(marker.read_text(encoding="utf-8").strip()) if marker else None
    except (OSError, ValueError):
        return None
    return until.isoformat() if until and until > datetime.now() else None


def glm_events(stdout: str) -> tuple[str, dict[str, int], str | None, list[str]]:
    """(final text, summed step_finish tokens, session id, error event texts) from `oc-glm run --format json`.

    The final text is the text of the last step: earlier steps narrate tool calls, and a session that stops
    after a step with no text (a silent stop) has an empty final text."""
    step: list[str] = []
    tokens: dict[str, int] = {}
    session, errors = None, []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        part = event.get("part") if isinstance(event.get("part"), dict) else {}
        if isinstance(event.get("sessionID"), str) and GLM_SESSION.fullmatch(event["sessionID"]):
            session = event["sessionID"]
        kind = event.get("type")
        if kind == "step_start":
            step = []
        elif kind == "text" and isinstance(part.get("text"), str) and part["text"].strip():
            step.append(part["text"])
        elif kind == "step_finish" and isinstance(part.get("tokens"), dict):
            raw = part["tokens"]
            cache = raw.get("cache") if isinstance(raw.get("cache"), dict) else {}
            for name, value in (("input", raw.get("input")), ("output", raw.get("output")),
                                ("reasoning", raw.get("reasoning")), ("cache_read", cache.get("read")),
                                ("cache_write", cache.get("write"))):
                if type(value) is int and value >= 0:
                    tokens[name] = tokens.get(name, 0) + value
        elif kind == "error":
            errors.append(json.dumps(event.get("error"))[:2000])
    return "\n".join(step), tokens, session, errors


# ---- state.md ------------------------------------------------------------------

class State:
    """In-memory copy of `_runs/<ID>/state.md`; `save()` rewrites the whole file."""

    def __init__(self, path: Path, *, text: str | None = None, write=task_objective.atomic_text) -> None:
        self.path, self.write = path, write
        lines = (path.read_text(encoding="utf-8") if text is None else text).split("\n")
        end = lines.index("---", 1)
        self.front: dict[str, str] = {}
        for line in lines[1:end]:
            k, _, v = line.partition(":")
            self.front[k.strip()] = v.strip()
        self.title = ""
        self.rows: list[list[str]] = []
        self.ledger: list[str] = []
        for line in lines[end + 1:]:
            if line.startswith("# "):
                self.title = line
            elif line.startswith("|"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if cells and cells[0].isdigit():
                    self.rows.append(cells)
            elif line.strip():
                self.ledger.append(line.rstrip())

    def row(self, n: int) -> list[str]:
        return self.rows[n - 1]

    def set(self, n: int, **cells: str) -> None:
        idx = {"status": 1, "attempt": 2, "spec": 3, "quality": 4, "security": 5, "open": 6, "commit": 7, "agent": 8}
        for k, v in cells.items():
            self.row(n)[idx[k]] = v

    def note(self, line: str) -> None:
        self.ledger.append(line)

    def save(self, **front: str) -> None:
        self.front.update(front)
        for stamped in (False, True):  # a save that changes nothing but the time writes nothing (a no-op rerun stays clean)
            if stamped:
                self.front["updated"] = now_iso()
            out = ["---"] + [f"{k}: {v}" for k, v in self.front.items()] + ["---", self.title, "",
                   "| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |",
                   "|---|---|---|---|---|---|---|---|---|"]
            out += ["| " + " | ".join(r) + " |" for r in self.rows]
            out += [""] + self.ledger + [""]
            if not stamped and self.path.exists() and self.path.read_text(encoding="utf-8") == "\n".join(out):
                return
        self.write(self.path, "\n".join(out))


# ---- harness ---------------------------------------------------------------------

class Harness:
    def __init__(self, name: str, repo: Path, core_root: Path, model: str | None, strong: str | None,
                 driver_cmd: str | None, log: Path, timeout: int, budget_usd: float | None,
                 checks: list[str] | None = None, effort: str | None = None,
                 strong_effort: str | None = None) -> None:
        self.name, self.repo, self.core_root = name, repo, core_root
        # Reasoning effort, as the CLI names it; None leaves the CLI's own default. Like the model,
        # the strong one applies to reviewers and the fix round that follows two failed rounds.
        # An explicit --model/--effort also sets the strong slot unless --strong-* names its own.
        self.cyber = None
        if name in ("claude", "codex"):
            policy = model_policy.load(repo)
            routine, escalation = (model_policy.resolve(role, name, policy=policy) for role in ("implementer", "escalation"))
            strong, strong_effort = strong or model or escalation["model"], strong_effort or effort or escalation["effort"]
            model, effort = model or routine["model"], effort or routine["effort"]
            self.cyber = model_policy.codex_cyber(policy=policy) if name == "codex" else None
        self.effort, self.strong_effort = effort, strong_effort or effort
        if name == GLM_CLI:
            model = model or model_policy.resolve("implementer", "glm", policy=model_policy.load(repo))["model"] or GLM_MODEL
        self.model, self.strong = model, strong or model
        self.driver_cmd = driver_cmd
        self.log = log
        self.run_outputs = None
        self.timeout, self.budget_usd = timeout, budget_usd
        self.cost_usd = 0.0
        self._usage_lock = threading.Lock()
        self._last = threading.local()
        self._profiles: bool | None = None

    def _claude_writer_tools(self, env):
        # Restricted file tools enforce checkout boundaries. Add a shell only on a host where
        # the CLI confirms a strict sandbox. The driver owns any checks that need that shell.
        settings = '{"sandbox":{"enabled":true,"failIfUnavailable":true,"allowUnsandboxedCommands":false,"excludedCommands":[]}}'
        command = [self.driver_cmd or "claude", "--restricted", "--settings", settings, "sandbox", "status"]
        try:
            status = sh(command, self.repo, env=dict(env, AT_TASK_ROLE="capability-check"), timeout=10)
            posture = json.loads(status.stdout) if not status.returncode else {}
        except (OSError, ValueError, subprocess.TimeoutExpired):
            posture = {}
        if (isinstance(posture, dict) and posture.get("enabled") is True and posture.get("strictMode") is True
                and not posture.get("unavailableReason")):
            return ["--restricted", "--tools", "Read,Glob,Grep,Edit,Write,Bash", "--allowedTools", "Bash",
                    "--settings", settings]
        return ["--restricted", "--tools", "Read,Glob,Grep,Edit,Write"]

    def _codex_tools(self, env):
        # MCP servers execute outside the command sandbox. Remove every configured server
        # from this role without changing the owner’s local configuration or hook trust.
        cmd = [self.driver_cmd or "codex", "mcp", "list", "--json"]
        try:
            proc = sh(cmd, self.repo, env=dict(env, AT_TASK_ROLE="capability-check"), timeout=10)
            servers = json.loads(proc.stdout)
            if proc.returncode or not isinstance(servers, list):
                raise ValueError()
            flags = []
            for server in servers:
                if server.get("enabled", True):
                    name = server["name"]
                    if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
                        raise ValueError()
                    flags.extend(["-c", f"mcp_servers.{name}.enabled=false"])
            return flags
        except (OSError, KeyError, TypeError, ValueError, subprocess.TimeoutExpired) as exc:
            raise DispatchError("Codex cannot verify the role’s tool capabilities; check codex mcp list --json") from exc

    def _codex_profiles(self) -> bool:
        """Whether this Codex CLI enforces permission profiles: the blind validator's sandbox probe, once per run."""
        if self._profiles is None:
            from run_watch import SESSION_ENV
            from task_blind import _probe
            env = {k: v for k, v in os.environ.items() if k not in SESSION_ENV}  # as for the Codex role itself
            try:
                with tempfile.TemporaryDirectory() as directory:
                    self._profiles = _probe(self, Path(directory), env) is None
            except OSError:
                self._profiles = False
        return self._profiles

    def dispatch_metadata(self) -> dict:
        return getattr(self._last, "usage", {}).copy()

    @property
    def supports_blind(self) -> bool:
        return self.name == "codex"

    def blind_blocker(self, public_interface: str | None) -> str | None:
        import task_blind
        return task_blind.preflight(self, public_interface)

    def ask_blind(self, *, criteria: str, public_interface: str) -> tuple[str, str | None]:
        import task_blind
        return task_blind.validate(self, criteria, public_interface)

    def _sh(self, role: str, cmd: list[str], *, env: dict[str, str], input: str | None = None,
            stdin=None, cwd: Path | None = None) -> subprocess.CompletedProcess:
        with _LIVE_LOCK:
            if _STOPPING.is_set():
                raise DispatchError(f"{role}: not started, the run is being stopped")
            p = subprocess.Popen(cmd, cwd=str(cwd or self.repo), env=env, text=True, start_new_session=True,
                                 stdin=subprocess.PIPE if input is not None else stdin,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            _LIVE.add(p)
        try:
            out, err = p.communicate(input, timeout=self.timeout)
        except subprocess.TimeoutExpired as exc:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.communicate()
            self.append_log(f"\n### {now_iso()} {role} TIMEOUT after {self.timeout}s\n")
            raise DispatchError(f"{role}: no reply within {self.timeout}s (--timeout); process killed") from exc
        finally:
            with _LIVE_LOCK:
                _LIVE.discard(p)
        return subprocess.CompletedProcess(cmd, p.returncode, out, err)

    def run(self, role: str, prompt: str, *, writable: bool, strong: bool = False,
            session: str | None = None, env: dict[str, str] | None = None) -> tuple[str, str | None]:
        """Dispatch one subagent; return (final message, session id or None)."""
        self._last.usage = {}
        if writable != (role in ("implementer", "execution-worker")) or role == "spec-validator":
            raise DispatchError(f"{role}: requested capability differs from the role contract")
        model = self.strong if strong else self.model
        effort = self.strong_effort if strong else self.effort
        system = card_body(self.core_root, role)
        run_env = dict(os.environ, AT_TASK_ROLE=role, **(env or {}))
        if self.name == "claude":
            other_session_env = ("CODEX_SESSION_ID", "CODEX_THREAD_ID")
        else:
            from run_watch import SESSION_ENV
            other_session_env = SESSION_ENV
        for key in other_session_env:
            run_env.pop(key, None)
        if self.name == GLM_CLI:
            return self._run_glm(role, prompt, writable, model, run_env)
        if self.name == "claude":
            # The prompt sits right after -p: --allowedTools/--disallowedTools are variadic and would
            # swallow a trailing positional as another tool name.
            cmd = [self.driver_cmd or "claude", "-p", prompt, "--output-format", "json",
                   "--append-system-prompt", system]
            if model:
                cmd += ["--model", model]
            if effort:
                cmd += ["--effort", effort]
            if writable:
                # Restrict tools even if the caller has broader local permissions.
                tools = self._claude_writer_tools(run_env)
                cmd += ["--permission-mode", "acceptEdits", *tools, "--strict-mcp-config", "--disable-slash-commands"]
                if "Bash" not in tools:
                    cmd[2] += "\nYour file tools are scoped to this checkout. Report executable checks for the execution worker to run."
            else:
                # A shell allowlist can still mutate tracked files through a test, git option or
                # inherited user permission. A reviewer requests executable checks from the worker.
                cmd += ["--permission-mode", "dontAsk", "--tools", "Read,Glob,Grep",
                        "--strict-mcp-config", "--disable-slash-commands"]
            if self.budget_usd:
                cmd += ["--max-budget-usd", str(self.budget_usd)]
            if session:
                cmd += ["--resume", session]
            proc = self._sh(role, cmd, env=run_env, stdin=subprocess.DEVNULL)  # -p waits 3 s on an open stdin
            self._log(role, cmd, proc)
            ambiguous = False

            def result_object(pairs):
                nonlocal ambiguous
                obj = dict(pairs)
                ambiguous |= len(obj) != len(pairs)
                return obj

            def result_float(raw):
                number = float(raw)
                if number == 0 and re.search(r"[1-9]", raw.lower().partition("e")[0]):
                    return None  # An unrepresentable price is distinct from a reported zero.
                return number

            try:
                data = json.loads(proc.stdout, object_pairs_hook=result_object,
                                  parse_int=lambda s: int(s) if len(s) <= 309 else None, parse_float=result_float)
            except (ValueError, RecursionError):
                data = None
            unique_result = not ambiguous
            if isinstance(data, list):
                results = [d for d in data if isinstance(d, dict) and d.get("type") == "result"]
                unique_result &= len(results) == 1
                data = results[-1] if results else (data[-1] if data else {})
            if unique_result and isinstance(data, dict) and data.get("type") == "result":
                from task_usage import THREAD
                observed = data.get("session_id")
                if isinstance(observed, str) and THREAD.fullmatch(observed) and (not session or session == observed):
                    self._last.usage.update(claude_session_id=observed, dispatch_cwd=str(self.repo.resolve()))
            if proc.returncode != 0:
                raise DispatchError(f"{role}: claude exited {proc.returncode}: {self._failure_reason(proc.stderr)}")
            if not isinstance(data, dict):
                return proc.stdout, None
            models = data.get("modelUsage")
            if isinstance(models, dict) and len(models) == 1:
                effective, details = next(iter(models.items()))
                if isinstance(details, dict) and data.get("model", effective) == effective:
                    self._last.usage["effective_model"] = effective
            if isinstance(data.get("effort"), str):
                self._last.usage["effective_effort"] = data["effort"]
            cost = evidence.reported_cost(data.get("total_cost_usd")) if unique_result else None
            if cost is not None:
                self._last.usage["cost_usd"] = cost
                with self._usage_lock:
                    self.cost_usd += float(cost)
                    with self.log.open("a", encoding="utf-8") as fh:
                        fh.write(f"cost: ${cost:.4f} (run total ${self.cost_usd:.4f})\n")
            return str(data.get("result", "")), data.get("session_id")
        # codex
        out_file = self.log.parent / f"last-message-{role}-{uuid.uuid4().hex[:8]}.txt"  # parallel reviewers share a role
        # Retain the owner's persisted hook trust. The filesystem sandbox and denied escalation
        # apply independently of hook availability. Workers have no reason to launch other agents.
        scratch = None
        if writable:
            sandbox = ["--sandbox", "workspace-write"]
        elif not self._codex_profiles():
            sandbox = ["--sandbox", "read-only"]  # a CLI without profiles could ignore them and run unsandboxed
        else:
            # A read-only role still runs tests: a permission profile with everything readable and only this per-run
            # directory writable. No --sandbox flag: it would override the profile. The random name keeps an owner's
            # own [permissions.*] table from merging into it.
            scratch = os.path.realpath(tempfile.mkdtemp(prefix="at-scratch-"))
            profile = f"at-review-{uuid.uuid4().hex[:12]}"
            sandbox = ["-c", f'default_permissions="{profile}"',
                       "-c", f'permissions.{profile}.filesystem={{":root"="read",{json.dumps(scratch)}="write"}}',
                       "-c", f"permissions.{profile}.network.enabled=false"]
            run_env.update(TMPDIR=scratch, PYTHONDONTWRITEBYTECODE="1",
                           PYTEST_ADDOPTS=f'{run_env.get("PYTEST_ADDOPTS", "")} -p no:cacheprovider'.strip())
        try:
            return self._run_codex(role, system + "\n\n---\n\n" + prompt, sandbox, model, effort, out_file, run_env)
        finally:
            if scratch:
                shutil.rmtree(scratch, ignore_errors=True)

    def _run_codex(self, role: str, prompt: str, sandbox: list[str], model: str | None, effort: str | None,
                   out_file: Path, run_env: dict[str, str]) -> tuple[str, None]:
        dispatch_cwd = str(self.repo.resolve())
        cmd = [self.driver_cmd or "codex", "exec", "-C", dispatch_cwd,
               *sandbox, "-c", 'approval_policy="never"',
               "--ignore-rules", "--disable", "apps", "--disable", "multi_agent", "--disable", "multi_agent_v2",
               "-c", "sandbox_workspace_write.writable_roots=[]", *self._codex_tools(run_env), "-o", str(out_file)]
        cmd += ["-m", model] if model else []
        if effort:
            cmd += ["-c", f'model_reasoning_effort="{effort}"']
        cmd += ["--cyber-access-program", self.cyber, "-"] if self.cyber else ["-"]
        proc = self._sh(role, cmd, input=prompt, env=run_env)
        self._log(role, cmd, proc)
        # Only the delimited startup banner identifies the provider thread. A response
        # can repeat the same labels in its text. Preserve the link even on a failed exit.
        preamble, _, rest = proc.stderr.partition("\n--------\n")
        header, closed, _ = rest.partition("\n--------\n")
        if closed and re.search(r"^OpenAI Codex v[\w.-]+\s*\Z", preamble, re.M):
            thread = re.search(r"^session id: ([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$", header, re.M)
            if thread:
                self._last.usage.update(codex_thread_id=thread[1], dispatch_cwd=dispatch_cwd)
        if proc.returncode != 0:
            raise DispatchError(f"{role}: codex exited {proc.returncode}: {self._failure_reason(proc.stderr)}")
        for label, field in (("model", "effective_model"), ("reasoning effort", "effective_effort")):
            match = re.search(rf"^{label}: ([\w.-]+)$", header, re.M)
            if match:
                self._last.usage[field] = match[1]
        message = proc.stdout
        if out_file.exists():
            message = out_file.read_text(encoding="utf-8")
            out_file.unlink()
        return message, None

    def _run_glm(self, role: str, prompt: str, writable: bool, model: str | None,
                 env: dict[str, str]) -> tuple[str, None]:
        """One `oc-glm run`. Failure is a non-zero exit, a denied tool call (`auto-rejecting` on stderr: the
        session went on without that step) or an empty final text; a rate or quota limit also starts a cooldown."""
        if until := glm_cooling(self.repo):
            raise DispatchError(f"{role}: {GLM_CLI} is cooling down after a rate or quota limit until {until}")
        for key in GLM_KEY_ENV:
            env.pop(key, None)
        env.update(OPENCODE_DISABLE_PROJECT_CONFIG="1", OPENCODE_PERMISSION=json.dumps(GLM_PERMISSION[writable]))
        agent = "implementer" if writable else "reviewer"
        if role != agent:  # only these two agents are synced; another read-only role sends its card in the prompt
            prompt = card_body(self.core_root, role) + "\n\n---\n\n" + prompt
        dispatch_cwd = str(self.repo.resolve())
        cmd = [self.driver_cmd or GLM_CLI, "run", "--format", "json", "--dir", dispatch_cwd,
               "-m", f"{GLM_PROVIDER}/{model or GLM_MODEL}", "--agent", agent, prompt]
        proc = self._sh(role, cmd, env=env, stdin=subprocess.DEVNULL)
        self._log(role, [*cmd[:-1], "<omitted>"], proc)
        text, tokens, session, errors = glm_events(proc.stdout or "")
        if session:
            self._last.usage.update(opencode_session_id=session, dispatch_cwd=dispatch_cwd)
        if tokens:
            self._last.usage["tokens"] = tokens
        stderr = proc.stderr or ""
        if proc.returncode != 0 or not text.strip():
            if any(hint in (stderr + "\n".join(errors)).casefold() for hint in GLM_QUOTA_HINTS):
                until = datetime.fromtimestamp(datetime.now().timestamp() + GLM_COOLDOWN_SECONDS).replace(microsecond=0)
                if marker := glm_cooldown_file(self.repo):
                    marker.parent.mkdir(parents=True, exist_ok=True)
                    marker.write_text(until.isoformat() + "\n", encoding="utf-8")
                self.append_log(f"{GLM_CLI}: rate or quota limit; cooldown until {until.isoformat()}\n")
                raise DispatchError(f"{role}: {GLM_CLI} hit a rate or quota limit; cooling down until {until.isoformat()}")
            if proc.returncode != 0:
                raise DispatchError(f"{role}: {GLM_CLI} exited {proc.returncode}: {self._failure_reason(stderr)}")
        if any("auto-rejecting" in line for line in stderr.splitlines()):
            self.append_log(f"{GLM_CLI}: a tool call was denied (auto-rejecting)\n")
            raise DispatchError(f"{role}: {GLM_CLI} had a tool call denied; its result is incomplete")
        if not text.strip():
            raise DispatchError(f"{role}: {GLM_CLI} returned an empty reply")
        return text, None

    def label(self) -> str:
        """`claude`, or `claude, model sonnet/opus, effort low/high` when the run set any (routine/strong).

        Models and efforts default to the model policy; Codex names its cyber access program when one is set."""
        def pair(routine: str | None, strong: str | None) -> str:
            return routine or "default" if routine == strong else f"{routine or 'default'}/{strong or 'default'}"
        model, strong = self.model, self.strong
        parts = [self.name]
        if model or strong:
            parts.append(f"model {pair(model, strong)}")
        if self.effort or self.strong_effort:
            parts.append(f"effort {pair(self.effort, self.strong_effort)}")
        if self.cyber:
            parts.append(f"cyber {self.cyber}")
        return ", ".join(parts)

    @staticmethod
    def _failure_reason(stderr: str) -> str:
        # CLI stderr can include the complete prompt, tool output and provider diagnostics.
        # Only known categories travel in committed dispatch receipts.
        message = stderr.casefold()
        for keys, reason in ((("not logged in", "unauthorized", "authentication"), "provider login required"),
                             (("rate limit", "quota"), "provider rate or quota limit"),
                             (("sandbox", "bubblewrap"), "check local sandbox capabilities"),
                             (("unknown option", "unexpected argument"), "check installed CLI version")):
            if any(key in message for key in keys):
                return reason
        return "check the provider CLI in this checkout"

    def _log(self, role: str, cmd: list[str], proc: subprocess.CompletedProcess) -> None:
        # Logs are portable run artifacts. Prompts, role bodies and raw model stderr stay private.
        hidden_after = {"-p", "--append-system-prompt", "--resume"}
        shown = [("<omitted>" if i and cmd[i - 1] in hidden_after else c) for i, c in enumerate(cmd)]
        message = f"\n### {now_iso()} {role} rc={proc.returncode}\n$ {' '.join(shown)}\n"
        if proc.returncode:
            message += self._failure_reason(proc.stderr) + "\n"
        self.append_log(message)

    def append_log(self, message):
        if self.run_outputs and (self.log.relative_to(self.repo).as_posix() in self.run_outputs.files
                                 or self.log.exists() or self.log.is_symlink()):
            self.run_outputs.verify_file(self.log)
        with self.log.open("a", encoding="utf-8") as fh:
            fh.write(message)
        if self.run_outputs:
            self.run_outputs.record(self.log)


# ---- prompts ---------------------------------------------------------------------

def implementer_prompt(runs_rel: str, n: int, project: str, round_no: int = 0, strong: bool = False,
                       structural: str | None = None) -> str:
    """`structural` names the file(s) two fix rounds each grew: a third round, where a review policy allows one,
    then restructures instead of adding one more guard (the execute-plan structural-round rule)."""
    base = f"{runs_rel}/phase-{n}"
    head = ""
    if round_no:
        head = (f"Fix round {round_no} for phase {n}.\n"
                f"Open findings: {base}/findings-{round_no}.md — address every numbered item, nothing else.\n"
                f"What was already done: {base}/report.md (append a '## Fix round {round_no}' section to it).\n"
                "Prefer a fix that restructures or deletes over one that adds a flag, ref, effect, lock or retry; "
                "if you add one anyway, say in the report why the structure cannot absorb it.\n")
        if structural:
            head = (f"Two fix rounds each added code to {structural}. Do not add another guard. Restructure so the "
                    f"findings in {base}/findings-{round_no}.md hold by construction (fewer effects, flags and refs), "
                    "keep every test green, and report the before/after size line.\n") + head
        elif strong:
            head = ("A prior implementer attempted this phase twice; you own it now. Read the brief and the "
                    "findings file fresh; do not trust the earlier report sections.\n") + head
    return (f"{head}Project: {project}\n"
            f"Brief: {base}/brief.md — read this first; it is your full context.\n"
            f"Report path: {base}/report.md\n"
            "Scope fence: only what the brief's phase requires. Do not commit or stage. Do not spawn subagents. "
            "Do not read AGENTS.md, CLAUDE.md, or other skills. Honour the Interface:/Ruling: lines in the brief.\n"
            "Start the report with a ## Test plan before writing code (see the brief's Report contract).\n"
            f"{CHECK_SCOPE}\n"
            "Reply with at most 15 lines ending in the ## Status: block (DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED).")


# One rung of the test-scope ladder (execute-plan step 9) and the long-command rule. A subagent's foreground command
# is moved to the background after 180 seconds and it then rarely learns that the command ended; hence two minutes.
CHECK_SCOPE = ("Run the checks named in the brief and the tests of the files you touched, and record real output in the report. "
               "Do not run the whole test suite: the execution worker runs it once per task, in the final round, or before the commit only for a `Suite: required` phase. "
               "Do not start a command you expect to run longer than two minutes: name it in your reply and the execution worker runs it.")
SIZE_SEVERITY = "An unjustified fixture or test-ratio flag is critical (FAIL), stricter than a code flag: bulk data growth has no logic to review."
TEST_REDUNDANCY = ("Also flag tests asserting one behaviour at several layers, and fixtures holding derived or copied data; "
                   "every new or changed test must map to a Test plan row.")


def reviewer_prompt(runs_rel: str, n: int, stage: str, base_rev: str, round_no: int = 0) -> str:
    base = f"{runs_rel}/phase-{n}"
    suffix = "" if stage == "both" else f"-{stage}"
    report = f"{base}/re-review-{round_no}{suffix}.md" if round_no else f"{base}/review{suffix}.md"
    if round_no:
        return (f"Stage: {stage}\nRe-review round {round_no}: resolve each open item in {base}/findings-{round_no}.md.\n"
                f"Diff: {base}/fix-{round_no}.patch (actual repair delta).\n"
                f"Size: {base}/size-fix-{round_no}.md. Read {base}/brief.md only for a disputed acceptance criterion.\n"
                "Retain the {F-id} of each unresolved item even when wording or its line number changes. Identify the "
                "criterion or invariant, failing behavior and affected path. Admit a new blocking finding "
                "only for a critical regression on a realistic input or an unmet acceptance criterion (name it). "
                "List unrelated suggestions separately as advisory. Scope fence: read-only.\n"
                f"Your reply is saved to {report}: ## Status / ## Verdict / ## Findings, numbered [C|I|M] (diff|adjacent|pre-existing) findings and evidence.")
    scope = ""
    if stage == "both":
        scope += ("You are the only reviewer of this phase: give a verdict per item of the phase checklist first "
                  "(met / not met, one line each), then the quality findings.\n")
    if stage == "spec":
        scope += "Also report quality findings in the diff: clarity, duplication, simplicity.\n"
    if stage == "quality":
        scope += ("You are the second reviewer of this phase: the spec reviewer judges the checklist, you hunt for what "
                  "breaks: failure paths, callers of changed code, and tests that still pass with the fix reverted. "
                  "Give each distinct failing input as its own finding.\n")
    size = ""
    if stage in ("quality", "both"):
        size = (f"Size: {base}/size.md — each flagged file, fixture or test-ratio flag needs a reason in the checklist, a "
                "finding or the report; unexplained growth is a finding, and a file that grew in a phase meant to shrink "
                f"it is critical. {SIZE_SEVERITY} {TEST_REDUNDANCY}\n")
        if round_no:
            size += (f"Fix size: {base}/size-fix-{round_no}.md — say whether the fix removed or added code, and flag a "
                     "guard added where a structural change was available.\n")
    return (f"Stage: {stage}\n{scope}"
            f"Brief: {base}/brief.md — judge this phase by its own checklist under '## This phase'; the task-wide "
            "acceptance criteria are context and are verified after the last phase, so an unmet task-wide criterion "
            "that belongs to a later phase is not a finding here.\n"
            f"Diff: {base}/diff.patch (BASE {base_rev} → working tree)\n{size}"
            f"Implementer report: {base}/report.md — treat its claims as unverified.\n"
            "Scope fence: read-only; do not edit files. Run tests only to check a specific doubt.\n"
            f"Your reply is the report (it is saved to {report}): the ## Status / ## Verdict / ## Findings block first, "
            "each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines.")


def security_prompt(runs_rel: str, n: int, base_rev: str) -> str:
    base = f"{runs_rel}/phase-{n}"
    return (f"Surface: the orchestrator flagged this phase for a security audit.\n"
            f"Brief: {base}/brief.md\nDiff: {base}/diff.patch (BASE {base_rev} → working tree)\n"
            "Scope fence: read-only; do not edit files.\n"
            f"Your reply is the audit (it is saved to {base}/review-security.md): the ## Status / ## Verdict / ## Findings "
            "block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then the detail; at most 40 lines.")


SIMPLICITY_SCOPE = ("Judge only avoidable complexity: duplicated wiring, guards coordinating other guards, abstractions "
                    "with one caller, files that grew in a phase meant to shrink them, one behaviour tested at several "
                    "layers, near-duplicate cases, fixtures that copy derived data. Tag each finding delete | shrink | "
                    "reuse | yagni. Verdict FAIL when a flagged file, fixture or test ratio has no justification in the "
                    "task file, the run ledger or the reports, or when the code net exceeds a Shape: line the plan states.\n")


CONSEQUENCES = (
    'Consequence checklist: each item is answered in `## Evidence` as one line, or `n/a: <why>`:\n'
    '1. every caller of a function whose signature, return values or errors changed;\n'
    '2. the full behaviour of helpers the change starts relying on (fallthrough and default branches);\n'
    '3. every newly reachable path: what it writes, publishes, logs;\n'
    '4. other paths in the same flow that can break the same invariant;\n'
    '5. failure paths: what is logged or persisted, before or after redaction;\n'
    '6. each new check or test: name the input that makes it fail for the bug class.\n'
    'A consequence that breaks an invariant or loses data or evidence is critical.\n'
)

# Two fixed lines of every whole-change review brief (final_prompt here, `at peer brief` in peer.py).
RELEVANCE = ("Relevance: name every changed file or hunk that the goal and the acceptance criteria do not need. Each is "
             "one [I] finding with origin (diff); do not review it further.\n")
REPRODUCE = ("A [C] finding needs a reproducing input: the command, call or data that shows the failure. Without one, "
             "report it as [I].\n")

FINAL_CRITERIA = ("Acceptance: every accepted spec source and plan criterion is met; required checks pass and are meaningful; "
                  "phase commits are scoped, with no unrelated cleanup; no blocking regression, security or maintainability problem remains.\n")


def final_prompt(runs_rel: str, k: int | str, base_rev: str, task_rel: str, simplicity: bool = False) -> str:
    """k = 1 | 2 (Stage: both) or 'simplicity' (the third reviewer in large mode); `simplicity=True` folds the
    simplicity judgement into a Stage: both reviewer (small mode)."""
    stage = "simplicity" if k == "simplicity" else "both"
    extra = SIMPLICITY_SCOPE if k == "simplicity" else ("Also give the simplicity judgement: " + SIMPLICITY_SCOPE if simplicity else "")
    return (f"Stage: {stage}\nTask description: Review the completed execution of this approved plan as a whole.\n{extra}"
            f"Context: {task_rel}, {runs_rel}/state.md (Ruling: lines are decisions, not defects), "
            f"git diff {base_rev}..HEAD.\nSize: {runs_rel}/size.md (whole run; Flagged: lines need a reason, including fixture and "
            f"test-ratio flags. {SIZE_SEVERITY} Redundant tests across layers are findings). Make one pass across all "
            "phases for tests duplicated between phases and fixtures duplicating each other; findings go into the one fix wave.\n"
            f"{'' if k == 'simplicity' else FINAL_CRITERIA + RELEVANCE + REPRODUCE}"
            f"{'' if k == 'simplicity' else CONSEQUENCES}"
            "Scope fence: read-only; do not edit files.\n"
            f"Your reply is the review (it is saved to {runs_rel}/final-review-{k}.md): the ## Status / ## Verdict / "
            "## Findings block first, then ## Evidence; at most 40 lines.")


# ---- parsing replies -------------------------------------------------------------

def parse_status(message: str) -> str:
    m = STATUS_RE.findall(message)
    return m[-1] if m else "MISSING"


def parse_verdict(message: str) -> str:
    m = VERDICT_RE.findall(message)
    return m[-1] if m else "FAIL"


def findings(message: str) -> list[tuple[str, str]]:
    """(C|I|M, text) per numbered finding line; `[P1]`..`[P3]` map to C, I, M."""
    return [(P_SEVERITY.get(tag, tag), text) for tag, text in FINDING_RE.findall(message)]


def origin(text: str) -> str:
    """`diff`, `adjacent` or `pre-existing` from one finding's text (as `findings()` returns it); untagged is `diff`."""
    m = ORIGIN_RE.match(text)
    return m[1].lower() if m else "diff"


def finding_id(text: str) -> str:
    """The stable `F-` id of a finding; the origin tag is dropped first, so retagging a finding keeps its id."""
    m = re.match(r"(\{F-[0-9a-f]{12}\}\s*)?\((?:diff|adjacent|pre-existing)\)\s*", text, re.I)
    return evidence.finding_id((m[1] or "") + text[m.end():] if m else text)


def is_blocking(severity: str, text: str) -> bool:
    """Blocking = (critical | unmet acceptance criterion | failed check) AND origin `diff`; the rest is a follow-up."""
    return origin(text) == "diff" and (severity == "C" or bool(BLOCKING_RE.search(text)))


def findings_header(message: str) -> tuple[int, dict[str, int]] | None:
    """(count, {"C": n, ...}) from the one `## Findings: N (C:x I:y M:z)` line; {} counts when the detail is not exactly that, None when absent or repeated."""
    m = FINDINGS_HEADER_RE.findall(message)
    if not m:
        return None
    if len(m) > 1:  # two headers: which one counts is a choice a reply should not leave open
        return None
    count, detail, rest = m[0]
    pairs = re.findall(r"([CIM]):\s*(\d+)", detail)
    clean = (not rest.strip() and re.fullmatch(r"(?:\s*[CIM]:\s*\d+\s*,?)*\s*", detail)
             and len({k for k, _ in pairs}) == len(pairs))
    return int(count), {k: int(v) for k, v in pairs} if clean else {}


# ---- task file updates -----------------------------------------------------------

def tick_phase(task_path: Path, n: int, entry: str) -> None:
    lines = task_path.read_text(encoding="utf-8").split("\n")
    count = 0
    inphase = False
    stamp = now_iso()
    for i, line in enumerate(lines):
        if line.startswith("#### "):
            count += 1
            inphase = count == n
            continue
        if line.startswith("#") or line.strip() == "---":
            inphase = False
        if inphase and line.lstrip().startswith("- [ ]"):
            lines[i] = line.replace("- [ ]", "- [x]", 1)
        low = line.lower()
        if low.startswith("| updated ") or low.startswith("| last executed "):
            cells = line.split("|")
            cells[2] = f" {stamp} "
            lines[i] = "|".join(cells)
    headings = [(i, s.strip().casefold()) for i, s in enumerate(lines) if s.startswith("## ")]
    start = next((i for i, title in headings if title == "## execution log"), None)
    if start is None:
        at = next((i for i, title in headings if title in ("## completion harvest", "## completion summary")), len(lines))
        prefix = ["", "## Execution log", ""]
    else:
        at = next((i for i, _ in headings if i > start), len(lines))
        prefix = [""]
    while at > 0 and lines[at - 1].strip() in ("", "---"):
        at -= 1
    lines[at:at] = prefix + entry.split("\n") + [""]
    task_path.write_text("\n".join(lines), encoding="utf-8")


def tick_acceptance(task_path: Path, entry: str) -> None:
    """After a passing final review: tick the task-wide acceptance criteria and log it."""
    lines = task_path.read_text(encoding="utf-8").split("\n")
    inside = False
    for i, line in enumerate(lines):
        if line.startswith("### "):
            inside = line[4:].strip().lower() == "acceptance criteria"
        elif line.startswith("#") or line.strip() == "---":
            inside = False
        elif inside and line.lstrip().startswith("- [ ]"):
            lines[i] = line.replace("- [ ]", "- [x]", 1)
    task_path.write_text("\n".join(lines), encoding="utf-8")
    tick_phase(task_path, 0, entry)  # phase 0 ticks nothing; appends the entry and stamps the dates


# ---- the loop --------------------------------------------------------------------

@dataclass
class PhaseCtx:
    """What one phase hands from step to step (the step table sits above `Runner.phase_precheck`)."""
    n: int
    pdir: Path | None = None
    checkpoint_path: Path | None = None
    gate: dict = field(default_factory=dict)
    gate_name: str = ""
    initial_policy: dict = field(default_factory=dict)
    limit: int = 0
    cap: int = 0
    changed_candidate: bool = False
    base: str = ""
    dispatch_head: str = ""
    session: str | None = None
    verdicts: dict = field(default_factory=dict)
    decision: str = ""
    checks: list = field(default_factory=list)
    summary: str = ""
    size: str = ""
    record_checks: bool = False
    entry: str = ""
    kind: str = "feat"  # commit type, subject text and `Why:` line: `at task phase commit` sets them
    title: str = ""
    why: str = ""


class Runner:
    def __init__(self, args: argparse.Namespace, repo: Path, core_root: Path, tasks_scripts: Path) -> None:
        sys.path.insert(0, str(tasks_scripts))
        import task_brief  # noqa: E402  (agents-tasks skill script)
        self.tb = task_brief
        self.args, self.repo, self.core_root = args, repo, core_root
        self.objective_repo = repo
        self.park_questions: dict[int, tuple[str, str]] = {}  # phase -> (question, decide|owner-only) for set_aside
        self.task = task_brief.load_task(repo, args.task_id)
        self.runs = repo / task_brief.RUNS_DIR / self.task.taskid
        self.runs_rel = self.runs.relative_to(repo).as_posix()
        self.task_rel = self.task.path.relative_to(repo).as_posix()
        self.runs.mkdir(parents=True, exist_ok=True)
        self.provider_profile = None
        self.run_outputs = None
        native = args.harness
        if "Maintenance providers" in self.task.meta and not getattr(args, "explicit_harness", bool(native)):
            native = "codex"
        self.harness = Harness(native, repo, core_root, args.model, args.strong_model,
                               args.driver_cmd, self.runs / "driver.log", args.timeout, args.budget_usd,
                               args.check, effort=args.effort, strong_effort=args.strong_effort)
        # Opt-in implementer backend (`--harness oc-glm`): implementers try it first and fall back to the native
        # harness, which keeps every review. An absent binary only skips it.
        self.worker = None
        if getattr(args, "worker", None):
            if shutil.which(args.worker):
                self.worker = Harness(args.worker, repo, core_root, None, None, None, self.runs / "driver.log",
                                      args.timeout, None)
            else:
                self.say(f"{args.worker} is not on PATH; implementers run on {native}")
        self.project = args.project or f"{repo.name}; checks: {', '.join(args.check) or 'none configured'}"
        self.lock = self.runs / "lock"
        self.done_rows = DONE + (("reviewing",) if args.no_commit else ())  # what satisfies an `After:` line
        # The cap rule comes only from the command line: the task file is writable by the implementers this driver dispatches.
        self.unattended = "unattended" in [v.strip().lower() for v in self.task.meta.get("Execution", "").split(",")]
        self.cap_continue = self.unattended and args.at_review_cap == "continue"
        self.reports_rel = f"{self.runs.parent.parent.relative_to(repo).as_posix()}/_reports"  # `at task report` writes here
        self.ledger_script = tasks_scripts / "sync_todo_ledgers.py"
        self.done = False  # set when the run ends with every row committed
        self.tasks_scripts = tasks_scripts
        tm = self.runs.parent.parent  # docs/tasks_manager; the files sync_todo_ledgers.py generates (its docstring)
        self.ledger_outputs = [tm / "_active.md", tm / "_done.md", repo / "docs/areas"]
        # A lane Runner (lib/task_lanes.py) works in its own worktree on branch `self.lane`: it commits code only,
        # leaves the task file and the bookkeeping to the integration checkout, and hands back its Execution-log
        # entry and the full SHA of its commit.
        self.lane, self.lane_entry, self.commit_sha = "", "", ""
        self.lanes = 1

    # -- lock: one driver (or orchestrator) per run directory
    def acquire_lock(self) -> None:
        self.owner = task_objective.locked(self.runs, nonblocking=True)
        try:
            self.owner.__enter__()
        except BlockingIOError as exc:
            raise RunError("run in progress; wait for its execution worker") from exc
        try:
            if self.lock.exists():
                fields = self.lock.read_text(encoding="utf-8").split() + ["?", "?", "?"]
                pid, host, started = fields[:3]
                if host == os.uname().nodename and pid.isdigit() and _pid_alive(int(pid)):
                    raise RunError(f"run in progress (pid {pid} on {host} since {started})")
                if host != os.uname().nodename and not self.args.force_unlock:
                    raise RunError(f"cannot confirm lock owner on host {host}; verify it stopped before --force-unlock")
                self.say(f"replacing stale lock (pid {pid} on {host})")
            self.lock_token = f"{os.getpid()} {os.uname().nodename} {now_iso()} {uuid.uuid4().hex}\n"
            task_objective.atomic_text(self.lock, self.lock_token)
        except BaseException:
            self.owner.__exit__(None, None, None)
            raise

    def release_lock(self) -> None:
        try:
            if self.lock.exists() and self.lock.read_text(encoding="utf-8") == self.lock_token:
                self.lock.unlink()
        finally:
            self.owner.__exit__(None, None, None)

    # -- helpers
    def say(self, msg: str) -> None:
        print(f"at task run: {msg}", flush=True)  # a run logged to a file shows progress, and keeps it if killed

    def git(self, *a: str) -> subprocess.CompletedProcess:
        return sh(["git", *a], self.repo)

    def head(self) -> str:
        return self.git("rev-parse", "--short", "HEAD").stdout.strip()

    def must_not_have_committed(self, n: int, base: str) -> None:
        """An implementer that commits puts unreviewed work into history, where neither the stash nor a parked row undoes it."""
        if (head := self.head()) != base:
            raise RunError(f"phase {n}: HEAD moved from {base} to {head} during the implementer dispatch (implementers must not "
                           f"commit); inspect it, undo with `git reset --soft {base}`, then rerun")

    def record_output(self, path):
        if self.run_outputs:
            self.run_outputs.record(path)

    def write_output(self, path, text):
        task_objective.atomic_text(path, text)
        self.record_output(path)

    def write_record(self, path, record):
        task_objective.write_json(path, record)
        self.record_output(path)

    def dispatch(self, role: str, prompt: str, *, writable: bool, strong: bool = False,
                 session: str | None = None, stage: str = "", phase: int = 0,
                 key=None, peer_cli: str | None = None) -> tuple[str, str | None]:
        directory = self.runs / (f"phase-{phase}" if phase else "final") / "dispatches"
        if key is None:
            key = str(uuid.uuid4())  # independent wave dispatch; its parent owns the integration checkpoint
        model = self.harness.strong if strong else self.harness.model
        effort = self.harness.strong_effort if strong else self.harness.effort
        metadata = None if peer_cli else getattr(self.harness, "dispatch_metadata", None)
        peer_usage = None
        if self.provider_profile and peer_cli == "claude" and stage == "final-peer":
            peer_usage = {}
            metadata = peer_usage.copy
            model = effort = None  # The peer selects its own configuration.

        def invoke():
            if peer_cli:
                return self.peer_review(prompt, directory, key, "phase" if phase else "final", peer_usage)
            if self.provider_profile and writable:
                import task_provider_profile
                before = task_provider_profile.writer_bookkeeping(self, phase)
            reply = self.harness.run(role, prompt, writable=writable, strong=strong, session=session,
                                     env={"AT_TASK_STAGE": stage, "AT_TASK_PHASE": str(phase)})
            if self.provider_profile and writable and task_provider_profile.writer_bookkeeping(self, phase) != before:
                raise RunError("maintenance worker changed driver-owned bookkeeping")
            if self.provider_profile and writable and phase:
                report = self.runs / f"phase-{phase}" / "report.md"
                if report.is_file():
                    self.record_output(report)
            return reply
        if role == "implementer" and self.worker and not peer_cli:
            done = self.worker_dispatch(directory, key, prompt, stage, phase)
            if done:
                return done
            prompt += GLM_FALLBACK

        def recorded(attempt):
            if self.provider_profile:
                import task_provider_profile
                task_provider_profile.check_dispatch(self, role, stage, phase, writable, peer_cli)
            result = evidence.dispatch(directory, [key, role, stage, phase, attempt], invoke, role=role,
                                     provider=peer_cli or self.harness.name, stage=stage or "implementation", phase=phase, session=session,
                                     model=model, effort=effort, metadata=metadata, save=self.write_record)
            if self.run_outputs:
                self.run_outputs.verify()
            return result
        try:
            reply, returned = recorded("dispatch")
            if role in ("reviewer", "security-auditor") and not peer_cli and (
                parse_status(reply) == "MISSING" or not VERDICT_RE.search(reply)
            ):
                prompt = STATUS_REMINDER + "For a review, also supply exactly one ## Verdict: PASS | FAIL.\n" + prompt
                session = returned if self.harness.name == "claude" else None
                reply, returned = recorded("format")
            return reply, returned
        except ValueError as exc:
            raise RunError(str(exc)) from exc

    def worker_dispatch(self, directory, key, prompt, stage, phase):
        """The implementer reply from the opt-in worker, or None after a `Decision:` to use the native harness.

        Its receipt is its own (provider oc-glm); a failed one makes every rerun of that dispatch go native."""
        identity = [key, "implementer", stage, phase, self.worker.name]
        old = task_objective.read_json(directory / (evidence.digest(identity) + ".json"))
        if old and old.get("status") == "failed":
            return None
        try:
            return evidence.dispatch(
                directory, identity,
                lambda: self.worker.run("implementer", prompt, writable=True,
                                        env={"AT_TASK_STAGE": stage, "AT_TASK_PHASE": str(phase)}),
                role="implementer", provider=self.worker.name, stage=stage or "implementation", phase=phase,
                model=self.worker.model, metadata=self.worker.dispatch_metadata, save=self.write_record)
        except DispatchError as exc:
            line = f"Decision: implementer falls back from {self.worker.name} to {self.harness.name}: {exc}"
            self.say(line)
            self.harness.append_log(line + "\n")
            return None
        except ValueError as exc:
            raise RunError(str(exc)) from exc

    def implementer_label(self) -> str:
        return f"{self.worker.name}, fallback {self.harness.name}" if self.worker else self.harness.name

    def peer_review(self, prompt, directory, key, gate, usage=None):
        brief = directory / f"peer-{evidence.digest(key)}.md"
        out = brief.with_suffix(".reply")
        self.write_output(brief, prompt)
        cmd = [str(self.core_root / "bin/at"), "peer", "run", "--from", self.harness.name,
               "--role", "reviewer", "--gate", gate, "--brief", str(brief), "--out", str(out)]
        def call(seconds):
            limit = ["--timeout", str(seconds)] if seconds is not None else []
            if usage is None:
                return sh([*cmd, *limit], self.repo)
            # Anonymous regular file: no peer-writable checkout path and no pipe capacity limit.
            with tempfile.TemporaryFile() as channel:
                fd = channel.fileno()
                proc = sh([*cmd, *limit, "--task-budget-usd", str(self.harness.budget_usd), "--usage-fd", str(fd)],
                          self.repo, pass_fds=(fd,))
                if proc.returncode == 0:
                    usage.update(evidence.read_peer_usage(channel, self.repo))
                return proc

        seconds = None if usage is None else self.harness.timeout
        proc = call(seconds)
        if proc.returncode == 7:  # peer.RETRY_NOW: the first timeout of a required gate; retry once with twice the time
            proc = call(2 * (900 if seconds is None else seconds))
        if proc.returncode or not out.is_file():
            raise DispatchError(f"peer unavailable: {last_output_line(proc)}")
        self.record_output(out)
        return out.read_text(encoding="utf-8"), None

    def policy(self, state, gate, paths=None):
        import review_policy
        try:
            decision = review_policy.resolve(self.repo, code_rev=state.front.get("code_policy_rev") or state.front["base_rev"], gate=gate,
                                             paths=paths, caller=self.harness.name)
        except review_policy.PolicyError as exc:
            raise RunError(str(exc)) from exc
        if blockers := decision["blockers"]:
            raise RunError("; ".join(blockers))
        if self.provider_profile and gate == "phase" and decision["providers"]:
            raise RunError("maintenance phase requires a peer review incompatible with Codex-only intermediate work")
        return decision

    def criteria_digest(self):
        return evidence.criteria_digest(self.tb.load_task(self.repo, self.task.taskid))

    def check_final_capabilities(self, decision):
        if self.provider_profile:
            import task_run_final
            jobs = task_run_final.final_jobs(self, decision)
            if jobs not in (["peer"], ["1"]):
                raise RunError(f"maintenance final requires additional native review jobs: {', '.join(jobs)}")
        if "blind" in decision["perspectives"]:
            if reason := self.harness.blind_blocker(self.args.public_interface):
                raise RunError(reason)

    def objective_path(self):
        return self.repo / task_objective.locate(self.objective_repo, self.task.taskid)[0].relative_to(self.objective_repo)

    def objective_paths(self):
        return objective_files(self.repo, self.objective_repo, self.task.taskid)

    def autonomy(self) -> str:
        """L3, lowered by the task's `Autonomy` row and by the `Autonomy max` of its repos in the registry (no `Repos`
        row: of the only repo)."""
        # simplicity: repeats task_repo_autonomy_max, which sits inside check_repos_config.sh; share it when that moves
        import mdtables
        import sup_workers
        header, registry = None, {}
        path = self.repo / ".config/repos.project.md"
        for line in path.read_text(encoding="utf-8").splitlines() if path.is_file() else []:
            cells = mdtables.split_table_row(line) if line.lstrip().startswith("|") else []
            if cells[:1] == ["Repo"]:
                header = cells
            elif header and len(cells) == len(header) and not mdtables.is_separator(cells):
                registry[cells[0]] = dict(zip(header, cells)).get("Autonomy max", "L3")
        named = sup_workers._task_repos(self.repo, self.task.taskid, self.task.meta) & set(registry)
        levels = [registry[slug] for slug in named or (registry if len(registry) == 1 else ())]
        return min([x for x in (*levels, self.task.meta.get("Autonomy")) if x in ("L0", "L1", "L2", "L3")] or ["L3"])

    # -- state
    def open_state(self) -> State:
        path = self.runs / "state.md"
        import task_provider_profile
        existing = path.exists()
        self.provider_profile = task_provider_profile.bind(self, self.tb.state_front(path), existing)
        if self.provider_profile and (self.harness.name != "codex" or self.worker):
            raise RunError("--harness conflicts with maintenance providers")
        if self.provider_profile:
            import review_policy
            base = review_policy.revision(self.repo, self.tb.state_front(path).get("code_policy_rev") or "HEAD")
            self.run_outputs = task_provider_profile.RunOutputs(self, base)
            self.harness.run_outputs = self.run_outputs
        if not existing:
            ns = argparse.Namespace(runtime=self.harness.name, base=self.head(),
                                    branch=self.git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip(),
                                    work_mode="same-branch", autonomy=self.autonomy())
            text = self.tb.render_state(self.task, self.repo, ns)
            if self.provider_profile:
                state = State(path, text=text, write=self.write_output)
                state.save(maintenance_providers=self.provider_profile)
            else:
                task_objective.atomic_text(path, text)
            self.say(f"opened {path.relative_to(self.repo)}")
        errors, _ = self.tb.check_state(path, self.task, self.repo)
        if errors:
            raise RunError("state.md is invalid; fix it first:\n  " + "\n  ".join(errors))
        state = State(path, write=self.write_output)
        if state.front.get("code_repo") and self.tb.code_checkout(state.front, self.repo).resolve() != self.repo.resolve():
            raise RunError("separate code_repo needs a delegated native execution worker in that checkout")
        if state.front.get("base_rev") in (None, "", "unknown"):
            if any(row[1] != "pending" for row in state.rows):
                raise RunError("legacy run missing its starting revision; reconcile base_rev before dispatch")
            state.save(base_rev=state.front.get("code_policy_rev") or state.front.get("hub_policy_rev") or self.head())
        if self.provider_profile:
            self.provider_base = state.front["code_policy_rev"]
            self.ledger_outputs = task_provider_profile.ledger_paths(self)
            if all(row[1] == "committed" for row in state.rows):
                task_provider_profile.check_scope(self, 0)
        if state.front.get("runtime") != self.harness.name:
            state.save(runtime=self.harness.name)
        return state

    def dirty(self, where: Path | None = None) -> list[str]:
        """`git status --porcelain` lines outside the run directory (the driver's own files) and the morning reports
        (`at task report` leaves them untracked), in checkout `where`."""
        metadata = {p.relative_to(self.repo).as_posix() for p in self.objective_paths()}
        status = sh(["git", "status", "--porcelain", "--untracked-files=all"], where or self.repo)
        return [line for line in status.stdout.splitlines()
                if not line[3:].startswith((Path(self.runs_rel).parent.as_posix() + "/", self.reports_rel + "/")) and line[3:] not in metadata]

    def require_clean_tree(self) -> None:
        if dirty := self.dirty():
            raise RunError("working tree has changes outside the run directory; commit or stash them first:\n  "
                           + "\n  ".join(dirty[:10]))

    # -- one phase
    def stage_code(self) -> str:
        """Stage the phase's work (everything outside the run directory; in a lane also outside the task file, which
        is the integration checkout's) and return its tree id: what the reviewers see, and what the commit must carry."""
        staged, tree = stage_tree(self.repo, self.objective_paths(), self.runs_rel, self.reports_rel,
                                  self.task_rel if self.lane else "")
        if self.provider_profile and staged.returncode:
            raise RunError(f"could not stage maintenance files: {last_output_line(staged)}")
        if self.provider_profile and tree.returncode:
            raise RunError(f"could not snapshot maintenance files: {last_output_line(tree)}")
        return tree.stdout.strip()

    def tree_changed(self) -> str:
        """'' when the tree to commit is the one the last review saw, else which paths differ (at most five)."""
        if (now := self.stage_code()) == self.reviewed_tree:
            return ""
        paths = self.git("diff", "--name-only", "--end-of-options", self.reviewed_tree, now).stdout.split()
        return f"the tree changed after review ({', '.join(paths[:5]) + (', ...' if len(paths) > 5 else '')})"

    def bookkeeping_paths(self) -> list[str]:
        """The driver's own files: the run directory (not the lock), the task file, the ledgers the sync writes."""
        outputs = self.objective_paths() + self.ledger_outputs
        runs = self.run_outputs.commit_paths() if self.run_outputs else [self.runs_rel]
        return [*runs, self.task_rel, *(p.relative_to(self.repo).as_posix() for p in outputs if p.exists()),
                f":(exclude){self.runs_rel}/lock"]

    def stage_bookkeeping(self, paths):
        staged = self.git("add", "--", *paths)
        if self.run_outputs:
            if staged.returncode:
                raise RunError(f"could not stage maintenance outputs: {last_output_line(staged)}")
            self.run_outputs.verify_staged()

    def park(self, state: State, n: int, why: str, who: str | None = None) -> None:
        """A row that cannot go on: `parked` in an unattended run (nobody answers a blocked row), else `blocked`.
        who: `decide` (the supervisor may rule) or `owner-only`, written as `Note: parked phase N: decide: <question>`."""
        status = "parked" if self.unattended else "blocked"
        state.set(n, status=status)
        state.note(f"Note: {status} phase {n}: " + (f"{who}: " if who else "") + why)

    def phase(self, state: State, n: int) -> bool:
        c = PhaseCtx(n)
        for step in (self.phase_precheck, self.phase_dispatch, self.phase_fix_loop,
                     self.phase_converge, self.phase_package, self.phase_commit):
            if (done := step(state, c)) is not None:
                return done
        raise AssertionError("phase_commit returns a bool")

    # Phase steps. `phase` runs them in order; a step returns None to go on, or the bool `phase` returns. Each step
    # takes (state, c) and keeps what the next one needs on `c` (PhaseCtx), so a later CLI can call them one at a time.
    # State each step reads (R) and writes (W). Every step also reads the task file, state.md rows and self.args.
    #
    # precheck  gate.json: R all; W a fresh gate (id, base, retries, starting_wave), the stash key deleted, or the
    #             legacy/exhausted record.
    #           objective: R allowance (cap, used); reserve one `legacy/<file>` per old findings-*.md, only when
    #             there is no gate yet.
    #           policy: R fingerprint, refuses when it differs from gate["policy"] (unless committed).
    #           stash: `stash apply gate["stash"]` when resuming. legacy waves: imported, or refused.
    #           lanes: R task_lanes.fence for the policy. provider profile: -.
    # dispatch  gate.json: R verdicts/reviewed_tree/session (resume); W verdicts, reviewed_tree, session, policy.
    #           objective: -. policy: W gate["policy"] on the first round. lanes, profile: -.
    #           Writes phase-N/brief.md and the implementer reply; the changed-evidence rerun reviews once, no reserve.
    # fix_loop  gate.json: R/W verdicts, reviewed_tree, wave, pending_wave, session, exhausted, stopped_at_cap, blocker.
    #           objective: reserve one round per fix; exhaust on a repair that changed nothing.
    #           policy, profile, lanes, stash: -.
    # converge  gate.json: W exhausted, blocker, open_findings (only when the cap ends the loop).
    #           objective: exhaust at the cap. lanes: refuses a lane worktree not on its branch. policy, profile: -.
    # package   gate.json: R followups; W status=accepted, decision, checks, criteria, policy, reviewed_tree, check_proof.
    #           objective: R blocking_history. policy: W gate["policy"]. provider profile: check_reviewed_content.
    #           lanes: keeps the ledger entry in self.lane_entry instead of ticking the task file.
    # commit    gate.json: W via provider-profile ledger sync (generated_ledgers). objective, policy: -.
    #           profile: sync_ledgers, check_scope. lanes: no bookkeeping, post-phase checks left to the merge.

    def phase_precheck(self, state: State, c: PhaseCtx) -> bool | None:
        """Step 1, precheck: read gate.json and the allowance, refuse or resume, run baseline checks, write a fresh gate."""
        n = c.n
        c.pdir = self.runs / f"phase-{n}"
        c.pdir.mkdir(exist_ok=True)
        c.checkpoint_path = c.pdir / "gate.json"
        c.gate = task_objective.read_json(c.checkpoint_path, {})
        c.gate_name = f"phase-{n}"
        import task_lanes
        c.initial_policy = self.policy(state, "phase", task_lanes.fence(self.task, n))
        c.limit = min(self.args.max_rounds, c.initial_policy["fix_cap"])
        c.cap, used = task_objective.allowance(self.objective_repo, self.task.taskid, c.gate_name, c.limit)
        import review_policy
        c.changed_candidate = (c.gate.get("exhausted") and c.gate.get("outside_identity")
                             and review_policy.coverage(c.initial_policy, self.task.path) != c.gate["outside_identity"])
        if c.gate.get("exhausted") and not c.changed_candidate and (used >= c.cap or c.gate.get("stopped_at_cap", -1) >= c.cap):
            if self.unattended:
                self.park(state, n, *self.cap_question(c.gate_name, c.limit, c.initial_policy))
            else:
                state.set(n, status="blocked")
            state.save()
            self.say(f"{c.gate_name} exhausted ({used}/{c.cap}); review evidence and authorize a scoped extension if needed")
            return False
        if not c.gate and (used or task_objective.is_exhausted(self.objective_repo, self.task.taskid, c.gate_name)) and used >= c.cap:
            self.park(state, n, f"predecessor exhausted the {c.gate_name} allowance ({used}/{c.cap}); see objective history")
            state.save()
            return False
        resuming = bool(c.gate) and (c.gate.get("exhausted") or state.row(n)[1] in ("implementing", "fixing", "reviewing"))
        if resuming and c.gate.get("stash"):
            self.require_clean_tree()
            applied = self.git("stash", "apply", c.gate["stash"])
            if applied.returncode:
                raise RunError(f"could not restore work from {c.gate['stash']}; reconcile its checkout before continuing")
            del c.gate["stash"]
            self.write_record(c.checkpoint_path, c.gate)
        if not resuming:
            self.require_clean_tree()
            for cmd in self.args.check:
                if sh(["bash", "-lc", cmd], self.repo).returncode != 0:
                    raise RunError(f"baseline check failed before phase {n}: {cmd}")
            retries = c.gate.get("operational_retries", -1) + 1
            if retries > 1:
                raise RunError(f"{c.gate_name} already retried an operational failure; reconcile checkpoint {c.checkpoint_path}")
            for receipt in (c.pdir / "dispatches").glob("*.json"):
                event = task_objective.read_json(receipt)
                if event.get("status") == "reserved":
                    raise RunError(f"indeterminate dispatch {event['id']}; reconcile its saved work before retrying {receipt}")
            # Import an older exhausted row conservatively; its original evidence may predate receipts.
            old_waves = sorted(c.pdir.glob("findings-*.md")) if not c.gate else []
            for old in old_waves:
                task_objective.reserve(self.objective_repo, self.task.taskid, c.gate_name, c.limit, "legacy/" + old.name)
            c.cap, used = task_objective.allowance(self.objective_repo, self.task.taskid, c.gate_name, c.limit)
            if old_waves and used >= c.cap:
                self.write_record(c.checkpoint_path, {"exhausted": True, "legacy": True, "findings": [p.name for p in old_waves]})
                raise RunError(f"{c.gate_name} exhausted at {used}/{c.cap} from legacy findings; reconcile its saved edits")
            c.gate = {"base": self.head(), "id": uuid.uuid4().hex, "operational_retries": retries,
                    "starting_wave": used, "wave": used, "verdicts": {}, "exhausted": False,
                    "initial_attempt": int(state.row(n)[2]) + 1}
            self.write_record(c.checkpoint_path, c.gate)
        if c.gate.get("status") == "accepted" and self.head() != c.gate["base"]:
            subject = self.git("log", "-1", "--format=%s").stdout.strip()
            prefix = re.compile(rf"[a-z]+: {re.escape(self.task.taskid)} phase {n} — ")  # any commit type: `at task phase commit --type`
            exclude = [f":(exclude){path}" for path in (self.runs_rel, self.task_rel, self.reports_rel,
                       self.objective_path().relative_to(self.repo), *(p.relative_to(self.repo) for p in self.ledger_outputs))]
            if (prefix.match(subject) and self.git("diff", "--quiet", "--end-of-options", c.gate["reviewed_tree"], "HEAD", "--", ".", *exclude).returncode == 0
                    and self.git("rev-parse", "--short", "HEAD^").stdout.strip() == c.gate["base"]):
                state.set(n, status="committed", commit=self.head(), open="0")
                state.note(f"Phase {n}: recovered committed review from {self.head()} ({c.gate['reviewed_tree']})")
                state.save()
                return self.post_phase_checks(state, n)
            raise RunError(f"{c.gate_name}: accepted tree recorded but HEAD differs; reconcile the reviewed commit before retrying")
        if c.gate.get("policy") and c.gate["policy"] != c.initial_policy["fingerprint"] and state.row(n)[1] != "committed":
            raise RunError(f"{c.gate_name} review policy changed; reconcile saved reviews before continuing")
        if c.gate.get("legacy"):
            raise RunError(f"legacy phase needs a worker to reconcile findings and saved edits in {c.pdir}")


    def write_brief(self, state: State, c: PhaseCtx, fence: list[str] = (), notes: list[str] = ()) -> None:
        """phase-N/brief.md: the generated brief plus the orchestrator notes; sets c.base and c.dispatch_head."""
        n = c.n
        brief = c.pdir / "brief.md"
        brief.write_text(self.tb.render_brief(self.task, n, self.repo), encoding="utf-8")
        ledger = [l for l in state.ledger if l.startswith(("Interface:", "Ruling:"))]
        with brief.open("a", encoding="utf-8") as fh:
            fh.write(f"Work mode: {state.front.get('work_mode')}; autonomy: {state.front.get('autonomy')}.\n")
            fh.write("Scope fence: " + (", ".join(fence) + "; " if fence else "")
                     + "only the files this phase requires; report NEEDS_CONTEXT for anything else.\n")
            for l in [*ledger, *notes]:
                fh.write(l + "\n")
        self.record_output(brief)
        c.base = c.gate["base"]
        c.dispatch_head = self.head()

    def open_attempt(self, state: State, c: PhaseCtx) -> None:
        """Row to `implementing` for the first implementer attempt, with its BASE note."""
        n = c.n
        attempt = c.gate.get("initial_attempt", int(state.row(n)[2]) + 1)
        state.set(n, status="implementing", attempt=str(attempt), spec="—", quality="—",
                  security="—" if self.args.security else "n/a", open="0", agent="—")
        state.note(f"Phase {n}: BASE {c.base}; attempt {attempt} ({self.harness.name})")
        state.save(current_phase=str(n))

    def phase_dispatch(self, state: State, c: PhaseCtx) -> bool | None:
        """Step 2, dispatch: write the brief, dispatch the implementer, first review round (or restore a saved one)."""
        n = c.n
        self.write_brief(state, c)
        if not c.gate["verdicts"]:
            self.open_attempt(state, c)
            self.say(f"phase {n}: implementer")

            reply, c.session = self.dispatch("implementer", implementer_prompt(self.runs_rel, n, self.project),
                                           writable=True, phase=n, key=[c.gate["id"], "initial"])
            if parse_status(reply) == "MISSING":  # the SubagentStop hook does this for subagents; once, like it
                self.say(f"phase {n}: reply lacks a status block; asking once more")
                reply, c.session = self.dispatch("implementer", STATUS_REMINDER + implementer_prompt(self.runs_rel, n, self.project),
                                               writable=True, phase=n, key=[c.gate["id"], "format"],
                                               session=c.session if self.harness.name == "claude" else None)
            self.write_output(c.pdir / "implementer-reply.md", reply)
            self.must_not_have_committed(n, c.dispatch_head)
            status = parse_status(reply)
            if status in ("NEEDS_CONTEXT", "BLOCKED", "MISSING"):
                state.set(n, status="blocked")
                state.note(f"Phase {n}: implementer returned {status}; see {self.runs_rel}/phase-{n}/implementer-reply.md")
                state.save()
                self.say(f"phase {n}: implementer {status}; stopping")
                return False

            c.verdicts = self.review_round(state, n, c.pdir, c.base, round_no=0, generation=c.gate["id"])
            c.gate.update(verdicts=c.verdicts, reviewed_tree=self.reviewed_tree, session=c.session, policy=c.initial_policy["fingerprint"])
            self.note_review(c.gate_name, c.gate, c.verdicts, c.limit, c.initial_policy)
            self.write_record(c.checkpoint_path, c.gate)
        else:
            c.verdicts, self.reviewed_tree, c.session = c.gate["verdicts"], c.gate["reviewed_tree"], c.gate.get("session")
            self.phase_size = task_size.measure(self.repo, c.base)
        if c.changed_candidate:
            # Evidence changed outside the model loop. Revalidate it once without replenishing the repair allowance.
            c.verdicts = self.review_round(state, n, c.pdir, c.base, 0, generation=[c.gate["id"], "changed", self.criteria_digest()])
            c.gate.update(verdicts=c.verdicts, reviewed_tree=self.reviewed_tree)
            self.note_review(c.gate_name, c.gate, c.verdicts, c.limit, c.initial_policy)
            self.write_record(c.checkpoint_path, c.gate)

    def phase_fix_loop(self, state: State, c: PhaseCtx) -> bool | None:
        """Step 3, fix loop: fix rounds until the verdicts pass or the allowance is spent."""
        n = c.n
        round_no = c.gate["wave"]
        grew: list[set[str]] = []  # code files each fix round grew, in round order
        structural = None
        c.cap, _ = task_objective.allowance(self.objective_repo, self.task.taskid, c.gate_name, c.limit)
        while not verdicts_pass(c.verdicts) and (c.gate.get("pending_wave") or round_no < c.cap):
            if any(v.get("operational") for v in c.verdicts.values()):
                state.set(n, status="blocked")
                state.note(f"Phase {n}: review returned an incomplete report; see {c.pdir}/gate.json")
                state.save()
                return False
            if c.gate.get("pending_wave"):
                round_no = c.gate["pending_wave"]
            else:
                round_no = task_objective.reserve(self.objective_repo, self.task.taskid, c.gate_name, c.limit,
                                                  f"{self.task.taskid}/{c.gate['id']}/{round_no + 1}")
                c.gate.update(pending_wave=round_no, exhausted=False)
                self.write_record(c.checkpoint_path, c.gate)
            previous_tree = c.gate["reviewed_tree"]
            # Only blocking findings reach the repair; the rest wait in phase-N/followups.md for closeout.
            items = [f"{i}. [{sev}] {{{finding_id(text)}}} {text}  (from {stage})" for i, (sev, text, stage)
                     in enumerate(blocking_findings(c.verdicts), 1)]
            self.write_output(c.pdir / f"findings-{round_no}.md",
                f"# Open findings — phase {n}, round {round_no}\n\n" + "\n".join(items) + "\n")
            attempt = c.gate.get("initial_attempt", 1) + round_no - c.gate.get("starting_wave", 0)
            state.set(n, status="fixing", attempt=str(attempt), open=str(len(items)))
            state.note(f"Phase {n}: fix round {round_no}/{c.cap} ({len(items)} open)")
            state.save()
            strong = round_no >= 3
            # Structural-round rule: two rounds that each grew the same code file get a restructuring
            # round on the strong model instead of a third guard.
            repeat = set.intersection(*grew[-2:]) if len(grew) >= 2 else set()
            structural = ", ".join(sorted(Path(f).name for f in repeat)) if repeat else None
            strong = strong or bool(structural)
            resume = c.session if (self.harness.name == "claude" and not strong) else None
            self.say(f"phase {n}: fix round {round_no} ({'structural' if structural else 'fresh, strong' if strong else 'resume' if resume else 'fresh'})")
            reply, new_session = self.dispatch("implementer",
                                               implementer_prompt(self.runs_rel, n, self.project, round_no, strong, structural),
                                               writable=True, strong=strong, session=resume, phase=n, key=[c.gate["id"], "fix", round_no])
            c.session = new_session or c.session
            self.write_output(c.pdir / f"implementer-reply-{round_no}.md", reply)
            self.must_not_have_committed(n, c.dispatch_head)
            if (status := parse_status(reply)) in ("NEEDS_CONTEXT", "BLOCKED", "MISSING"):  # its edits are unreviewed: never commit them
                state.set(n, status="blocked", open=str(len(items)))
                state.note(f"Phase {n}: fix round {round_no} implementer returned {status}; see {self.runs_rel}/phase-{n}/implementer-reply-{round_no}.md")
                state.save()
                self.say(f"phase {n}: fix round {round_no} implementer {status}; stopping")
                return False
            c.verdicts = self.review_round(state, n, c.pdir, c.base, round_no, previous=c.verdicts,
                                         before=previous_tree, generation=c.gate["id"])
            c.gate.update(verdicts=c.verdicts, reviewed_tree=self.reviewed_tree, wave=round_no, session=c.session)
            c.gate.pop("pending_wave")
            self.note_review(c.gate_name, c.gate, c.verdicts, c.limit, c.initial_policy)
            c.cap, _ = task_objective.allowance(self.objective_repo, self.task.taskid, c.gate_name, c.limit)
            self.write_record(c.checkpoint_path, c.gate)
            if self.reviewed_tree == previous_tree and not verdicts_pass(c.verdicts):
                c.gate.update(exhausted=True, stopped_at_cap=c.cap, blocker="repair left reviewed contents and failing criteria unchanged")
                self.write_record(c.checkpoint_path, c.gate)
                task_objective.exhaust(self.objective_repo, self.task.taskid, c.gate_name, c.limit)
                state.set(n, status="blocked", open=str(len(open_findings(c.verdicts))))
                state.note(f"Phase {n}: repair {round_no} made no change; failing example and disposition in {c.pdir.name}/gate.json")
                state.save()
                return False
            grew.append(set(self.last_size.code_growth()))
            if structural and repeat & grew[-1]:
                state.set(n, status="blocked", open=str(len(open_findings(c.verdicts))))
                c.gate.update(exhausted=True, blocker=f"structural repair still grew {structural}")
                self.write_record(c.checkpoint_path, c.gate)
                state.note(f"Phase {n}: structural round still grew {structural}; the shape is wrong for these findings — "
                           f"decide a redesign or accept the size by hand, then set the row to pending and rerun")
                state.save()
                self.say(f"phase {n}: structural round still grew {structural}; row set to blocked")
                return False


    def phase_converge(self, state: State, c: PhaseCtx) -> bool | None:
        """Step 4, converge: cap decision, post-implementation checks, reviewed-tree check."""
        n = c.n
        c.decision = ""
        if not verdicts_pass(c.verdicts):
            open_items = open_findings(c.verdicts)
            if self.cap_continue and may_commit_open(c.verdicts):
                c.decision = (f"Decision: phase {n} committed at the fix-loop cap with {len(open_items)} open finding(s), none critical: "
                            + "; ".join(f"[{sev}] {stage} review, {self.runs_rel}/phase-{n}/{c.verdicts[stage]['file']}" for sev, _, stage in open_items))
                state.note(c.decision)
                state.save()
                self.say(f"phase {n}: at the review cap with no critical finding; continuing (--at-review-cap continue)")
            else:
                state.set(n, status="blocked", open=str(len(open_items)))
                task_objective.exhaust(self.objective_repo, self.task.taskid, c.gate_name, c.limit)
                c.gate.update(exhausted=True, blocker="fix-loop cap", open_findings=open_items)
                self.write_record(c.checkpoint_path, c.gate)
                state.note(f"Phase {n}: fix-loop cap reached with {len(open_items)} open finding(s); "
                           f"see phase-{n}/gate.json for open findings; "
                           + self.extension_hint(c.gate_name, c.limit, c.initial_policy))
                self.park_questions[n] = self.cap_question(c.gate_name, c.limit, c.initial_policy)
                state.save()
                self.say(f"phase {n}: did not converge; row set to blocked")
                return False

        for cmd in self.args.check:
            proc = sh(["bash", "-lc", cmd], self.repo)
            if proc.returncode != 0:
                state.set(n, status="blocked")
                state.note(f"Phase {n}: post-implementation check failed: {cmd}")
                state.save()
                (c.pdir / "check-failure.log").write_text(proc.stdout + proc.stderr, encoding="utf-8")
                self.say(f"phase {n}: check failed: {cmd}")
                return False
        # What is committed is what was reviewed: the tree is taken again and must match the one the last review saw;
        # in a lane the commit must also land on the lane branch.
        why = "" if self.args.no_commit else self.tree_changed() or (
            f"the lane worktree's HEAD is not refs/heads/{self.lane}"
            if self.lane and self.git("symbolic-ref", "-q", "HEAD").stdout.strip() != f"refs/heads/{self.lane}" else "")
        if why:
            state.set(n, status="blocked")
            state.note(f"Phase {n}: {why}; nothing committed")
            state.save()
            self.say(f"phase {n}: {why}; not committed")
            return False


    def phase_package(self, state: State, c: PhaseCtx) -> bool | None:
        """Step 5, package: follow-ups, decision line, ledger entry, accepted gate.json."""
        n = c.n
        followups = c.gate.get("followups", {})
        if followups:
            self.write_output(c.pdir / "followups.md", f"# Follow-ups — phase {n}\n\nNot blocking this phase. At closeout, "
                              "file each one that still holds as a task.\n\n"
                              + "".join(f"{i}. {line}\n" for i, line in enumerate(followups.values(), 1)))
        history = task_objective.blocking_history(self.objective_repo, self.task.taskid, c.gate_name)
        if not c.decision and (len(history) > 1 or followups):
            c.decision = (f"Decision: phase {n} accepted — blocking {'→'.join(map(str, history))}; follow-ups {len(followups)}"
                        + (f" in {self.runs_rel}/phase-{n}/followups.md" if followups else ""))
            state.note(c.decision)
        c.checks = self.args.check
        proof = "staged-tree-v1"
        scope = self.task.meta.get("Maintenance scope")
        if self.provider_profile:
            import task_provider_profile
            passed = task_provider_profile.check_reviewed_content(self, self.reviewed_tree, n)
            if self.provider_profile.split()[0] == scope:
                c.checks = passed
                proof = "profile-content-v1"
        c.summary = ", ".join(f"{k} {v['verdict']}" for k, v in c.verdicts.items())
        c.size = self.size_line(self.phase_size)
        c.entry = (f"### {now_iso()} - Phase {n}: {self.tb.phase_title(self.task.phases[n - 1])} (at task run, {self.harness.label()})\n\n"
                 f"**Actions taken:** implementer dispatch ×{state.row(n)[2]}; reviews: {c.summary}.\n"
                 f"**Decisions made:** {c.decision or 'see `Ruling:` lines in `' + self.runs_rel + '/state.md` (if any).'}\n"
                 f"**Test results:** {', '.join(c.checks) + ': pass' if c.checks else 'no phase checks recorded'}.\n"
                 f"**Size:** {c.size}.\n"
                 f"**Outcome:** see `{self.runs_rel}/phase-{n}/` for the brief, report and reviews.")
        c.gate.update(status="accepted", decision=c.decision, checks=c.checks, criteria=self.criteria_digest(),
                    policy=c.initial_policy["fingerprint"], reviewed_tree=self.reviewed_tree)
        c.record_checks = c.checks and not self.lane and not self.args.no_commit and scope in ("translation", "documentation")
        if c.record_checks:
            c.gate["check_proof"] = proof
        self.write_record(c.checkpoint_path, c.gate)
        if self.lane:
            self.lane_entry = c.entry
        else:
            tick_phase(self.task.path, n, c.entry)


    def phase_commit(self, state: State, c: PhaseCtx) -> bool | None:
        """Step 6, commit: stage, commit the reviewed tree, record the SHA."""
        n = c.n
        if self.args.no_commit:
            state.set(n, status="reviewing")
            state.note(f"Phase {n}: reviews clean; left uncommitted (--no-commit)")
            state.save()
            return True
        # The phase commit carries the reviewed tree (staged above) plus, outside a lane, the driver's own files: the
        # task file, the ledgers and the run directory. The SHA is then written into state.md, which stays dirty until
        # the next phase's commit sweeps it in (the run directory is exempt from the clean-tree gate); the last one is
        # committed by `run()`. Same rule as the skill: no metadata-only commit per phase.
        if not self.lane:
            if self.provider_profile:
                import task_provider_profile
                task_provider_profile.sync_ledgers(self, c.gate, c.checkpoint_path)
                task_provider_profile.check_scope(self, n, c.gate["generated_ledgers"])
            else:
                self.sync_ledgers()  # ticked checkboxes change the generated ledgers; they ride in the commit
            self.stage_bookkeeping(self.bookkeeping_paths())
        title = c.title or self.tb.phase_title(self.task.phases[n - 1])
        msg = (f"{c.kind}: {self.task.taskid} phase {n} — {title}\n\nWhat changed:\n- phase {n} of {self.task.title}\n\n"
               f"Why:\n- {c.why or self.task_rel}\n\nChecks:\n- {', '.join(c.checks) + ': pass' if c.checks else 'none configured'}\n"
               f"- reviews: {c.summary}\n- size: {c.size}\n" + (f"\n{c.decision}\n" if c.decision else ""))
        if c.record_checks:
            # The staged tree includes the accepted gate's exact checks and reviewed tree.
            # A commit hook that changes the index invalidates this observation.
            staged = self.git("write-tree")
            if staged.returncode == 0:
                msg += f"\nMaintenance-check-tree-v1: {staged.stdout.strip()}\n"
        proc = self.git("commit", "-q", "-m", msg)
        if proc.returncode != 0:
            raise RunError(f"commit failed: {proc.stderr.strip()[-400:]}")
        sha, self.commit_sha = self.head(), self.git("rev-parse", "HEAD").stdout.strip()
        state.set(n, status="committed", commit=sha, open="0")
        state.note(f"Phase {n}: complete (commit {sha}, {c.summary})")
        if self.harness.cost_usd:
            state.note(f"Note: phase {n} Claude spend so far ${self.harness.cost_usd:.2f} (run total)")
        state.save()
        self.say(f"phase {n}: committed {sha}")
        return True if self.lane else self.post_phase_checks(state, n)  # a lane's checks run once, on the merged result


    def note_review(self, gate_name: str, gate: dict, verdicts: dict, limit: int, policy: dict) -> None:
        """Record this round's blocking count (the convergence a supervisor extension needs) and keep its
        non-blocking findings as follow-ups; the caller writes gate.json."""
        task_objective.note_blocking(self.objective_repo, self.task.taskid, gate_name, limit, gate["wave"],
                                     len(blocking_findings(verdicts)), policy["repair_ceiling"], policy["fix_cap"])
        kept = gate.setdefault("followups", {})
        for sev, text, stage in followup_findings(verdicts):
            kept.setdefault(finding_id(text), f"[{sev}] {text}  (from {stage})")

    def cap_question(self, gate_name: str, limit: int, policy: dict) -> tuple[str, str]:
        """(question, class) for a row parked at the repair cap: `decide` while a supervisor extension is open to
        it (blocking set shrinking, room under the ceiling), else `owner-only`."""
        history = task_objective.blocking_history(self.objective_repo, self.task.taskid, gate_name)
        cap, _ = task_objective.allowance(self.objective_repo, self.task.taskid, gate_name, limit)
        who = "decide" if task_objective.converging(history) and cap < policy["repair_ceiling"] else "owner-only"
        return f"{gate_name} at its repair cap; {self.extension_hint(gate_name, limit, policy)}", who

    def extension_hint(self, gate_name: str, limit: int, policy: dict) -> str:
        """The next step at the cap: a supervisor extension while the blocking set shrinks, else an owner decision."""
        history = task_objective.blocking_history(self.objective_repo, self.task.taskid, gate_name)
        cap, _ = task_objective.allowance(self.objective_repo, self.task.taskid, gate_name, limit)
        trail = "→".join(map(str, history)) or "unknown"
        if task_objective.converging(history) and cap < policy["repair_ceiling"]:
            return (f"blocking {trail} is converging: a supervisor at level decide may run `at task objective extend "
                    f"{self.task.taskid} --gate {gate_name} --extra 1 --authorized-by supervisor:<profile> --reason <why>` "
                    f"up to the repair ceiling {policy['repair_ceiling']}")
        return f"blocking {trail}; a further fix requires an owner-recorded objective extension"

    def sync_ledgers(self) -> None:
        """Regenerate the ledgers; a script that fails is an error, not a silent no-op."""
        if self.ledger_script.exists():
            proc = sh([sys.executable, str(self.ledger_script), "--root", str(self.repo)], self.repo)
            if proc.returncode != 0:
                raise RunError(f"ledger sync failed (exit {proc.returncode}): {last_output_line(proc)}")

    def post_phase_checks(self, state: State, n: int) -> bool:
        """The same two checks the skill runs after every phase; a failure blocks the next phase."""
        problems: list[str] = []
        errors, _ = self.tb.check_state(state.path, self.task, self.repo)
        problems += errors
        if self.ledger_script.exists():
            proc = sh([sys.executable, str(self.ledger_script), "--check", "--root", str(self.repo)], self.repo)
            if proc.returncode != 0:
                problems += [l for l in (proc.stdout + proc.stderr).splitlines() if l.startswith("ERROR")] \
                    or [f"ledger check exited {proc.returncode}: {last_output_line(proc)}"]  # a traceback has no ERROR line
        if problems:
            state.note(f"Note: post-phase checks failed after phase {n}; fix before continuing: " + "; ".join(problems[:3]))
            state.save()
            self.say(f"phase {n}: ledger/run-state check failed:\n  " + "\n  ".join(problems[:5]))
            return False
        return True

    @staticmethod
    def size_line(report: task_size.Report, growth: bool = False) -> str:
        if growth:
            grown = ", ".join(f"{Path(p).name} {v:+d}" for p, v in report.code_growth().items()) or "none"
            return f"code net {report.net('code'):+d} ({grown})"
        flagged = ", ".join(report.flagged()) or "none"
        return f"+{report.added}/−{report.deleted}, code net {report.net('code'):+d}, test net {report.net('test'):+d}, fixture net {report.net('fixture'):+d}; flagged: {flagged}"

    def review_pack(self, state: State, n: int, pdir: Path, base: str, round_no: int, before=None) -> tuple[str, list]:
        """Stage the tree and write the review pack (the patch to review, its size report); returns (diff, paths).
        Sets reviewed_tree, phase_size and last_size."""
        self.reviewed_tree = self.stage_code()
        if self.provider_profile:
            import task_provider_profile
            task_provider_profile.check_reviewed_content(self, self.reviewed_tree, n)
        left = before or base
        run_base = state.front.get("base_rev", base)
        diff, paths, fell_back = tree_patch(self.repo, self.reviewed_tree, left, self.runs_rel,
                                            self.objective_path().relative_to(self.repo), None if round_no else run_base)
        if fell_back:
            state.note(f"Phase {n}: implementer changed nothing; reviewing against the run diff since {run_base}")
        delta = pdir / (f"fix-{round_no}.patch" if round_no else "diff.patch")
        self.write_output(delta, diff)
        size_path, self.last_size = task_size.write_phase(self.repo, self.runs, self.task.path, self.task.taskid, n, base,
                                                  fix_round=round_no or None, fix_base=before)
        self.record_output(size_path)
        self.phase_size = task_size.measure(self.repo, base) if round_no else self.last_size
        if round_no:
            state.note(f"Note: Phase {n} fix {round_no}: {self.size_line(self.last_size, growth=True)}")
        state.set(n, status="reviewing")
        state.save()
        return diff, paths

    def review_jobs(self, state: State, n: int, decision: dict, paths: list, diff: str, round_no: int, previous=None) -> list[str]:
        """The review stages this round needs, sorted."""
        changed_paths = [path for path in paths if path]
        if not round_no and len(changed_paths) > PHASE_REVIEW_PATHS:
            state.note(f"Note: phase {n} diff touches {len(changed_paths)} paths (over {PHASE_REVIEW_PATHS}): split the phase, or "
                       "review it once and file a defect class found late as a follow-up, not another round")
        docs_only = bool(changed_paths) and all(Path(path).suffix.lower() in (".md", ".rst", ".txt") for path in changed_paths)
        combined = self.mode != "risky" or (docs_only and self.args.mode not in ("risky", "large"))
        if previous is not None:
            combined = "both" in previous
        stages = {"both"} if combined else {"spec", "quality"}
        required = set(decision["perspectives"])
        if decision.get("separate_native") and required & {"spec", "quality"}:
            stages.discard("both")
            stages.update(["spec", "quality"])
        # Tier normal adds the security reviewer when a changed path looks security-relevant; tiers only add
        # reviews here, the policy's perspectives and providers above are never waived.
        if self.args.security or "security" in required or (
                self.mode == "normal" and any(SECURITY_PATH_RE.search(path) for path in changed_paths)):
            stages.add("security")
        if decision["providers"]:
            stages.add("peer")
        jobs = sorted(stages)
        if previous is not None:
            jobs = [k for k in jobs if k not in previous or not verdicts_pass({k: previous[k]})]
            # Reopen another perspective only when the repair crosses its boundary. Pinned owner
            # path rules take precedence; ambiguous trust/contract changes get independent coverage.
            changed = "\n".join(l for l in diff.splitlines() if l.startswith(("+", "-")))
            if "security" in stages and ("security" in required or re.search(
                    r"auth|credential|secret|subprocess|permission|socket|https?://|untrusted|deserialize", changed, re.I)):
                jobs.append("security")
            if "spec" in stages and (self.task_rel in paths or any(
                    re.search(r"(^|/)(contracts?|schemas?|api)(/|\.)", path) for path in paths)):
                jobs.append("spec")
            jobs.extend(stages & required)
            if decision["providers"]:
                jobs.append("peer")
            jobs = sorted(set(jobs))
        return jobs

    def review_round(self, state: State, n: int, pdir: Path, base: str, round_no: int,
                     previous=None, before=None, generation=None) -> dict[str, dict]:
        diff, paths = self.review_pack(state, n, pdir, base, round_no, before)
        decision = self.policy(state, "phase", paths)
        jobs = self.review_jobs(state, n, decision, paths, diff, round_no, previous)
        before_coverage = self.coverage_before(decision)
        self.say(f"phase {n}: reviews ({', '.join(jobs)})" + (f" re-review {round_no}" if round_no else ""))
        def check(k):
            role = "security-auditor" if k == "security" else "reviewer"
            prompt = (security_prompt(self.runs_rel, n, base) if k == "security" and not round_no else
                      reviewer_prompt(self.runs_rel, n, k if k != "peer" else "both", base, round_no))
            reply, _ = self.dispatch(role, prompt, writable=False, strong=True, stage=k, phase=n,
                                     key=[generation, round_no, self.reviewed_tree, decision["fingerprint"]],
                                     peer_cli=decision["selected_peer"] if k == "peer" else None)
            return reply
        with ThreadPoolExecutor(max_workers=1 if self.run_outputs else max(1, len(jobs))) as pool:
            replies = dict(zip(jobs, pool.map(check, jobs)))
        return self.review_results(state, n, pdir, round_no, previous, decision, replies, before_coverage)

    def coverage_before(self, decision: dict):
        """The review evidence the policy already holds, read before the reviewers run."""
        import review_policy
        return review_policy.coverage(decision, self.task.path) if decision["perspectives"] or decision["providers"] else None

    def review_results(self, state: State, n: int, pdir: Path, round_no: int, previous, decision: dict,
                       replies: dict[str, str], before_coverage) -> dict[str, dict]:
        """Save each reviewer reply, parse it into the verdicts, update the row and the review evidence."""
        import review_policy
        required = set(decision["perspectives"])
        out = dict(previous or {})
        for k, reply in replies.items():
            suffix = "" if k == "both" else f"-{k}"
            name = f"re-review-{round_no}{suffix}.md" if round_no else f"review{suffix}.md"
            self.write_output(pdir / name, reply)
            out[k] = review_result(reply, name)
            if round_no and not out[k]["operational"]:
                known = {finding_id(text) for _, text, _ in blocking_findings(previous)}
                admitted = []
                advisories = []
                for severity, text in out[k]["findings"]:
                    if is_blocking(severity, text) or finding_id(text) in known:
                        admitted.append((severity, text))
                    else:
                        advisories.append(text)
                if advisories:
                    out[k]["advisories"] = advisories
                    out[k]["findings"] = admitted
                    if not admitted:
                        out[k]["verdict"] = "PASS"
                    state.note(f"Ruling: phase {n} repair {round_no} {k} — {len(advisories)} unrelated advisory item(s) parked in {name}")
            if k == "both":
                state.set(n, spec=out[k]["verdict"], quality=out[k]["verdict"])
            elif k != "peer":
                state.set(n, **{k: out[k]["verdict"]})
            if verdicts_pass({k: out[k]}) and (required or decision["providers"]) and review_policy.passed(pdir / name):
                for view in (["quality", "spec"] if k == "both" else ["quality"] if k == "peer" else [k]):
                    rec = review_policy.record(decision, pdir, view, decision["selected_peer"] if k == "peer" else self.harness.name,
                                         pdir / name, self.task.path, before=before_coverage, dedicated=k in ("spec", "quality", "security"))
                    self.record_output(pdir / "review-evidence" / (review_policy.digest(rec) + ".json"))
        if verdicts_pass(out) and (missing := review_policy.missing(decision, pdir, self.task.path)):
            raise RunError(f"phase {n} missing required evidence: {', '.join(missing)}")
        if round_no:
            outstanding = {finding_id(t) for _, t, _ in blocking_findings(out)}
            disposition = [{"finding": t, "source": st, "status": "open" if finding_id(t) in outstanding else "resolved"}
                           for _, t, st in blocking_findings(previous)]
            self.write_record(pdir / f"disposition-{round_no}.json", disposition)
        state.save()
        return out

    def final_review(self, state: State) -> bool:
        import task_run_final
        return task_run_final.finish(self, state)

    def run(self) -> int:
        self.acquire_lock()
        state = None
        try:
            self.task = self.tb.load_task(self.repo, self.args.task_id)
            if problem := checkout_problem(self.repo, self.task):
                raise RunError(problem)
            if pending := task_objective.pending_native(task_objective.locate(self.objective_repo, self.task.taskid)[1]):
                raise RunError(f"{pending[0]} has unresolved native repair {pending[1]!r}; recover its worker reply before dispatch")
            state = self.open_state()
            return self._run(state)
        except (RunError, ValueError) as exc:
            if state is None:
                raise RunError(str(exc)) from exc
            n = int(state.front.get("current_phase", "0") or 0)
            if n and state.row(n)[1] in ("implementing", "reviewing", "fixing"):
                state.set(n, status="blocked")
                state.note(f"Phase {n}: run aborted — {exc}")
            note = f"Note: run aborted: {' '.join(str(exc).split())[:300]}"
            state.ledger = [l for l in state.ledger if l != note] + [note]  # once, and last: the report reads the last one
            state.save()
            raise RunError(str(exc)) from exc
        finally:
            self.release_lock()

    def decide_mode(self, state: State) -> None:
        """The review tier. small and normal use one combined phase reviewer and one whole-task review; normal adds
        the security reviewer on a security path. risky (`--mode large` is its old name) adds distinct
        perspectives. `--mode auto` picks risky on any risky trigger the driver can see, else normal. A tier never
        waives a perspective or provider the review policy requires: review_policy.missing() stays authoritative."""
        text = self.task.path.read_text(encoding="utf-8")
        reasons = []
        if self.args.mode in ("risky", "large"):
            reasons.append(f"--mode {self.args.mode}")
        elif self.args.mode == "auto":
            if self.args.security:
                reasons.append("--security")
            if re.search(r"^\|\s*Execution\s*\|[^|\n]*\borchestrated\b", text, re.M | re.I):
                reasons.append("Execution: orchestrated")
            if re.search(r"^### Design\b", text, re.M):
                reasons.append("Design section")
        self.mode = "risky" if reasons else self.args.mode if self.args.mode in ("small", "normal") else "normal"
        recorded = TIER_ALIASES.get(state.front.get("mode", ""), state.front.get("mode"))
        if recorded in TIERS and recorded != self.mode:
            if TIERS.index(recorded) > TIERS.index(self.mode):  # a run never de-escalates
                self.mode, reasons = recorded, ["state.md"]
            else:
                state.note(f"Note: escalated from {recorded} to {self.mode} ({', '.join(reasons) or '--mode'})")
        if self.provider_profile and self.mode == "risky":
            raise RunError("maintenance final requires additional native review jobs in the risky tier")
        if self.provider_profile:
            self.mode = "small"  # a maintenance profile fixes its reviewers; normal would add a security job
        state.save(mode=self.mode, mode_reason=", ".join(reasons) or "no risky trigger")

    def runnable(self, state: State, pending: list[int]) -> list[int]:
        """Pending phases whose `After:` dependencies are all done, lowest first (`--phase N` waives the gate)."""
        return [n for n in pending if self.args.phase or all(state.row(d)[1] in self.done_rows for d in phase_deps(self.task, n))]

    def set_aside(self, state: State, n: int) -> None:
        """One path for a row that ended blocked (verdict, check, implementer or dispatch failure): its edits
        go to a stash so an independent phase starts clean, and an unattended run parks it."""
        name = f"at task run: {self.task.taskid} phase {n} not finished"
        self.git("reset", "-q")  # the size report leaves intent-to-add entries, which make `git stash` refuse
        proc = self.git("stash", "push", "-u", "-m", name, "--", ".", f":(exclude){self.runs_rel}",
                        f":(exclude){self.reports_rel}", *(f":(exclude){p.relative_to(self.repo)}" for p in self.objective_paths()))  # a morning report is the owner's, never a phase's
        if proc.returncode != 0:
            state.note(f"Note: phase {n}: `git stash` failed ({proc.stderr.strip()[-200:]}); its edits are still in the working tree")
            state.save()
            raise RunError(f"git stash failed for phase {n}; its edits are still in the working tree: {proc.stderr.strip()[-300:]}")
        if "No local changes" not in proc.stdout:
            gate = self.runs / f"phase-{n}/gate.json"
            if gate.exists():
                checkpoint = task_objective.read_json(gate)
                checkpoint["stash"] = self.git("rev-parse", "stash@{0}").stdout.strip()
                import review_policy
                checkpoint["outside_identity"] = review_policy.coverage(self.policy(state, "phase"), self.task.path)
                self.write_record(gate, checkpoint)
            state.note(f'Note: phase {n}: its edits are in `git stash` as "{name}" (`git stash list`); pop it to fix by hand')
            self.say(f"phase {n}: its edits are kept in `git stash` ({name})")
        if self.unattended:  # a blocked row stays blocked otherwise; its notes say why
            self.park(state, n, *self.park_questions.pop(n, (f"it did not finish; see the notes above and {self.runs_rel}/phase-{n}/",)))
        state.save()

    def _run(self, state: State) -> int:
        import task_lanes  # lib/task_lanes.py, next to this file (imported here: it imports this module)
        if stop := task_lanes.open_wave(self, state):
            print(f"at task run: {stop}", file=sys.stderr)
            return 1
        import checkout_readiness
        if (state.front.get("final_review") == "skipped" and self.args.final_review
                and not self.args.phase and not self.args.dry_run):
            del state.front["final_review"]
            state.save()
        self.decide_mode(state)
        fences = [task_lanes.fence(self.task, n) for n in range(1, len(state.rows) + 1) if not self.args.phase or n == self.args.phase]
        paths = [item for fence in fences for item in fence] if all(fences) else None
        if all(r[1] == "committed" for r in state.rows):
            paths = self.git("diff", "--name-only", "--end-of-options", state.front["base_rev"]).stdout.splitlines()
            paths += self.git("ls-files", "--others", "--exclude-standard").stdout.splitlines()
        phase_policy = self.policy(state, "phase", paths)
        final_policy = self.policy(state, "final", paths) if not self.args.phase else None
        if final_policy and not self.args.final_review and (final_policy["providers"] or final_policy["perspectives"]):
            raise RunError("--no-final-review conflicts with this checkout's required final review")
        if final_policy:
            self.check_final_capabilities(final_policy)
        if not self.args.dry_run:
            try:
                checkout_readiness.check(self.repo, state.front.get("code_policy_rev") or state.front["base_rev"],
                                         allow_script=not self.provider_profile)
            except checkout_readiness.NotReady as exc:
                raise RunError(str(exc)) from exc
        self.lanes = 1 if self.args.phase else self.args.lanes
        todo = [int(r[0]) for r in state.rows if r[1] != "committed"]
        if self.args.phase:
            todo = [n for n in todo if n == self.args.phase]
        if not todo:
            self.say("every phase is already committed")
        if self.args.dry_run:
            for decision in [phase_policy, final_policy]:
                if decision:
                    self.say(f"[dry-run] {decision['gate']} requirements {decision['perspectives']}; providers {decision['providers']}; "
                             f"fix cap {decision['fix_cap']}; source {decision['sources'] or 'defaults'}")
            if existing := task_objective.read_json(self.runs / "final-outcome.json"):
                self.say(f"[dry-run] recorded final {existing['status']}: {existing['identity']}")
            for n in todo:
                if gate := task_objective.read_json(self.runs / f"phase-{n}/gate.json"):
                    cap, used = task_objective.allowance(self.objective_repo, self.task.taskid, f"phase-{n}",
                                                         min(self.args.max_rounds, phase_policy["fix_cap"]))
                    self.say(f"[dry-run] phase {n} repair waves {used}/{cap}; prior verdicts {list(gate.get('verdicts', {}))}")
            for line in task_lanes.planned_waves(self, state, todo) if self.lanes > 1 else []:
                self.say(f"[dry-run] {line}")
            for n in todo:
                reviews = "one reviewer (Stage: both)" if self.mode != "risky" else "reviews spec, quality"
                self.say(f"[dry-run] phase {n}: implementer ({self.implementer_label()}) -> {reviews}"
                         + (", security" if self.args.security else "") + f" -> up to {self.args.max_rounds} fix rounds -> commit"
                         + f"  [mode {self.mode}: {state.front.get('mode_reason')}]")
            return 0
        held = task_lanes.leftovers(self, state, todo)  # phases an earlier lane holds work for: never run again here
        pending = []
        for n in todo:
            status = state.row(n)[1]
            if n in held:
                continue
            if status == "parked" and state.row(n)[8] == "waits":
                state.set(n, status="pending")  # re-evaluated below: it parks again if its dependency is still open
            elif status in ("blocked", "parked") and not self.args.retry_blocked:
                self.say(f"phase {n} is {status}; resolve it in state.md or pass --retry-blocked")
                continue
            pending.append(n)
        while (ready := self.runnable(state, pending)):
            if self.lanes > 1 and len(wave := task_lanes.plan_wave(self.task, ready, self.lanes)) > 1:
                for n in wave:
                    pending.remove(n)
                if not task_lanes.run_wave(self, state, wave):  # the wave committed, but the post-phase checks failed
                    self.commit_run_dir(f"chore: {self.task.taskid} run state")
                    return 1
                continue
            n = ready[0]
            pending.remove(n)
            try:
                if self.phase(state, n):
                    continue
            except DispatchError as exc:  # a timeout or dead process on one phase is a blocked row, like any other
                print(f"at task run: {exc}", file=sys.stderr)
                state.set(n, status="blocked")
                state.note(f"Phase {n}: run aborted — {str(exc).split(':')[0]} dispatch failed; see {self.runs_rel}/driver.log")
                state.save()
            if state.row(n)[1] == "parked":
                continue
            if state.row(n)[1] != "blocked":
                return 1  # committed, but the post-phase checks failed: stop, as before
            if not task_objective.read_json(self.runs / f"phase-{n}/gate.json", {}).get("stash"):
                self.set_aside(state, n)
        for n in pending:  # still waiting on a dependency that is blocked, parked or not run
            waits = ", ".join(str(d) for d in phase_deps(self.task, n) if state.row(d)[1] not in self.done_rows)
            if (note := f"Note: parked phase {n}: waits on phase {waits}, which is not committed") not in state.ledger:
                state.note(note)
            state.set(n, status="parked", agent="waits")  # the row itself records why: a rerun reads it back
            state.save()
            self.say(f"phase {n}: parked, waits on phase {waits}")
        statuses = [state.row(n)[1] for n in todo]
        if "blocked" in statuses or "parked" in statuses:
            self.commit_run_dir(f"chore: {self.task.taskid} run state")
            return 1 if "blocked" in statuses else 4
        ok = True
        if not self.args.phase and all(r[1] == "committed" for r in state.rows):
            if self.args.final_review:
                ok = self.final_review(state)
            elif not (self.runs / "final-outcome.json").exists():
                state.save(final_review="skipped")
        self.commit_run_dir(f"chore: {self.task.taskid} run state")
        self.done = ok and self.args.final_review and not self.args.phase and all(r[1] == "committed" for r in state.rows)
        return 0 if ok else 1

    def commit_run_dir(self, message: str) -> None:
        if self.run_outputs:
            import task_provider_profile
            task_provider_profile.check_scope(self, 0)
        runs = self.run_outputs.commit_paths() if self.run_outputs else [self.runs_rel]
        paths = [*runs, self.task_rel]
        paths.extend(str(p.relative_to(self.repo)) for p in self.objective_paths() if p.exists())
        dirty = [l for l in self.git("status", "--porcelain", "--", *paths).stdout.splitlines()
                 if not l.endswith("/lock")]
        if self.args.no_commit or not dirty:
            return
        self.stage_bookkeeping([*paths, f":(exclude){self.runs_rel}/lock"])
        proc = self.git("commit", "-q", "-m", message, "--", *paths)  # only these paths: the user's staged work stays staged
        if proc.returncode != 0:
            raise RunError(f"commit `{message.splitlines()[0]}` failed: {(proc.stderr or proc.stdout).strip()[-400:]}")


def phase_deps(task, n: int) -> list[int]:
    """Phases `n` waits for: its `After:` line (`none`, or numbers), else the previous phase."""
    m = re.search(r"^\s*After:\s*(.+?)\s*$", "\n".join(task.phases[n - 1].body), re.M)
    return list(dict.fromkeys(int(x) for x in re.findall(r"\d+", m.group(1)))) if m else [n - 1] * (n > 1)


def after_problems(task) -> list[str]:
    """`After:` lines naming a phase that does not exist, or forming a cycle (a self-reference is one)."""
    deps = {n: phase_deps(task, n) for n in range(1, len(task.phases) + 1)}
    bad = [f"phase {n}: After: names phase {d}, which does not exist" for n in deps for d in deps[n] if d not in deps]
    left = set(deps)
    while (ready := {n for n in left if not set(deps[n]) & left}):
        left -= ready
    return bad + ([f"After: phases {sorted(left)} wait on each other"] if left else [])


def may_commit_open(v: dict[str, dict]) -> bool:
    """The one answer to "may this phase commit with open findings". Every open review (FAIL, or any critical)
    must be a FAIL with at least one parsed finding, the strict header `N (C:x I:y M:z)` and x+y+z == N == the
    parsed count, and no critical anywhere. Any doubt is no: so a reply without a counted header always parks."""
    def sound(x: dict) -> bool:
        h = x["header"]
        return (not x.get("operational") and x["verdict"] == "FAIL" and bool(x["findings"]) and h is not None and set(h[1]) == set("CIM")
                and sum(h[1].values()) == h[0] == len(x["findings"]) and h[1]["C"] == 0 and not any(s == "C" for s, _ in x["findings"]))
    return bool(v) and all(sound(x) for x in v.values() if x["verdict"] == "FAIL" or any(s == "C" for s, _ in x["findings"]))


def review_result(reply, name):
    blocked = parse_status(reply) not in ("DONE", "DONE_WITH_CONCERNS") or not VERDICT_RE.search(reply)
    items = findings(reply)
    header = findings_header(reply)
    malformed = (len(VERDICT_RE.findall(reply)) != 1 or len(STATUS_RE.findall(reply)) != 1
                 or (header and (header[0] != len(items) or header[1].get("C", 0) != sum(s == "C" for s, _ in items))))
    return {"verdict": "FAIL" if blocked or malformed else parse_verdict(reply), "findings": items,
            "header": header, "operational": bool(blocked or malformed), "file": name}


def verdicts_pass(v: dict[str, dict]) -> bool:
    """Every review passed: no blocking finding (an `adjacent`/`pre-existing` critical does not block)."""
    return bool(v) and not blocking_findings(v)


def blocking_findings(v: dict[str, dict]) -> list[tuple[str, str, str]]:
    """(severity, text, stage) a repair must fix. A PASS review blocks only on a `diff` critical, like
    review_policy.passed_text; a FAIL review also on an unmet criterion or failed check. A FAIL review with no
    blocking line disagrees with its own verdict: the verdict wins and all its findings block (fail safe)."""
    out = []
    for stage, x in v.items():
        failed = x["verdict"] == "FAIL"
        items = [(s, t, stage) for s, t in x["findings"] if is_blocking(s, t) and (failed or s == "C")]
        if failed and not items:
            items = [(s, t, stage) for s, t in x["findings"]] or [("C", f"{stage} review returned FAIL without findings", stage)]
        out += items
    return _unique(out)


def followup_findings(v: dict[str, dict]) -> list[tuple[str, str, str]]:
    """Findings that do not block (non-critical, or outside the diff) plus parked advisories: phase-N/followups.md."""
    blocking = {finding_id(t) for _, t, _ in blocking_findings(v)}
    out = [(s, t, stage) for stage, x in v.items() for s, t in x["findings"] if finding_id(t) not in blocking]
    out += [("I", t, stage) for stage, x in v.items() for t in x.get("advisories", [])]
    return _unique(out)


def _unique(items: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    seen, unique = set(), []
    for item in items:
        if (key := finding_id(item[1])) not in seen:
            unique.append(item)
            seen.add(key)
    return unique


def open_findings(v: dict[str, dict]) -> list[tuple[str, str, str]]:
    out = []
    for stage in v:
        if stage in v and (v[stage]["verdict"] == "FAIL" or any(s == "C" for s, _ in v[stage]["findings"])):
            out += [(s, t, stage) for s, t in v[stage]["findings"]] or [("C", f"{stage} review returned FAIL without findings", stage)]
    return _unique(out)


def lanes_arg(v: str) -> int:
    if not v.isdigit() or not 1 <= int(v) <= 3:
        raise argparse.ArgumentTypeError("must be 1, 2 or 3")
    return int(v)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="at task run", description=__doc__.split("\n\n")[0])
    p.add_argument("task_ids", nargs="+", metavar="TASK_ID",
                   help="more than one runs a chain in this order, skipping a task whose `Blocked by` is not done")
    p.add_argument("--harness", choices=("claude", "codex", GLM_CLI),
                   help=f"default: claude if on PATH, else codex; {GLM_CLI} runs implementers on GLM (opt-in) and "
                        "falls back to, and reviews with, claude if on PATH, else codex")
    p.add_argument("--phase", type=int, help="run only this phase")
    p.add_argument("--model", help="model for implementers (default: `at models resolve implementer --provider <harness>`)")
    p.add_argument("--strong-model", help="model for reviewers and fix round 3 (defaults to --model, "
                                         "else `at models resolve escalation --provider <harness>`)")
    p.add_argument("--effort", help="reasoning effort for every dispatch, as the harness names it "
                                    "(e.g. low, medium, high; the model policy's when omitted)")
    p.add_argument("--strong-effort", help="reasoning effort for reviewers and fix round 3 (defaults to --effort, "
                                           "else the model policy's)")
    p.add_argument("--check", action="append", default=[], metavar="CMD",
                   help="shell command run before and after each phase; repeatable")
    p.add_argument("--security", action="store_true", help="also run security-auditor on every phase")
    p.add_argument("--mode", choices=("small", "normal", "risky", "large", "auto"), default="auto",
                   help="review tier. small: one reviewer per phase, one final reviewer; normal: small plus a security "
                        "reviewer when a changed path looks security-relevant; risky (old name: large): the full pipeline; "
                        "auto (default): risky on --security, a Design section or Execution: orchestrated, else normal. "
                        "A tier never waives a review the review policy requires")
    p.add_argument("--public-interface", help="public endpoint or interface descriptor for a separate blind acceptance worker")
    p.add_argument("--max-rounds", type=int, default=3)
    p.add_argument("--project", help="one-line project context for the implementer prompt")
    p.add_argument("--no-commit", action="store_true", help="stop after reviews pass; leave the tree uncommitted")
    p.add_argument("--no-final-review", dest="final_review", action="store_false")
    p.add_argument("--at-review-cap", choices=("park", "continue"), default="park",
                   help="unattended run: commit a phase left with only non-critical findings at the fix-loop cap (default park)")
    p.add_argument("--lanes", type=lanes_arg, default=1, metavar="N",
                   help="run up to N phases at once (1-3, default 1) in their own worktrees: phases whose `After:` lines are met "
                        "and whose `Files:` lines do not overlap; a phase without `Files:` runs alone")
    p.add_argument("--retry-blocked", action="store_true", help="re-run rows marked blocked")
    p.add_argument("--timeout", type=int, default=1800, metavar="SECONDS", help="per-dispatch limit (default 1800)")
    p.add_argument("--budget-usd", type=float, default=5.0, metavar="USD",
                   help="per-dispatch spend cap passed to claude -p (default 5; 0 disables; Codex: timeout only)")
    p.add_argument("--force-unlock", action="store_true", help="replace an abandoned marker from another host after verifying its owner stopped")
    p.add_argument("--dry-run", action="store_true", help="print the dispatches without running any harness")
    p.add_argument("--driver-cmd", help=argparse.SUPPRESS)  # test hook: binary standing in for the harness
    return p


def main(argv: list[str], repo: Path, core_root: Path, tasks_scripts: Path) -> int:
    args = build_parser().parse_args(argv)
    args.worker = None
    if args.harness == GLM_CLI:  # an implementer backend only: the native harness is resolved below
        args.worker, args.harness = GLM_CLI, None
    args.explicit_harness = bool(args.harness)
    if not args.harness:
        args.harness = "claude" if shutil.which(args.driver_cmd or "claude") else "codex" if shutil.which("codex") else None
        if not args.harness:
            print("at: neither `claude` nor `codex` is on PATH", file=sys.stderr)
            return 2
    if args.max_rounds < 0:
        print("at task run: --max-rounds must be nonnegative", file=sys.stderr)
        return 2
    if args.lanes > 1 and args.no_commit:
        print("at task run: --lanes needs commits to merge; drop --no-commit", file=sys.stderr)
        return 2
    problems = preflight(repo, tasks_scripts, args.task_ids, args.phase)
    if problems:
        print("at task run: " + "\n  ".join(problems), file=sys.stderr)
        return 2  # before any phase runs
    # Replace refs would let an implementer show reviewers one blob while the commit stores another; every git
    # process the driver starts (its own calls, task_size's, the harnesses') inherits this.
    os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"
    for sig in (signal.SIGINT, signal.SIGTERM):  # both end the lane harnesses too, then the lock is released
        signal.signal(sig, stop_harnesses)
    try:
        return run_chain(args, repo, core_root, tasks_scripts)
    except KeyboardInterrupt:
        print("at task run: interrupted; running harnesses terminated, lock released; rerun to resume", file=sys.stderr)
        return 128 + (_SIGNAL[-1] if _SIGNAL else signal.SIGINT)  # 130 for SIGINT, 143 for SIGTERM


def run_chain(args: argparse.Namespace, repo: Path, core_root: Path, tasks_scripts: Path) -> int:
    codes, finished = [], set()
    for tid in args.task_ids:
        args.task_id = tid
        try:
            if len(args.task_ids) > 1 and (waits := open_blockers(repo, tasks_scripts, tid, finished)):
                print(f"at task run: skipping {tid}: Blocked by {', '.join(waits)} is not done", file=sys.stderr)
                codes.append(4)
                continue
            runner = Runner(args, repo, core_root, tasks_scripts)
            codes.append(runner.run())
            if codes[-1] == 0 and runner.done:  # `--phase N` or `--no-commit` exit 0 without finishing the task
                finished.add(tid)
        except (RunError, model_policy.PolicyError) as exc:  # an invalid repo model policy is a message, not a traceback
            print(f"at task run: {exc}", file=sys.stderr)
            codes.append(1)
    # 0 only when every row of every task is committed; 1 beats 4 (a blocked row needs a person, a parked one a decision)
    return 1 if 1 in codes else 4 if 4 in codes else max(codes)


def checkout_problem(repo, task):
    import sup_workers
    try:
        registry, mapped = sup_workers._repos(repo)
    except sup_workers.Refused as exc:
        return f"{task.taskid}: cannot resolve task checkouts: {exc}"
    foreign = []
    for slug in sorted(sup_workers._task_repos(repo, task.taskid, task.meta)):
        if slug in mapped or slug in registry:
            checkout = sup_workers._checkout(repo, slug, mapped).resolve()
            if checkout != repo.resolve():
                foreign.append(f"{slug} ({checkout})")
    if foreign:
        return (f"{task.taskid}: task Repos maps code to {', '.join(foreign)}; delegate a native execution "
                "worker to each code checkout, with the hub responsible for integration evidence")
    return None


def preflight(repo: Path, tasks_scripts: Path, ids: list[str], phase: int | None = None) -> list[str]:
    """Every id well formed with a task file, and every `After:` graph valid, before the first task runs."""
    sys.path.insert(0, str(tasks_scripts))
    import task_brief  # noqa: E402  (agents-tasks skill script)
    problems = []
    for tid in ids:
        if not re.fullmatch(r"[A-Z][A-Z0-9]*-\d+", tid):
            problems.append(f"{tid!r} is not a task id like TASK-001")
            continue
        try:
            task = task_brief.load_task(repo, tid)
            if phase is not None and not 1 <= phase <= len(task.phases):
                problems.append(f"{tid}: --phase must name an existing phase (1 through {len(task.phases)})")
            if len(ids) > 1 and ("Maintenance providers" in task.meta or
                                 task_brief.state_front(repo / task_brief.RUNS_DIR / tid / "state.md").get("maintenance_providers")):
                problems.append(f"{tid}: maintenance providers require one serial task")
            problems += [f"{tid}: {p}" for p in after_problems(task)]
            if problem := checkout_problem(repo, task):
                problems.append(problem)
            run_dir = repo / task_brief.RUNS_DIR / tid
            if run_dir.is_dir():
                try:
                    with task_objective.locked(run_dir, nonblocking=True):
                        front = task_brief.state_front(run_dir / "state.md")
                        if front.get("code_repo") and task_brief.code_checkout(front, repo).resolve() != repo.resolve():
                            problems.append(f"{tid}: at task run does not support code_repo yet; run agents-core:execute-plan "
                                            "with a delegated execution worker in each checkout")
                except BlockingIOError:
                    pass  # Runner.acquire_lock reports the live owner; no state was read.
        except SystemExit as exc:  # load_task exits when the file is missing
            problems.append(f"{tid}: no task file ({exc})")
    return problems


def blocker_ids(cell: str) -> list[str]:
    """The task ids a `Blocked by` cell names, once each in order; a phase (`TASK-1 Phase 2`), backticks, `—` and `none` add nothing."""
    return list(dict.fromkeys(re.findall(r"[A-Z][A-Z0-9]*-[0-9]+", cell)))


def open_blockers(repo: Path, tasks_scripts: Path, tid: str, finished: set[str]) -> list[str]:
    """Tasks named in `tid`'s `Blocked by` row that neither this chain finished nor a task file marks done."""
    sys.path.insert(0, str(tasks_scripts))
    import task_brief  # noqa: E402  (agents-tasks skill script)
    waits = []
    for dep in blocker_ids(task_brief.load_task(repo, tid).meta.get("Blocked by", "")):
        if dep in finished:
            continue
        try:
            done = task_brief.load_task(repo, dep).meta.get("Status", "").lower() == "done"
        except SystemExit:  # no such task file
            done = False
        if not done:
            waits.append(dep)
    return waits
