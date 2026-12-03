#!/usr/bin/env python3
"""Replay a benign translation fixture via public task runners. Requires the two local source snapshots."""
import argparse
import ast
from collections import Counter
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

os.umask(0o077)
ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--legacy", type=Path, required=True, help="local historical template checkout")
parser.add_argument("--integrated", type=Path, required=True, help="local candidate template checkout")
parser.add_argument("--output", type=Path, default=None)
parser.add_argument("--verify-sources", type=Path, help="require the runtime fingerprints in this sample manifest")
parser.add_argument("--cases", nargs="+", choices=("short", "long"), default=["short", "long"])
MATCHED_ARMS = ("legacy", "routing", "observers", "integrated")
parser.add_argument("--arms", nargs="+", choices=(*MATCHED_ARMS, "repair-resume", "staged-refusal"),
                    help="default: all matched arms, plus repair-resume for short")
parser.add_argument("--expect-untyped-refusal", action="store_true",
                    help="require the current observer to refuse the historical runner's untyped profile check")
parser.add_argument("--typed-staged", action="store_true", help="exercise the production catalog validator in the separate interrupted reviewer fixture")
args = parser.parse_args()
if not __debug__:
    parser.error("verification needs Python assertions; run without -O")
if len(set(args.cases)) != len(args.cases) or (args.arms and len(set(args.arms)) != len(args.arms)):
    parser.error("select each case and arm once")
if args.arms and "repair-resume" in args.arms and "long" in args.cases:
    parser.error("repair-resume requires --cases short")
if args.arms and "staged-refusal" in args.arms and (args.arms != ["staged-refusal"] or args.cases != ["short"]):
    parser.error("run the negative control separately with --cases short --arms staged-refusal")
if args.typed_staged and (args.arms != ["repair-resume"] or args.cases != ["short"]):
    parser.error("--typed-staged requires --arms repair-resume --cases short")
plan = {case: args.arms or list(MATCHED_ARMS) for case in args.cases}
if args.arms is None and "short" in plan:
    plan["short"].append("repair-resume")
matrix = [(case, arm) for case, arms in plan.items() for arm in arms]
if args.expect_untyped_refusal and not any(arm == "observers" for case, arm in matrix):
    parser.error("--expect-untyped-refusal needs the historical observers arm")
if not matrix:
    parser.error("select at least one supported case and arm")

out = (args.output or Path(tempfile.mkdtemp(prefix="matched-cases."))).resolve()
out.mkdir(exist_ok=True, parents=True)
if any(out.iterdir()):
    parser.error(f"output directory must be empty; prior evidence belongs to its original run: {out}")
selection = [dict(case=case, arm=arm) for case, arm in matrix]
# Exclusive creation also keeps concurrent attempts out of the same directory.
with (out/"selection.json").open("x") as f:
    json.dump(dict(selection=selection, typed_staged=args.typed_staged, expect_untyped_refusal=args.expect_untyped_refusal), f, indent=2)
    f.write("\n")
legacy = args.legacy.resolve()
integrated = args.integrated.resolve()
# Read the literal declaration without importing code from the candidate into the host environment.
definitions = ast.parse((integrated/"scripts/tests/test_task_provider_profile.py").read_text())
TASK, = [ast.literal_eval(node.value) for node in definitions.body if isinstance(node, ast.Assign)
         and any(isinstance(target, ast.Name) and target.id == "TASK" for target in node.targets)]
if not isinstance(TASK, str):
    raise ValueError("expected a literal task declaration")


def env_for(home):
    return dict(PATH=str(home/"bin"), HOME=str(home), XDG_STATE_HOME=str(home/"state"),
                CLAUDE_CONFIG_DIR=str(home/"claude-config"), CODEX_HOME=str(home/"codex-home"),
                GIT_ALLOW_PROTOCOL="file", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
                GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid",
                GIT_AUTHOR_DATE="2026-01-02T03:04:05Z", GIT_COMMITTER_DATE="2026-01-02T03:04:05Z",
                LANG="C.UTF-8", PYTHONDONTWRITEBYTECODE="1")


