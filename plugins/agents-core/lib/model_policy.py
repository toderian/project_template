"""Model policy: which provider, model and reasoning effort each role runs on.

The plugin ships `model-policy.json` (next to `lib/`); a repo may override any key in
`.agents/model-policy.json`, merged per provider tier and per role. A CLI flag outranks both, so
callers pass `--model`/`--effort` first and fall back to `resolve()`. When the plugin file cannot be
read, Claude roles fall back to FALLBACK_CLAUDE and other providers to their CLI's own default (None).

`at models show` prints the merged policy; `at models resolve <role>` one role. Python 3 stdlib only.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

PLUGIN_FILE = Path(__file__).resolve().parent.parent / "model-policy.json"
REPO_FILE = Path(".agents") / "model-policy.json"
TIER_ORDER = ("frontier", "top", "strong", "standard", "cheap")
ON_REQUEST = "frontier"  # above top: no role names it; only `--tier frontier`, which the owner asks for, reaches it
FALLBACK_CLAUDE = "opus"  # never the owner's default, which may be a top-tier or 1M-context model
EFFORT_ENV = "CLAUDE_CODE_EFFORT_LEVEL"


class PolicyError(ValueError):
    """The policy file is unreadable or invalid, or a role/provider/variant is unknown."""


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise PolicyError(f"{path}: cannot read ({exc.strerror or exc})") from exc
    except ValueError as exc:
        raise PolicyError(f"{path}: not valid JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise PolicyError(f"{path}: must be a JSON object")
    return data


def _merge(base: dict, over: dict) -> dict:
    """`over` wins key by key; nested objects merge one level per call (tiers per provider, roles per role)."""
    out = dict(base)
    for key, value in over.items():
        out[key] = _merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out


def load(repo: Path | None = None, plugin_file: Path | None = None) -> dict:
    """The merged policy: plugin file, then `<repo>/.agents/model-policy.json` when it exists.

    An unreadable plugin file gives an empty policy (resolve() then uses the fallback); an invalid repo
    file raises PolicyError, because silently ignoring an owner's override would run the wrong model."""
    try:
        policy = _read(plugin_file or PLUGIN_FILE)
    except PolicyError:
        policy = {}
    if repo is not None and (Path(repo) / REPO_FILE).is_file():
        policy = _merge(policy, _read(Path(repo) / REPO_FILE))
    for key in ("tiers", "roles"):
        if not isinstance(policy.get(key, {}), dict):
            raise PolicyError(f"model policy: `{key}` must be an object")
        for name, entry in policy.get(key, {}).items():
            if not isinstance(entry, dict):
                raise PolicyError(f"model policy: `{key}.{name}` must be an object")
    for name, role in policy.get("roles", {}).items():
        for sub_key in ("variants", "providers"):
            if not isinstance(role.get(sub_key, {}), dict):
                raise PolicyError(f"model policy: `roles.{name}.{sub_key}` must be an object")
        if not isinstance(role.get("effort"), (str, type(None))):
            raise PolicyError(f"model policy: `roles.{name}.effort` must be a string")
    return policy


def _tier_model(tiers: dict, provider: str, tier: str) -> tuple[str | None, str]:
    """(model, tier used): the named tier, else the nearest cheaper one, else the nearest stronger one.

    The search for a stronger tier never reaches ON_REQUEST: that tier runs only when it is named."""
    ids = tiers.get(provider) or {}
    if tier not in TIER_ORDER:
        raise PolicyError(f"model policy: unknown tier {tier!r} (use {', '.join(TIER_ORDER)})")
    i = TIER_ORDER.index(tier)
    for name in TIER_ORDER[i:] + tuple(t for t in TIER_ORDER[:i][::-1] if t != ON_REQUEST):
        if isinstance(ids.get(name), str) and ids[name]:
            return ids[name], name
    return None, tier


