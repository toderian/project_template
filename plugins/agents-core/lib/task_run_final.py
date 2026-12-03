"""Final review, independent repairs and durable outcomes for the scripted task runner."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import tempfile

import review_policy
import task_provider_profile
import task_objective as objective
import task_run_evidence as evidence
from task_run import (CONSEQUENCES, RunError, final_prompt, last_output_line, now_iso, open_findings,
                      parse_status, review_result, sh, tick_acceptance)
import task_size


def package(r, base, directory=None):
    """Snapshot final inputs in a private index. Cached reviews only need the checked tree."""
    exclude = [f":(exclude){path}" for path in (r.runs_rel, r.reports_rel, r.task_rel,
                                                r.objective_path().relative_to(r.repo))]
    with tempfile.TemporaryDirectory() as temp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temp) / "index"))

        def git(*args):
            result = sh(["git", *args], r.repo, env=env)
            if result.returncode:
                raise RunError(f"could not snapshot final inputs: {last_output_line(result)}")
            return result.stdout

        git("read-tree", "HEAD")
        git("add", "-A", "--", ".", *exclude)
        if r.provider_profile:
            task_provider_profile.check_reviewed_content(r, git("write-tree").strip())
        if directory is not None:
            r.write_output(directory / "diff.patch", git("diff", "--binary", "--cached", base, "--", ".", *exclude))


def check_commands(r):
    for cmd in r.args.check:
        proc = sh(["bash", "-lc", cmd], r.repo)
        if proc.returncode:
            raise RunError(f"final check failed: {cmd}: {last_output_line(proc)}")


def final_jobs(r, decision):
    required = set(decision["perspectives"])
    dedicated = (required & {"spec", "quality"}) if decision.get("separate_native") else set()
    jobs = sorted(dedicated)
    if decision["selected_peer"]:
        jobs.append("peer")
    elif not {"spec", "quality"} <= dedicated:
        jobs.append("1")
    if r.mode == "large" or "unanchored" in required:
        jobs.append("2")
    jobs.extend(k for k in decision["perspectives"] if k in ("security", "simplicity", "blind"))
    return jobs


def scope(r, decision, jobs):
    coverage = review_policy.coverage(decision, r.task.path)
    public = r.args.public_interface
    if public and "blind" in jobs:
        public = [public, hashlib.sha256(Path(public).read_bytes()).hexdigest()]
    return identity(coverage, r.criteria_digest(), decision["fingerprint"], r.args.check, jobs,
                    r.harness.name, decision["selected_peer"], public), coverage


def identity(coverage, criteria, policy, checks, jobs, harness, peer, public):
    # Version 2 requires a whole-task verdict, including one-phase runs.
    return evidence.digest([2, coverage, criteria, policy, checks, jobs, harness, peer, public])


def dispatch_final(r, name, key, base, decision, directory, repair=None):
    if name == "blind":
        criteria = "\n".join(r.task.sections.get("acceptance criteria", []))
        reply, _ = evidence.dispatch(directory / "dispatches", ["blind", key],
            lambda: r.harness.ask_blind(criteria=criteria, public_interface=r.args.public_interface),
            role="spec-validator", provider=r.harness.name, phase=0, stage="final-blind")
    else:
        if repair:
            prompt = (f"Stage: {name}\nScoped final re-review. Check the open items in {r.runs_rel}/final-findings.md "
                      f"against {repair}. Admit only a demonstrated critical regression or unmet acceptance criterion. "
                      "Scope fence: read-only. Return ## Status / ## Verdict / ## Findings.")
        elif name == "2":
            prompt = (f"Stage: both\nGoal: {r.task.title}\nDiff: {r.runs_rel}/final/diff.patch. "
                      f"Find what breaks.\n{CONSEQUENCES}Scope fence: read-only. Return ## Status / ## Verdict / ## Findings.")
        elif name in ("spec", "quality"):
            focus = ("Check each acceptance criterion against the implementation." if name == "spec" else
                     "Identify concrete regressions and missing failure-path coverage.")
            prompt = (f"Stage: {name}\n{focus} Criteria: {r.task_rel}. Diff: {r.runs_rel}/final/diff.patch. "
                      "Scope fence: read-only. Report ## Status / ## Verdict / ## Findings.")
        else:
            prompt = final_prompt(r.runs_rel, name, base, r.task_rel, simplicity=name in ("1", "peer"))
            prompt += (f"\nReviewed diff (includes current worktree inputs): {r.runs_rel}/final/diff.patch. "
                       f"Verify each whole-task acceptance criterion in {r.task_rel}, including those outside the "
                       "phase checklists. Report each criterion, its verdict, and concrete evidence; an unmet criterion is FAIL.")
        reply, _ = r.dispatch("security-auditor" if name == "security" else "reviewer", prompt,
                              writable=False, strong=True, stage=f"final-{name}", key=key,
                              peer_cli=decision["selected_peer"] if name == "peer" else None)
    destination = r.runs / f"final-review-{name}.md"
    r.write_output(destination, reply)
    return name, destination


def current_policy(r, state):
    base = state.front["base_rev"]
    changes = r.git("diff", "--name-only", "-z", base).stdout.split("\0")
    changes += r.git("ls-files", "-z", "--others", "--exclude-standard").stdout.split("\0")
    decision = r.policy(state, "final", [name for name in changes if name])
    r.check_final_capabilities(decision)
    return decision


def prepare_repair(r, failed, wave, identity, decision, directory, jobs):
    # Publish intent before charging the objective. Recovery repeats the same reservation key.
    items = [f"{i}. [{sev}] {t} (from {k})" for i, (sev, t, k) in enumerate(open_findings(failed), 1)]
    r.write_output(r.runs / "final-findings.md", "\n".join(items) + "\n")
    r.write_output(directory / f"findings-{wave}.md", "\n".join(items) + "\n")
    key = [identity, wave]
    receipt = evidence.digest([key, "implementer", "final-fix", 0, "dispatch"]) + ".json"
    record = {"wave": wave, "before": r.head(), "identity": identity, "status": "reserved",
              "key": key, "receipt": receipt, "failed": sorted(failed), "jobs": jobs,
              "fix_cap": decision["fix_cap"], "policy": decision["fingerprint"]}
    r.write_record(directory / "repair.json", record)
    return record


def reviewed_reports(directory, record):
    paths = {k: directory.parent / f"final-review-{k}.md" for k in record["results"]}
    if any(not p.is_file() or evidence.digest(p.read_text()) != record["results"][k] for k, p in paths.items()):
        raise RunError("saved final repair report changed; reconcile the reviewed evidence")
    return paths


def repair_final(r, state, record, directory):
    base = state.front["base_rev"]
    checkpoint = directory / "repair.json"
    before, wave, identity = record["before"], record["wave"], record["identity"]
    if not record.get("receipt"):
        raise RunError(f"older unbound final repair at {checkpoint}; verify its original receipt and worktree before recovery")
    claimed = objective.reserve(r.objective_repo, r.task.taskid, "final", record["fix_cap"],
                                f"{r.task.taskid}/{identity}/{wave}")
    if claimed != wave:
        raise RunError(f"repair {wave} is not the charged objective wave {claimed}; reconcile {checkpoint}")
    decision = current_policy(r, state)
    jobs = final_jobs(r, decision)
    if record["status"] == "reviewed":
        if r.provider_profile:
            task_provider_profile.check_reviewed_content(r, record["reviewed_tree"])
        paths = reviewed_reports(directory, record)
        if scope(r, decision, jobs)[0] != record["reviewed_identity"]:
            raise RunError("final repair inputs changed after its reviews; reconcile the current repair")
    else:
        receipt = directory / "dispatches" / record["receipt"]
        if not receipt.exists() and (r.head() != before or scope(r, decision, jobs)[0] != identity):
            raise RunError(f"no receipt for reserved repair {wave} and its inputs changed; restore the recorded inputs before retry")
        if r.head() != before:
            raise RunError(f"HEAD moved during final repair {wave}; reconcile {checkpoint}")
        # A completed receipt returns the reply once without repeating the writable call. Reserved
        # and failed receipts carry the exact ID a delegated worker may reconcile after inspection.
        reply, _ = r.dispatch("implementer", f"Fix round {wave} for final review. Address each item in "
                              f"{r.runs_rel}/final-findings.md. Do not stage or commit. Return ## Status and ## Summary.",
                              writable=True, strong=True, stage="final-fix", key=record["key"])
        if parse_status(reply) not in ("DONE", "DONE_WITH_CONCERNS") or r.head() != before:
            raise RunError(f"final repair {wave} did not finish cleanly; inspect preserved work and {receipt}")
        tree = r.stage_code()
        if r.provider_profile:
            task_provider_profile.check_reviewed_content(r, tree)
        repair = f"{r.runs_rel}/final/fix-{wave}.patch"
        r.write_output(r.repo / repair, r.git("diff", "--binary", before, tree, "--", ".", f":(exclude){r.runs_rel}").stdout)
        check_commands(r)
        # Recompute obligations over the whole repaired implementation, including newly added paths.
        decision = current_policy(r, state)
        jobs = final_jobs(r, decision)
        covered, before_review = scope(r, decision, jobs)
        package(r, base, directory)
        changed_policy = decision["fingerprint"] != record["policy"]
        required = set(decision["perspectives"])
        reopened = set(record["failed"]) | {"peer", "blind", "security"}
        reopened.update(required)
        if required & {"spec", "quality"}:
            reopened.update(["1", "spec", "quality"])
        if "unanchored" in required:
            reopened.add("2")
        reopened.update(set(jobs) - set(record["jobs"]))
        if changed_policy:
            reopened.update(jobs)
        reopened.intersection_update(jobs)
        paths = {k: r.runs / f"final-review-{k}.md" for k in jobs}
        for k in sorted(reopened):
            # A newly applicable obligation needs the whole diff, including the code that triggered it.
            _, paths[k] = dispatch_final(r, k, [covered, wave], base, decision, directory,
                                         repair=None if changed_policy or k not in record["jobs"] else repair)
        if scope(r, decision, jobs)[0] != covered or r.stage_code() != tree:
            raise RunError("final repair changed after review; inspect the worktree")
        record.update(status="reviewed", reviewed_identity=covered, coverage=before_review, reviewed_tree=tree,
                      results={k: evidence.digest(path.read_text()) for k, path in paths.items()}, reopened=sorted(reopened))
        r.write_record(checkpoint, record)
    if all(review_policy.passed(path) for path in paths.values()):
        if r.head() == before:
            if r.stage_code() != record["reviewed_tree"]:
                raise RunError("reviewed final repair tree no longer matches the checkout")
            if r.provider_profile:
                task_provider_profile.check_scope(r, 0)
            if r.git("diff", "--cached", "--quiet").returncode:
                commit = r.git("commit", "-qm", f"fix: {r.task.taskid} address execute-plan final review")
                if commit.returncode:
                    raise RunError(last_output_line(commit))
        elif (r.git("rev-parse", "--short", "HEAD^").stdout.strip() != before or
              r.git("rev-parse", "HEAD^{tree}").stdout.strip() != record["reviewed_tree"] or
              r.git("log", "-1", "--format=%s").stdout.strip() != f"fix: {r.task.taskid} address execute-plan final review"):
            raise RunError("HEAD moved beyond the reviewed repair; reconcile before closing the gate")
    return paths, record["reviewed_identity"], record["coverage"], decision, set(record["reopened"])


def finish(r, state):
    base = state.front["base_rev"]
    final = r.runs / "final-outcome.json"
    directory = r.runs / "final"
    directory.mkdir(exist_ok=True)
    decision = current_policy(r, state)
    jobs = final_jobs(r, decision)
    if r.provider_profile:
        task_provider_profile.check_scope(r, 0)  # includes the cached final-outcome path
        if jobs != ["peer"] or decision["selected_peer"] != "claude":
            raise RunError("final pending: maintenance providers require an available, consented Claude peer")
    covered, before_review = scope(r, decision, jobs)
    previous = objective.read_json(final, {})
    if not previous and not (directory / "dispatches").exists() and list(r.runs.glob("final-review-*.md")):
        state.note("Note: legacy final reports lack a confirmed content/criteria/checks identity; validate the current final obligations once")

    if (previous.get("identity") == covered and previous.get("status") == "passed" and previous.get("reports")
            and all((r.runs / name).is_file() and evidence.digest((r.runs / name).read_text()) == sha
                    for name, sha in previous["reports"].items()) and not review_policy.missing(decision, r.runs, r.task.path)):
        if r.provider_profile:
            package(r, base)
        pending = objective.read_json(directory / "repair.json", {})
        if pending.get("status") == "reviewed" and pending.get("reviewed_identity") == covered:
            pending["status"] = "settled"
            r.write_record(directory / "repair.json", pending)
        r.say("final covered by existing evidence")
        return True
    pending = objective.read_json(directory / "repair.json", {})
    if (pending.get("status") == "reviewed" and previous.get("identity") == pending.get("reviewed_identity")
            and previous.get("status") in ("passed", "exhausted", "blocked")):
        pending["status"] = "settled"
        r.write_record(directory / "repair.json", pending)
    cap, used = objective.allowance(r.objective_repo, r.task.taskid, "final", decision["fix_cap"])
    if previous.get("identity") == covered and previous.get("status") == "exhausted" and used >= cap:
        r.say(f"final exhausted ({used}/{cap}); inspect {final} and record a scoped extension for further repair")
        return False
    check_commands(r)
    size_path, report = task_size.write_final(r.repo, r.runs, r.task.taskid, base)
    r.record_output(size_path)
    state.note(f"Note: run size {r.size_line(report)}")
    if report.net("code") >= 600 or len(report.files) >= 15:
        state.note(f"Note: PR size {len(report.files)} files, code net {report.net('code'):+d}; split candidate — decide before opening a PR")
    state.save()
    record_stages = set(jobs)
    if pending.get("status") in ("reserved", "reviewed", "reconciled"):
        results, covered, before_review, decision, record_stages = repair_final(r, state, pending, directory)
        used = pending["wave"]
    else:
        initial_clean = not r.dirty()
        r.say(f"final review ({', '.join(jobs)})")
        package(r, base, directory)
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            results = dict(pool.map(lambda k: dispatch_final(r, k, covered, base, decision, directory), jobs))
        if scope(r, decision, jobs)[0] != covered:
            raise RunError("reviewed inputs changed during final review; preserve work and validate the new revision")
        failed = {k: review_result(path.read_text(), path.name) for k, path in results.items() if not review_policy.passed(path)}
        if any(result["operational"] for result in failed.values()):
            raise RunError("incomplete final review; inspect final/dispatches and reconcile before retry")
        if failed and used < cap and initial_clean:
            pending = prepare_repair(r, failed, used + 1, covered, decision, directory, jobs)
            results, covered, before_review, decision, record_stages = repair_final(r, state, pending, directory)
            used = pending["wave"]
    for k, path in results.items():
        if k in record_stages and review_policy.passed(path):
            views = ["unanchored"] if k == "2" else ["spec", "quality"] if k in ("1", "peer") else [k]
            for view in views:
                rec = review_policy.record(decision, r.runs, view, decision["selected_peer"] if k == "peer" else r.harness.name,
                                     path, r.task.path, blind=k == "blind", before=before_review, dedicated=k in ("spec", "quality", "security", "simplicity", "blind", "2"))
                r.record_output(r.runs / "review-evidence" / (review_policy.digest(rec) + ".json"))
    missing = review_policy.missing(decision, r.runs, r.task.path)
    ok = not missing and all(review_policy.passed(path) for path in results.values())
    cap, used = objective.allowance(r.objective_repo, r.task.taskid, "final", decision["fix_cap"])
    status = "passed" if ok else "exhausted" if used >= cap else "blocked"
    outcome = {"status": status, "identity": covered, "base": base, "head": r.head(), "criteria": r.criteria_digest(),
               "policy": decision["fingerprint"], "checks": r.args.check, "missing": missing,
               "reports": {str(path.relative_to(r.runs)): evidence.digest(path.read_text()) for path in results.values()}}
    if ok:
        # The receipt is written last. A kill before it reuses completed dispatches and finalizes once.
        if f"Final evidence: {covered}" not in r.task.path.read_text():
            tick_acceptance(r.task.path, f"### {now_iso()} - Final review (at task run, {r.harness.label()})\n\n"
                            f"**Outcome:** acceptance criteria ticked. Evidence: {', '.join(outcome['reports'])}.\n"
                            f"Final evidence: {covered}")
    else:
        state.note(f"Note: final {status}; see {final.relative_to(r.repo)} for unsettled reviews")
        if status == "exhausted":
            objective.exhaust(r.objective_repo, r.task.taskid, "final", decision["fix_cap"])
    r.write_record(final, outcome)
    if pending.get("status") == "reviewed":
        pending["status"] = "settled"
        r.write_record(directory / "repair.json", pending)
    state.save()
    return ok