def call(cwd, env, *argv, ok=True):
    p = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=60)
    if ok and p.returncode:
        raise RuntimeError(f"{argv}: {p.returncode}\n{p.stdout}\n{p.stderr}")
    return p


def git(cwd, env, *argv):
    return call(cwd, env, "/usr/bin/git", *argv).stdout.strip()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def seed(case):
    root = out/("seed-" + case)
    shutil.copytree(legacy/"scripts/tests/fixtures/task-brief", root)
    task = next((root/"docs/tasks_manager/_todos").glob("TST-003-*.md"))
    declaration = TASK.replace("| Maintenance providers |", "| Maintenance scope | translation |\n| Maintenance providers |")
    task.write_text(declaration)
    (root/".gitignore").write_text("docs/tasks_manager/_runs/**/diff.patch\n")
    policy = root/".agents/review-policy.json"
    policy.parent.mkdir(exist_ok=True)
    policy.write_text(json.dumps({"version": 1, "gates": {"phase": {"perspectives": ["spec", "quality"]}, "final": {"perspectives": ["spec", "quality"]}}}) + "\n")
    file = root/"locales/fr.json"
    file.parent.mkdir()
    (file.parent/"language.txt").write_text("fr\n")
    catalog = {"greeting": "Hello {name}"}
    for i in range(1600 if case == "long" else 0):
        catalog["message" + str(i)] = f"Libellé de documentation {i}. Maintenir le texte de cette entrée."
    file.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n")
    env = env_for(out)
    git(root, env, "init", "-qb", "fixture")
    git(root, env, "add", ".")
    git(root, env, "commit", "-qm", "translation fixture")
    return root, git(root, env, "rev-parse", "HEAD"), task.relative_to(root).as_posix()