def resolve(role: str, provider: str | None = None, variant: str | None = None, *,
            repo: Path | None = None, policy: dict | None = None, tier: str | None = None) -> dict:
    """{"role", "provider", "model", "effort", "tier"} for `role`.

    `provider` runs the role on another CLI at the role's tier (a role's `providers.<cli>` entry may
    change tier or effort there); `variant` applies the role's `variants.<name>` (budget, risky, cross)
    first; `tier` then replaces the role's tier for this one dispatch (the owner's request for `frontier`).
    A role with `only` refuses other providers. `model` is None when the policy names no model
    for that provider (the CLI's own default); a claude role then gets FALLBACK_CLAUDE."""
    policy = load(repo) if policy is None else policy
    roles = policy.get("roles") or {}
    spec = roles.get(role)
    if not isinstance(spec, dict):
        if roles:
            raise PolicyError(f"unknown role {role!r} (known: {', '.join(sorted(roles))})")
        spec = {"provider": "claude", "tier": "top", "effort": None}  # no policy file: the hard fallback
    entry = {k: v for k, v in spec.items() if k not in ("variants", "providers", "only", "about")}
    if variant:
        variants = spec.get("variants") or {}
        if variant not in variants:
            raise PolicyError(f"role {role!r} has no variant {variant!r} (known: {', '.join(sorted(variants)) or 'none'})")
        entry.update(variants[variant])
    chosen = provider or entry.get("provider") or "claude"
    only = spec.get("only")
    if only and chosen not in only:
        raise PolicyError(f"role {role!r} runs only on {', '.join(only)}, not {chosen}")
    entry.update((spec.get("providers") or {}).get(chosen) or {})
    tier = tier or entry.get("tier") or "standard"
    model, used = _tier_model(policy.get("tiers") or {}, chosen, tier)
    if model is None and chosen == "claude":
        model = FALLBACK_CLAUDE
    return {"role": role, "provider": chosen, "model": model, "effort": entry.get("effort"), "tier": used}


def fallback(got: dict, policy: dict) -> dict | None:
    """The same role on the provider's next different model, for a dispatch its model's usage limit stopped: the
    nearest stronger tier first (never ON_REQUEST), then the nearest cheaper one. None when the provider lists no
    other model. Limits are per model, so the next model has its own; the provider stays, because a role's review
    independence and `only` rule were decided for that provider."""
    ids = (policy.get("tiers") or {}).get(got["provider"]) or {}
    if got["tier"] not in TIER_ORDER:
        return None
    i = TIER_ORDER.index(got["tier"])
    for name in tuple(t for t in TIER_ORDER[:i][::-1] if t != ON_REQUEST) + TIER_ORDER[i + 1:]:
        model = ids.get(name)
        if isinstance(model, str) and model and model != got["model"]:
            return {**got, "model": model, "tier": name, "fallback_of": got["model"]}
    return None


def codex_cyber(repo: Path | None = None, policy: dict | None = None) -> str | None:
    """The `--cyber-access-program` every Codex dispatch passes, or None (the server default).

    Off by default: the policy's Codex models do not offer Daybreak Blue (the server answers 403), and
    offensive-security work routes to Claude. A repo that sets one must also pick models that offer it."""
    policy = load(repo) if policy is None else policy
    value = policy.get("codex_cyber")
    return value if isinstance(value, str) and value else None


def codex_home(env: dict | None = None) -> Path:
    env = os.environ if env is None else env
    return Path(env.get("CODEX_HOME") or Path(env.get("HOME") or Path.home()) / ".codex")


def codex_catalog(home: Path) -> dict[str, dict] | None:
    """Model slug -> entry from the Codex CLI's `models_cache.json`, or None when there is no readable cache."""
    try:
        data = json.loads((home / "models_cache.json").read_text(encoding="utf-8"))
        return {m["slug"]: m for m in data["models"] if isinstance(m, dict) and isinstance(m.get("slug"), str)}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _codex_config_model(home: Path) -> str | None:
    """The top-level `model = "..."` of the Codex config (a TOML subset; tomllib is 3.11+)."""
    try:
        for line in (home / "config.toml").read_text(encoding="utf-8").splitlines():
            if line.startswith("["):
                return None
            key, sep, value = line.partition("=")
            if sep and key.strip() == "model":
                return value.strip().strip('"\'') or None
    except OSError:
        pass
    return None


def _settings_effort(path: Path) -> bool:
    try:
        env = json.loads(path.read_text(encoding="utf-8")).get("env") or {}
    except (OSError, ValueError, AttributeError):
        return False
    return isinstance(env, dict) and bool(env.get(EFFORT_ENV))


