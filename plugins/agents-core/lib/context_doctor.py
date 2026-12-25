"""Checkout declarations for native compaction and the armed run-guard handoff."""
import json
import os
import re
import stat

from task_report_inputs import directory

CONTEXT_BUDGET = 150000
COORDINATOR_BUDGET = 170000  # an armed Claude coordinator: the restart base (70k to 88k) plus two phases (about 45k each)
CLAUDE_FILES = ("settings.local.json", "settings.json")
WINDOW = "CLAUDE_CODE_AUTO_COMPACT_WINDOW"
DISABLE = ("DISABLE_AUTO_COMPACT", "DISABLE_COMPACT")
ENV_KEYS = (WINDOW, *DISABLE, "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE", "CLAUDE_CODE_MAX_CONTEXT_TOKENS")


def guard_budget(value, windows, coordinator=False):
    """The existing hook policy uses any positive checkout window, even if a client ignores it."""
    if value:
        if re.fullmatch(r"-?[0-9]{1,19}", value):
            return int(value), "git agents.contextBudget"
        return CONTEXT_BUDGET, "invalid git agents.contextBudget"
    if coordinator:
        return COORDINATOR_BUDGET, "coordinator"
    for source, window in windows:
        if type(window) is int and window > 0:
            return 0, f"positive {source} autoCompactWindow"
    return CONTEXT_BUDGET, "default"


def settings(path, parse):
    """Read only a checkout regular file. Never follow links or print arbitrary config values."""
    try:
        with directory(path.parent) as parent:
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            with os.fdopen(fd, "rb") as stream:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    raise ValueError
                data = stream.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024 or parse is None:
            raise ValueError
        obj = parse(data.decode("utf-8"))
        if not isinstance(obj, dict):
            raise ValueError
        return obj
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        return None


def env_value(name, value):
    if not isinstance(value, str):
        return "unsupported value"
    if name in DISABLE:
        if value.lower() in ("1", "true", "yes", "on"):
            return "disable requested"
        if value.lower() in ("0", "false", "no", "off", ""):
            return "disable flag cleared"
    elif re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,3})?[kKmM]?", value):
        return value
    return "set (value unverified)"


def window_description(value):
    if type(value) is int:
        return str(value) if value >= 100000 else f"{value} (below 100000 minimum)"
    if value == "auto":
        return "auto (no numeric top-level override)"
    return "unsupported value"


def lines(repo, git_budget):
    claude = [(name, settings(repo / ".claude" / name, json.loads)) for name in CLAUDE_FILES]
    result = []
    top = None
    for name, config in reversed(claude):
        if config is None:
            result.append(f"Claude {name} unreadable or unsupported.")
            continue
        if "autoCompactWindow" in config:
            window = config["autoCompactWindow"]
            result.append(f"Claude {name} autoCompactWindow = {window_description(window)}.")
            if type(window) is int and window >= 100000:
                top = f"{window} ({name})"
        if "autoCompactEnabled" in config:
            enabled = config["autoCompactEnabled"]
            state = "enabled" if enabled is True else "disabled" if enabled is False else "unsupported"
            result.append(f"Claude {name} autoCompactEnabled = {state}.")
        model_settings = config.get("modelSettings")
        if isinstance(model_settings, dict) and any(isinstance(v, dict) and "autoCompactWindow" in v
                                                    for v in model_settings.values()):
            result.append(f"Claude {name} declares model-specific windows. Matching models can override its top-level value.")
        env = config.get("env")
        if isinstance(env, dict):
            result.extend(f"Claude {name} env {key} = {env_value(key, env[key])}."
                          for key in ENV_KEYS if key in env)
    if any(config is None for _, config in claude):
        top = "unknown (unreadable checkout settings)"
    result.append(f"Claude top-level checkout window = {top or 'no numeric declaration'}.")
    result.extend(f"Claude process env {key} = {env_value(key, os.environ[key])}."
                  for key in ENV_KEYS if key in os.environ)
    result.append("Claude effective native trigger = unknown. A valid environment window can override settings. "
                  "User, model, session and managed settings, model capacity and summary reserve affect the trigger.")

    try:
        import tomllib
    except ImportError:
        tomllib = None
    config = settings(repo / ".codex/config.toml", tomllib.loads if tomllib else None)
    if config is None:
        result.append("Codex checkout TOML unreadable or unsupported.")
    else:
        for key in ("model_auto_compact_token_limit", "model_auto_compact_token_limit_scope", "model_context_window"):
            val = config.get(key)
            if val is None:
                display = "unset"
            elif key.endswith("_scope") and val in ("total", "body_after_prefix"):
                display = val
            elif not key.endswith("_scope") and type(val) is int and -(2**63) <= val < 2**63:
                display = str(val) if val > 0 else f"{val} (nonpositive, behavior unverified)"
            else:
                display = "unsupported value"
            result.append(f"Codex checkout {key} = {display}.")
    result.append("Codex effective native trigger = unknown. Project trust, user/selected profile, launch "
                  "overrides and model limits apply. model_context_window describes capacity.")

    windows = ((name, cfg.get("autoCompactWindow")) for name, cfg in claude if cfg is not None)
    budget, source = guard_budget(git_budget, windows)
    if not git_budget and budget and any(cfg is None for _, cfg in claude):
        display = "unknown (unreadable checkout settings)"
    else:
        display = f"{'off' if budget <= 0 else str(budget) + ' tokens'} ({source})"
    result.append(f"Armed unsupervised handoff budget = {display}. Checks after commit and before next phase.")
    result.append("Supervised workers use a separate main-thread advisory (profile context_budget, default 150000).")
    result.append("Post-compaction headroom and restart continuity = unknown without a measured active trigger, "
                  "linked next request and worker checkpoint.")
    return result