def replay(case, arm, fixture):
    seedroot, base, taskrel = fixture
    work = out/(case + "-" + arm)
    home = work/"home"
    bin_dir = home/"bin"
    bin_dir.mkdir(parents=True)
    for tool in ("dirname", "git", "grep", "python3", "readlink", "sed"):
        if tool != "git" or arm != "repair-resume":
            (bin_dir/tool).symlink_to(Path("/usr/bin")/tool)
    # The runner uses bash -lc for historical checks. Skip login profiles that could expand PATH.
    shell = bin_dir/"bash"
    shell.write_text('#!/bin/sh\nexec /bin/bash --noprofile --norc "$@"\n')
    shell.chmod(0o700)
    for name in ("claude", "codex"):
        shutil.copy2(ROOT/"provider.py", bin_dir/name)
    native = "claude" if arm in ("legacy", "observers") else "codex"
    profile = arm in ("integrated", "repair-resume", "staged-refusal")
    observer = arm in ("observers", "integrated", "repair-resume")
    src = integrated if profile else legacy
    env = env_for(home)
    fault = home/"fault"
    if arm == "repair-resume":
        shutil.copy2(ROOT/"git_fault.sh", bin_dir/"git")
        fault.touch()
    trace = home/"trace.jsonl"
    trace.touch()
    env.update(BENCH_NATIVE=native, BENCH_BASE=base, BENCH_FAULT=str(fault), BENCH_TRACE=str(trace))
    for name in ("claude", "codex"):
        assert shutil.which(name, path=env["PATH"]) == str(bin_dir/name)
    checkout = work/"translation"
    shutil.copytree(seedroot, checkout)
    assert git(checkout, env, "rev-parse", "HEAD") == base
    git(checkout, env, "config", "agents.peers", "claude:fixture-claude:medium")
    git(checkout, env, "config", "agents.reviewPolicyBase", base)
    if args.typed_staged or arm == "staged-refusal":
        # A local, deterministic clean filter changes only the deliberately defective staged greeting.
        # The genuine driver content predicate can then reject the reviewed blob while the working catalog stays valid.
        git(checkout, env, "config", "filter.test-greeting.clean", """sed 's/"Salut"/42/'""")
        (checkout/".git/info/attributes").write_text("locales/fr.json filter=test-greeting\n")
        env.update(BENCH_STAGED_CHECK="1", BENCH_LIB=str(integrated/"plugins/agents-core/lib"))

    def cli(src, *cmd, ok=True):
        return call(checkout, dict(env, AT_TASKS_ROOT=str(src/"plugins/agents-tasks")), str(src/"plugins/agents-core/bin/at"), *cmd, ok=ok)
    # Identical human/fixture output oracle across all arms. The historical producer verifies an existing file.
    # The opt-in profile independently rejects shell checks and runs its catalog check on the reviewed tree.
    flags = ["--model", "fixture-" + native, "--effort", "medium", "--project", "Translate one French greeting."]
    if not profile:
        flags += ["--check", "grep -qx fr locales/language.txt"]
    if arm == "routing":
        flags += ["--harness", "codex"]

    def run(*extra, ok=True):
        return cli(src, "task", "run", "TST-003", *flags, *extra, ok=ok)

    def events():
        return [json.loads(line) for line in trace.read_text().splitlines()]

    def receipts():
        return {p.relative_to(checkout).as_posix():p.read_bytes() for p in run_root.glob("*/dispatches/*.json")}
    run_root = checkout/"docs/tasks_manager/_runs/TST-003"
    phase = run_root/"phase-1"

    def wait_check(gate, ok=True):
        return cli(integrated, "task", "wait-check", taskrel, "--base", base, "--phase", "1", "--gate", gate["id"], ok=ok)
    start = time.monotonic()
    if arm == "staged-refusal":
        refused = run("--phase", "1", ok=False)
        error = re.search(r"^at task run: translation-catalog-v1 failed on reviewed tree "
                          r"([0-9a-f]{40}|[0-9a-f]{64}): locales/fr\.json$", refused.stderr, re.MULTILINE)
        assert refused.returncode == 1 and error, refused.stdout + refused.stderr
        assert git(checkout, env, "rev-parse", "HEAD") == base
        staged = json.loads(git(checkout, env, "show", error[1] + ":locales/fr.json"))
        assert staged == {"greeting": 42} and json.loads((checkout/"locales/fr.json").read_bytes()) == {"greeting": "Salut"}
        gate = json.loads((phase/"gate.json").read_bytes())
        assert not gate.get("status") and not gate["verdicts"] and gate["wave"] == 0
        assert not (run_root/"final-outcome.json").exists()
        before = events()
        calls = [entry for entry in before if entry["kind"] == "dispatch"]
        assert [(e["provider"], e["role"], e["kind_of_work"]) for e in calls] == [("codex", "implementer", "initial")]
        proof = [json.loads(data) for data in receipts().values()]
        assert [(r["provider"], r["role"], r["status"]) for r in proof] == [("codex", "implementer", "completed")]
        observation = wait_check(gate, ok=False)
        assert observation.returncode == 1 and json.loads(observation.stdout)["status"] == "unknown"
        assert events() == before
        return dict(case=case, arm=arm, observed="rejected_before_review", fixture_base=base,
                    rejected_tree=error[1], check_kind="translation-catalog-v1", final_outcome_status=None,
                    receipt_count=len(proof), dispatch_counts=dict(Counter(e["provider"] for e in calls)),
                    elapsed_seconds=round(time.monotonic() - start, 3))
    precommit_observations = []
    if arm == "repair-resume":
        interrupted = run("--phase", "1", ok=False)
        assert interrupted.returncode and (home/"fault.fired").is_file(), interrupted.stdout + interrupted.stderr
        assert interrupted.returncode == -9, (interrupted.returncode, interrupted.stdout, interrupted.stderr)
        first = receipts()
        assert len(first) == 3 and len(events_for(events(), "repair")) == 1
        gate = json.loads((phase/"gate.json").read_text())
        for _ in range(4):
            observed = wait_check(gate, False)
            assert observed.returncode == 1 and json.loads(observed.stdout)["status"] == "unknown"
            precommit_observations.append(json.loads(observed.stdout)["status"])
        assert not (phase/"re-review-1.md").exists()
    run("--phase", "1")
    if arm == "repair-resume":
        assert first.items() <= receipts().items() and len(events_for(events(), "repair")) == 1
    gate = json.loads((phase/"gate.json").read_text())
    assert gate["status"] == "accepted" and git(checkout, env, "rev-parse", gate["base"]) == base
    assert gate["wave"] == 1 and gate["verdicts"]["both"]["verdict"] == "PASS", gate["verdicts"]
    pre_events = events()
    checks = []
    handoff = []
    status_reads = []
    for _ in range(2):
        status = cli(src, "task", "status").stdout
        assert status.strip() and not (run_root/"final-outcome.json").exists()
        status_reads.append(status.strip())
        if observer:
            refusal = arm == "observers" and args.expect_untyped_refusal
            probe = wait_check(gate, ok=False)
            obs = json.loads(probe.stdout)
            if refusal:
                assert "check_proof" not in gate and gate["checks"] == ["grep -qx fr locales/language.txt"]
                assert probe.returncode == 1 and obs == dict(task="TST-003", gate=gate["id"], status="unknown",
                                                           reason="no_committed_result"), (probe.stderr, obs)
            else:
                assert probe.returncode == 0, (probe.stderr, obs)
                assert obs["receipt_blob"] == git(checkout, env, "rev-parse", obs["source_commit"] + ":" + obs["source_path"])
                assert obs["checked_tree"] == gate["reviewed_tree"] and obs["checks_passed"] == 1
            checks.append(obs)
            hand = json.loads(cli(integrated, "task", "handoff", "--task", "TST-003", str(checkout)).stdout)[0]
            handoff.append(hand["disposition"])
    if observer:
        expected = ["unknown", "unknown"] if refusal else ["new_observation", "already_observed"]
        assert [o["status"] for o in checks] == expected and handoff == ["refreshed", "reused"]
    status_observer_new_calls = len(events())-len(pre_events)
    assert status_observer_new_calls == 0 and events() == pre_events
    run()
    actual = events()
    calls = [x for x in actual if x["kind"] == "dispatch"]
    assert [x["kind_of_work"] for x in calls] == ["initial", "review", "repair", "review", "final"]
    assert [x["verdict"] for x in calls if x["role"] == "reviewer"] == ["fail", "pass", "pass"]
    source = (seedroot/"locales/fr.json").read_bytes()
    target = (checkout/"locales/fr.json").read_bytes()
    assert json.loads(target) == (json.loads(source) | {"greeting": "Salut {name}"})
    proof = receipts()
    final = json.loads((run_root/"final-outcome.json").read_text())
    assert final["status"] == "passed" and all(hash_report((run_root/name).read_text()) == sha for name, sha in final["reports"].items()), final
    final_views = [json.loads(p.read_bytes()) for p in (run_root/"review-evidence").glob("*.json")]
    assert {v["perspective"] for v in final_views} == {"spec", "quality"} and len(final_views) == 2
    assert all(v["code_base"] == base and v["provider"] == "claude" and v["policy"] == final["policy"] and v["sha256"] == digest((run_root/v["report"]).read_bytes()) for v in final_views)
    proof_events = [json.loads(s) for s in proof.values()]
    assert len(proof_events) == len(calls) and all(e["status"] == "completed" for e in proof_events)
    assert Counter((e["provider"], e["role"]) for e in proof_events) == Counter((e["provider"], e["role"]) for e in calls)
    final_event = next(e for e in calls if e["stage"] == "final")
    assert final_event["provider"] == "claude" and final_event["source_blob_sha256"] == digest(target)
    assert git(checkout, env, "rev-parse", gate["reviewed_tree"] + ":locales/fr.json") == git(checkout, env, "rev-parse", final_event["reviewed_commit"] + ":locales/fr.json") == git(checkout, env, "rev-parse", "HEAD:locales/fr.json")
    repair_event = next(e for e in calls if e["kind_of_work"] == "repair")
    assert digest((phase/"findings-1.md").read_bytes()) == repair_event["finding_sha256"]
    check_kind = "translation-catalog-v1" if args.typed_staged else "placeholder-preservation-v1"
    assert any(check_kind in e["reply"] and e["role"] == "reviewer" for e in proof_events)
    # Public run validates the saved final identity and review report hashes on each repeat.
    for _ in range(2):
        assert "final covered by existing evidence" in run().stdout
        assert receipts() == proof and events() == actual
    duration = time.monotonic()-start
    prompt_bytes = Counter()
    for entry in calls:
        prompt_bytes[entry["provider"]] += entry["input_argument_utf8_bytes"]
    return dict(case=case, arm=arm, typed_staged=args.typed_staged, fixture_base=base, fixture_source_bytes=len(source),
                final_catalog_sha256=digest(target), policy_blob=git(checkout, env, "rev-parse", base + ":.agents/review-policy.json"),
                final_provider=final_event["provider"], final_outcome_status=final["status"], gate_checks=gate["checks"],
                final_review_commit=final_event["reviewed_commit"], reviewed_tree=gate["reviewed_tree"],
                receipt_count=len(proof), dispatch_counts=dict(Counter(e["provider"] for e in calls)),
                provider_capability_queries=dict(Counter(e["provider"] for e in actual if e["kind"] == "capability")),
                fixed_model_effort="fixture-" + native + "/medium; final fixture-claude/medium",
                adapter_prompt_utf8_bytes=dict(prompt_bytes), elapsed_seconds=round(duration, 3), status_reads=len(status_reads), status_text=status_reads[0], status_payload_same=len(set(status_reads)) == 1,
                waiting_before_commit=precommit_observations, receipt_waits=[{k: row[k] for k in ("status", "reason", "source_commit", "receipt_blob", "checked_tree") if k in row} for row in checks], handoff_dispositions=handoff,
                unchanged_status_observer_dispatches=status_observer_new_calls,
                finding_id=repair_event["finding_id"], final_perspectives=sorted(v["perspective"] for v in final_views),
                repeat_runs=2, repeat_dispatches=0, repair_receipt_reused_after_fault=arm == "repair-resume")