def doctor_findings(repo: Path, env: dict | None = None, extra_codex: list[str] | None = None) -> list[tuple[str, str]]:
    """`at doctor` lines: the policy parses, no global effort override, every Codex model in use is listed.

    `extra_codex` adds Codex model ids configured elsewhere (peer settings)."""
    env = os.environ if env is None else env
    try:
        policy = load(repo)
        for role in policy.get("roles") or {}:
            resolve(role, policy=policy)
    except PolicyError as exc:
        return [("ERROR", f"model policy: {exc}")]
    findings: list[tuple[str, str]] = [("OK", "model policy resolves every role")]
    home = Path(env.get("HOME") or Path.home())
    where = ["the environment"] if env.get(EFFORT_ENV) else []
    where += [str(p) for p in (home / ".claude" / "settings.json", repo / ".claude" / "settings.json",
                               repo / ".claude" / "settings.local.json") if _settings_effort(p)]
    if where:
        findings.append(("WARN", f"{EFFORT_ENV} is set in {', '.join(where)}: it overrides the per-role effort "
                                 "of the model policy for every subagent; unset it"))
    chome = codex_home(env)
    catalog = codex_catalog(chome)
    if catalog is not None:
        used = {m: "model policy" for m in ((policy.get("tiers") or {}).get("codex") or {}).values() if isinstance(m, str)}
        configured = _codex_config_model(chome)
        if configured:
            used.setdefault(configured, f"{chome / 'config.toml'}")
        for m in extra_codex or []:
            used.setdefault(m, "peer settings")
        listed = {slug for slug, m in catalog.items() if m.get("visibility") == "list"}
        unlisted = sorted(f"{m} ({src})" for m, src in used.items() if m not in listed)
        if unlisted:
            findings.append(("WARN", f"Codex model(s) not listed by the Codex CLI: {', '.join(unlisted)}; "
                                     "pick one from `codex` /model or override it in .agents/model-policy.json"))
        cyber = codex_cyber(policy=policy)
        if cyber:
            refuse = sorted(m for m in used if cyber not in
                            (((catalog.get(m) or {}).get("available_access_programs") or {}).get("cyber") or []))
            if refuse:
                findings.append(("WARN", f"codex_cyber is {cyber}, which these Codex models do not offer: "
                                         f"{', '.join(refuse)}; their dispatches fail with 403"))
    return findings


def show(policy: dict) -> list[str]:
    """One line per role: `role  provider model effort (tier)`, then the escalation rule."""
    out = []
    for role in sorted(policy.get("roles") or {}):
        r = resolve(role, policy=policy)
        out.append(f"{role:<20} {r['provider']} {r['model'] or 'default'} {r['effort'] or 'default'} ({r['tier']})")
    esc = policy.get("escalation")
    if isinstance(esc, dict):
        out.append(f"escalation: after {esc.get('after_rounds')} failed rounds -> {esc.get('to')} tier")
    frontier = {p: ids[ON_REQUEST] for p, ids in sorted((policy.get("tiers") or {}).items()) if isinstance(ids.get(ON_REQUEST), str)}
    if frontier:
        out.append(f"{ON_REQUEST} tier (only when the owner asks; `at models resolve <role> --tier {ON_REQUEST}`): "
                   + ", ".join(f"{p} {m}" for p, m in frontier.items()))
    return out


def main(argv: list[str], repo: Path) -> int:
    """`at models show [--json]` | `at models resolve <role> [--provider P] [--variant V] [--tier T] [--fallback] [--json]`."""
    import argparse
    p = argparse.ArgumentParser(prog="at models")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show", help="the merged policy, one line per role")
    s.add_argument("--json", action="store_true")
    r = sub.add_parser("resolve", help="provider, model and effort for one role")
    r.add_argument("role")
    r.add_argument("--provider", help="run the role on this CLI (claude, codex, glm)")
    r.add_argument("--variant", help="a role variant, e.g. budget, risky, cross")
    r.add_argument("--tier", choices=TIER_ORDER, help="run the role on this tier for one dispatch; `frontier` only when the owner asked for it")
    r.add_argument("--fallback", action="store_true", help="the next model for a dispatch that a usage limit stopped (exit 1: the provider has no other model)")
    r.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        policy = load(repo)
        if args.cmd == "show":
            print(json.dumps(policy, indent=2) if args.json else "\n".join(show(policy)))
            return 0
        got = resolve(args.role, args.provider, args.variant, policy=policy, tier=args.tier)
        if args.fallback:
            first, got = got, fallback(got, policy)
            if got is None:
                print(f"at models: {first['provider']} lists no model other than {first['model'] or 'its default'} for {args.role}; "
                      "wait for the limit to reset or ask the owner", file=sys.stderr)
                return 1
    except PolicyError as exc:
        print(f"at models: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(got) if args.json else f"{got['provider']} {got['model'] or 'default'} {got['effort'] or 'default'}")
    return 0

