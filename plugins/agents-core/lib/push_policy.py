"""Project push-policy receipts for a committed range, destination and trusted policy revision."""
import fnmatch
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import review_policy as policy


def ref(repo, name):
    result = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", "--end-of-options", name],
                            capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def config(repo, key):
    result = subprocess.run(["git", "-C", str(repo), "config", "--local", "--get", key], capture_output=True, text=True)
    return result.stdout.strip()


def resolve(repo, source, target, remote, caller):
    """Use a locally selected trusted ref or the integration branch, never policy written only by a feature."""
    if not ref(repo, "HEAD^{commit}"):
        return None
    repo = Path(policy.git(repo, "rev-parse", "--show-toplevel").decode().strip())
    remote = remote or config(repo, f"branch.{target}.remote") or "origin"
    explicit = config(repo, "agents.reviewPolicyBase")
    base = ref(repo, f"{explicit}^{{commit}}") if explicit else None
    if explicit and not base:
        raise policy.PolicyError(f"agents.reviewPolicyBase {explicit!r} is unavailable")
    patterns = (config(repo, "agents.protectedBranches") or "main master develop").split()
    protected = any(fnmatch.fnmatchcase(target, pattern) for pattern in patterns)
    destination_base = ref(repo, f"refs/remotes/{remote}/{target}^{{commit}}") if protected else None
    if not explicit:
        base = destination_base or ref(repo, f"refs/remotes/{remote}/HEAD^{{commit}}")
    if not base:
        names = policy.git(repo, "for-each-ref", "--format=%(refname)", "refs/heads", f"refs/remotes/{remote}").decode().splitlines()
        for pattern in patterns:
            for prefix in (f"refs/remotes/{remote}/", "refs/heads/"):
                match = next((name for name in names if name.startswith(prefix)
                              and fnmatch.fnmatchcase(name[len(prefix):], pattern)), None)
                if match:
                    base = ref(repo, match)
                    break
            if base:
                break
    sha = ref(repo, f"{source}^{{commit}}")
    if not base:
        if sha and policy.policy_blob(repo, sha):
            raise policy.PolicyError("set git config --local agents.reviewPolicyBase <trusted-integration-ref> for this checkout")
        return None
    if not policy.policy_blob(repo, base):
        return None
    if not sha:
        raise policy.PolicyError(f"cannot resolve pushed source {source!r}")
    paths = policy.changed_paths(repo, base, sha)
    rules = policy.resolve(repo, code_rev=base, gate="push", paths=paths, caller=caller)
    if not any("file" in item for item in rules["sources"]):
        return None
    if protected and not explicit and not destination_base and sha == base and (rules["perspectives"] or rules["providers"]):
        raise policy.PolicyError(f"no trusted starting range for publishing {target}; refresh its remote tracking ref "
                                 "or set git config --local agents.reviewPolicyBase <trusted-start-commit>")
    unsupported = set(rules["perspectives"]) - {"spec", "quality", "security", "simplicity"}
    if unsupported or (rules["separate_native"] and rules["perspectives"]):
        raise policy.PolicyError("this push adapter supports a combined independent spec/quality/security/simplicity "
                                 "review; configure dedicated native, blind or unanchored evidence at final/closeout "
                                 "and reconcile the trusted push rule before pushing")
    # Use the actual committed binary diff. Run artifacts can land after the review.
    exclusions = [":(top,exclude)" + name for name in ("docs/tasks_manager/_runs", "docs/tasks_manager/_reports",
                  "docs/tasks_manager/_objectives", "docs/_plans/_runs", "docs/tasks_manager/_active.md",
                  "docs/tasks_manager/_done.md")]
    diff = policy.git(repo, "diff", "--binary", "--full-index", "--no-ext-diff", "--no-renames", base, sha, "--", ":/", *exclusions)
    rules.update(base=base, sha=sha, remote=remote, target=target, content=hashlib.sha256(diff).hexdigest(), patch=diff,
                 mandatory=bool(rules["perspectives"] or rules["providers"]))
    return rules


def receipt_path(repo, gate):
    common = Path(policy.git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip())
    key = policy.digest([gate[k] for k in ("remote", "target", "base", "content", "fingerprint")])
    return common / "agents" / "push-reviews" / (key + ".json")


def receipt_valid(repo, gate):
    if not gate or not gate["mandatory"]:
        return True
    path = receipt_path(repo, gate)
    if not path.is_file():
        return False
    data = json.loads(path.read_text())
    provider = data.get("provider")
    # A self-peer (same CLI as the caller, the only one this checkout lists) satisfies only the generic `peer`.
    import peer
    independent = data.get("caller") != provider and all(name in ("peer", provider) for name in gate["providers"])
    self_peer = (provider == data.get("caller") and [cli for cli, _, _ in peer.configured(repo)] == [provider]
                 and all(name == "peer" for name in gate["providers"]))
    # FAIL-AT-CAP: `at peer cap` wrote it after the gate's runs were spent, with the follow-up tasks of the open findings.
    verdict = data.get("verdict")
    return ((verdict == "PASS" or (verdict == "FAIL-AT-CAP" and bool(data.get("followups"))))
            and provider in {"claude", "codex"} and (independent or self_peer)
            and data.get("perspectives") == gate["perspectives"])


def save(repo, gate, provider, report, followups=None):
    if not gate or not (followups or policy.passed(report)):
        return
    path = receipt_path(repo, gate)
    path.parent.mkdir(parents=True, exist_ok=True)
    receipt = {key: gate[key] for key in ("sha", "remote", "target", "base", "content", "fingerprint", "perspectives", "caller")}
    receipt.update(provider=provider, verdict="FAIL-AT-CAP" if followups else "PASS",
                   report_sha256=hashlib.sha256(report.read_bytes()).hexdigest())
    if followups:
        receipt["followups"] = followups
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        json.dump(receipt, handle)
    Path(handle.name).replace(path)


def admit(repo, source, target, remote):
    gate = resolve(repo, source, target, remote, None)
    if not receipt_valid(repo, gate):
        raise policy.PolicyError(f"missing passing project push review for {gate['sha'][:12]} to {gate['remote']}/{target}. "
                                 f"Run at peer run --from <claude|codex> --gate push --role reviewer --target {target} "
                                 f"--remote {gate['remote']} --brief <file> --out <report> from the reviewed checkout "
                                 "(<report> inside a run folder or .local/ of the checkout)")


if __name__ == "__main__":
    try:
        admit(Path(sys.argv[1]), *sys.argv[2:])
    except (ValueError, OSError) as exc:
        print(f"project push policy: {exc}", file=sys.stderr)
        sys.exit(2)