def events_for(rows, kind):
    return [r for r in rows if r.get("kind_of_work") == kind]


def hash_report(text):
    return digest(json.dumps(text, sort_keys=True, default=str).encode())


def fingerprint(checkout):
    # Fingerprint source bytes actually supplied to the local driver, even in a dirty candidate checkout.
    digestor = hashlib.sha256()
    roots = ("plugins/agents-core/lib", "plugins/agents-core/bin", "plugins/agents-core/agents",
             "plugins/agents-tasks/skills/task-ledger/scripts", "scripts/tests/fixtures/task-brief")
    for folder in roots:
        for path in sorted((checkout/folder).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix not in {".pyc", ".pyo"}:
                digestor.update(path.relative_to(checkout).as_posix().encode() + b"\0")
                digestor.update(hashlib.sha256(path.read_bytes()).digest())
    return digestor.hexdigest()


inputs = {"legacy": fingerprint(legacy), "integrated": fingerprint(integrated),
          "task_definition": digest(TASK.encode())}
if args.verify_sources:
    recorded = json.loads(args.verify_sources.read_text())["source_fingerprints"]
    if inputs != recorded:
        parser.error(f"runtime source fingerprints differ from {args.verify_sources}: {inputs}")

rows = []
for case, arms in plan.items():
    fixture = seed(case)
    for arm in arms:
        row = replay(case, arm, fixture)
        for other in (r for r in rows if r["case"] == case):
            for field in ("fixture_base", "policy_blob", "final_provider", "final_catalog_sha256", "reviewed_tree"):
                assert row[field] == other[field], field
        rows.append(row)
        print(case, arm, row["dispatch_counts"], row["elapsed_seconds"], flush=True)

if [(row["case"], row["arm"]) for row in rows] != matrix:
    raise RuntimeError("verified rows do not match selected matrix")
result = dict(status="complete", selection=selection, expect_untyped_refusal=args.expect_untyped_refusal,
              source_fingerprints=inputs, results=rows)
with tempfile.NamedTemporaryFile(mode="w", dir=out, prefix=".results-", delete=False) as f:
    json.dump(result, f, indent=2, sort_keys=True)
    f.write("\n")
os.replace(f.name, out/"results.json")
print(out)
