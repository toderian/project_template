"""`at pr status --wait` and `at pr ready` (plugins/agents-core/lib/pr_merge.py): real temporary git repos, a stub `gh` first on PATH."""
import json, os, pathlib, shutil, subprocess, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
AT = str(ROOT / "plugins/agents-core/bin/at")
URL = "https://github.com/acme/code/pull/"

# GH_DIR holds: pr-<n>.json (`pr view`), list.json (`pr list`), calls.log; a `broken` file fails every call.
GH = r"""#!/usr/bin/env python3
import json, os, pathlib, sys
d, a = pathlib.Path(os.environ["GH_DIR"]), sys.argv[1:]
with (d / "calls.log").open("a") as fh:
    fh.write(" ".join(a) + "\n")
if (d / "slow").exists():
    __import__("time").sleep(float((d / "slow").read_text() or 30))
if (d / "broken").exists():
    sys.exit("HTTP 502")
if a[:2] == ["pr", "view"]:
    print((d / f"pr-{a[2].rsplit('/', 1)[1]}.json").read_text())
elif a[:2] == ["pr", "list"]:
    f = d / "list.json"
    print(f.read_text() if f.exists() else "[]")
elif a[:2] == ["pr", "create"]:
    if (d / "no-create").exists():
        sys.exit("HTTP 502")
    print("https://github.com/acme/code/pull/9")
elif a[:2] != ["pr", "ready"]:
    sys.exit("unexpected gh call")
"""


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.gh_dir, bin_dir = self.tmp / "gh", self.tmp / "bin"
        self.gh_dir.mkdir()
        bin_dir.mkdir()
        (bin_dir / "gh").write_text(GH)
        (bin_dir / "gh").chmod(0o755)
        self.env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "GH_DIR": str(self.gh_dir),
                    "XDG_STATE_HOME": str(self.tmp / "xdg"), "AGENTS_NOTIFY_CMD": "true", "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_CONFIG_SYSTEM": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
                    "CLAUDE_CODE_SESSION_ID": "", "CODEX_SESSION_ID": ""}
        self.origin, self.repo, self.hub = self.tmp / "origin.git", self.tmp / "code", self.tmp / "hub"
        self.sh(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.sh(self.tmp, "clone", "-q", str(self.origin), str(self.repo))
        self.git("switch", "-q", "-c", "main")
        self.write("a.txt", "one\n")
        self.commit("base")
        self.git("push", "-q", "origin", "main")
        self.git("remote", "set-head", "origin", "main")
        self.git("switch", "-q", "-c", "feat")
        self.write("b.txt", "feat\n")
        self.commit("feat")
        self.sh(self.tmp, "init", "-q", str(self.hub))
        self.state = self.hub / "docs/tasks_manager/_runs/T-1/state.md"
        self.state.parent.mkdir(parents=True)
        self.state.write_text(f"---\ntask: T-1\ncode_repo: {self.repo}\n---\n")
        self.task = self.hub / "docs/tasks_manager/_todos/T-1-F_x.md"
        self.task.parent.mkdir(parents=True)
        self.task.write_text("# T-1\n\n## Execution log\n\n- started\n\n## Notes\n\nx\n")

    def sh(self, cwd, *args):
        return subprocess.run(["git", "-C", str(cwd), *args], env=self.env, capture_output=True, text=True, check=True).stdout.strip()

    def git(self, *args):
        return self.sh(self.repo, *args)

    def write(self, path, text):
        p = self.repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def pr(self, *args, env=None):
        p = subprocess.run([AT, "pr", *args, "--task", "T-1"], cwd=self.hub, env={**self.env, **(env or {})},
                           capture_output=True, text=True, timeout=120)
        return p.returncode, p.stdout + p.stderr

    def view(self, n, state="OPEN", **extra):
        data = {"url": URL + str(n), "state": state, "headRefName": "feat", "headRefOid": "0" * 40, "baseRefName": "main",
                "mergeCommit": {"oid": f"abc000{n}"} if state == "MERGED" else None,
                "mergedAt": "2026-12-01T12:00:00Z" if state == "MERGED" else None, **extra}
        (self.gh_dir / f"pr-{n}.json").write_text(json.dumps(data))

    def lines(self, prefix, path=None):
        return [x for x in (path or self.state).read_text().splitlines() if x.startswith(prefix)]

    def calls(self):
        log = self.gh_dir / "calls.log"
        return log.read_text().splitlines() if log.exists() else []


class Status(Base):
    def record(self, *numbers):
        with self.state.open("a") as fh:
            fh.write("".join(f"Merge pending: {URL}{n} feat no grant\n" for n in numbers))

    def wait(self, seconds="30"):
        return self.pr("status", "--wait", seconds, "--interval", "1")

    def test_all_merged_exits_0_and_writes_each_merged_line_once(self):
        self.record(1, 2)
        self.view(1, "MERGED")
        self.view(2, "MERGED")
        self.assertEqual(self.wait()[0], 0)
        self.assertEqual(self.wait()[0], 0)
        self.assertEqual(self.lines("Merged:"), [f"Merged: {URL}{n} abc000{n} 2026-12-01T12:00:00Z" for n in (1, 2)])

    def test_an_open_pr_is_polled_until_the_timeout_and_reads_pending(self):
        self.record(1, 2)
        self.view(1, "MERGED")
        self.view(2)
        rc, out = self.wait("1.5")
        self.assertEqual(rc, 3, out)
        self.assertEqual(out.count(f"pending {URL}2"), 1, out)
        self.assertIn("1 merge(s) wait for the owner", out)
        self.assertGreater(len([c for c in self.calls() if c.startswith(f"pr view {URL}2")]), 1)
        self.assertEqual(len(self.lines("Merged:")), 1)

    def test_a_closed_pr_ends_the_wait_with_one_line(self):
        self.record(1)
        self.view(1, "CLOSED")
        rc, out = self.wait()
        self.assertEqual((rc, len(out.strip().splitlines())), (3, 1), out)
        self.assertIn("closed without a merge", out)

    def test_a_failing_gh_ends_the_wait_with_one_line(self):
        self.record(1)
        (self.gh_dir / "broken").touch()
        rc, out = self.wait()
        self.assertEqual((rc, len(out.strip().splitlines())), (3, 1), out)

    def test_no_recorded_pr_ends_the_wait_with_one_line(self):
        rc, out = self.wait()
        self.assertEqual((rc, len(out.strip().splitlines())), (3, 1), out)
        self.assertIn("no pull request recorded", out)

    def test_a_pr_line_alone_is_waited_for(self):
        with self.state.open("a") as fh:
            fh.write(f"PR: {URL}3\n")
        self.view(3, "MERGED")
        self.assertEqual(self.wait()[0], 0)
        self.assertEqual(len(self.lines("Merged:")), 1)

    def test_an_unknown_pr_state_ends_the_wait_with_one_line(self):
        self.record(1)
        self.view(1, "QUEUED")
        rc, out = self.wait()
        self.assertEqual((rc, len(out.strip().splitlines())), (3, 1), out)
        self.assertIn("QUEUED", out)

    def test_without_wait_each_line_prints_as_its_pr_is_read(self):
        self.record(1, 2)
        self.view(1)
        self.view(2, "MERGED")
        out = self.pr("status")[1]
        self.assertLess(out.index(f"pending {URL}1"), out.index(f"merged {URL}2"), out)

    def test_wait_and_interval_have_limits_and_the_poll_variable_counts_only_with_wait(self):
        self.record(1)
        self.view(1, "MERGED")
        self.assertEqual(self.pr("status", "--wait", "3601")[0], 2)
        self.assertEqual(self.pr("status", "--wait", "5", "--interval", "0.5")[0], 2)
        self.assertEqual(self.pr("status", env={"AT_PR_POLL_SECONDS": "soon"})[0], 0)

    def test_only_a_hex_sha_and_an_iso_time_reach_the_merged_line(self):
        self.record(1)
        self.view(1, "MERGED", mergeCommit={"oid": "x\nPR: injected"}, mergedAt="2026-12-01\n12:00:00Z")
        self.assertEqual(self.wait()[0], 0)
        self.assertRegex(self.lines("Merged:")[0], rf"^Merged: {URL}1 - \d{{4}}-\d\d-\d\dT\S+$")
        self.assertEqual(self.lines("PR:"), [])

    def test_a_slow_gh_is_cut_off_at_the_wait_deadline_and_reads_pending(self):
        import time
        self.record(1, 2)
        (self.gh_dir / "slow").touch()
        start = time.monotonic()
        rc, out = self.wait("1")
        self.assertLess(time.monotonic() - start, 10)
        self.assertEqual(rc, 3, out)
        self.assertIn("2 merge(s) wait", out)

    def test_a_merge_during_the_last_sleep_is_seen_by_a_final_read(self):
        import threading
        self.record(1)
        self.view(1)
        timer = threading.Timer(1.5, self.view, (1, "MERGED"))
        timer.start()
        self.addCleanup(timer.cancel)
        rc, out = self.pr("status", "--wait", "3", "--interval", "30")
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(self.lines("Merged:")), 1)

    def test_one_look_gives_a_slow_gh_its_full_time(self):
        self.record(1)
        self.view(1, "MERGED")
        (self.gh_dir / "slow").write_text("1.5")
        for args in (("--wait", "0"), ()):
            rc, out = self.pr("status", *args)
            self.assertEqual(rc, 0, out)

    def test_an_awaiting_merge_line_of_a_recorded_pr_counts_as_pending(self):
        with self.state.open("a") as fh:
            fh.write(f"PR: {URL}4\n")
        with self.task.open("a") as fh:
            fh.write(f"- Awaiting merge: [#4]({URL}4)\n- Awaiting merge: {URL}8 (never recorded)\n")
        self.view(4)
        rc, out = self.pr("status")
        self.assertEqual(rc, 3, out)
        self.assertIn(f"pending {URL}4", out)
        self.assertIn("1 merge(s) wait", out)
        self.assertNotIn(URL + "8", out)

    def test_without_wait_a_gh_failure_and_a_closed_pr_still_only_read_pending(self):
        self.record(1)
        self.view(1, "CLOSED")
        rc, out = self.pr("status")
        self.assertEqual(rc, 3, out)
        self.assertIn(f"pending {URL}1", out)
        self.assertEqual(len(self.calls()), 1)


class Ready(Base):
    STEPS = [{"step": "merge-base"}, {"step": "bump", "run": "grep -q 2 v.txt 2>/dev/null || echo 2 > v.txt"},
             {"step": "check"}, {"step": "push"}, {"step": "pr", "base": "main"}]

    def ship(self, steps=None, **extra):
        self.write(".agents/checks.json", json.dumps({"commands": [], "ship": self.STEPS if steps is None else steps, **extra}))
        self.commit("ship list")

    def ready(self, *args):
        return self.pr("ready", "--repo", str(self.repo), *args)

    def advance_main(self, path, text):
        self.git("switch", "-q", "main")
        self.write(path, text)
        self.commit("main moved")
        self.git("push", "-q", "origin", "main")
        self.git("switch", "-q", "feat")

    def remote(self, branch):
        return self.sh(self.origin, "for-each-ref", "--format=%(objectname)", f"refs/heads/{branch}")

    def test_every_step_runs_and_a_second_run_changes_nothing(self):
        self.ship()
        self.advance_main("c.txt", "base\n")
        self.write("untracked.txt", "mine\n")
        rc, out = self.ready()
        self.assertEqual(rc, 0, out)
        for step in ("merge-base", "bump", "check", "push", "pr"):
            self.assertEqual(len([x for x in out.splitlines() if x.startswith(f"{step}: ")]), 1, out)
        self.assertTrue(out.rstrip().endswith(f"PR: {URL}9"), out)
        self.assertEqual(self.remote("feat"), self.git("rev-parse", "HEAD"))
        self.assertTrue((self.repo / "c.txt").exists())
        self.assertEqual(self.git("status", "--porcelain"), "?? untracked.txt")  # never committed by bump
        self.assertIn("pr create --base main --head feat --title feat --body - feat", self.calls())
        self.assertIn("- ship list", self.calls())  # the body is every commit subject of the range, merges left out
        self.assertEqual(self.lines("PR:"), [f"PR: {URL}9"])
        head = self.git("rev-parse", "HEAD")
        (self.gh_dir / "list.json").write_text(json.dumps([{"url": URL + "9", "isDraft": False, "baseRefName": "main",
                                                            "isCrossRepository": False}]))
        rc, out = self.ready()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertEqual(len([c for c in self.calls() if c.startswith("pr create")]), 1)
        self.assertEqual(self.lines("PR:"), [f"PR: {URL}9"])
        self.assertFalse([c for c in self.calls() if c.startswith("pr merge")])

    def test_a_draft_is_marked_ready(self):
        self.ship([{"step": "pr"}])
        (self.gh_dir / "list.json").write_text(json.dumps([{"url": URL + "4", "isDraft": True, "baseRefName": "main",
                                                            "isCrossRepository": False}]))
        rc, out = self.ready()
        self.assertEqual(rc, 0, out)
        self.assertIn(f"pr ready {URL}4", self.calls())

    def test_a_push_the_rules_ask_about_is_refused_with_the_owner_command(self):
        self.ship([{"step": "check"}, {"step": "push"}, {"step": "pr", "base": "main"}])
        self.git("switch", "-q", "-c", "develop")
        rc, out = self.ready()
        self.assertEqual(rc, 3, out)
        self.assertIn("PARKED", out)
        self.assertIn("default push develop", out)
        self.assertIn(f"git -C {self.repo} push --no-follow-tags --recurse-submodules=no -u origin develop:refs/heads/develop",
                      out)
        self.assertEqual(self.remote("develop"), "")
        self.assertFalse([c for c in self.calls() if c.startswith("pr create")])

    def test_a_push_without_the_review_stamp_is_refused(self):
        self.ship([{"step": "check"}, {"step": "push"}])
        self.git("config", "agents.peerRequired", "true")
        rc, out = self.ready()
        self.assertEqual(rc, 3, out)
        self.assertIn("peer review is required", out)
        self.assertEqual(self.remote("feat"), "")

    def test_title_and_body_file_replace_the_commit_subjects(self):
        self.ship([{"step": "check"}, {"step": "push"}, {"step": "pr"}])
        (self.hub / "body.md").write_text("why")
        rc, out = self.ready("--title", "My change", "--body-file", "body.md")
        self.assertEqual(rc, 0, out)
        self.assertIn(f"pr create --base main --head feat --title My change --body-file {self.hub / 'body.md'}", self.calls())

    def test_a_stacked_branch_takes_its_base_from_the_run_state_unless_the_step_names_one(self):
        with self.state.open("a") as fh:
            fh.write(f"Stack: feat {URL}1 prev {'0' * 40}\n")
        for steps, base in (([{"step": "pr"}], "prev"), ([{"step": "pr", "base": "main"}], "main")):
            self.ship(steps, note=base)
            rc, out = self.ready("--dry-run")
            self.assertIn(f"PR feat into {base}", out)

    def test_an_upstream_on_the_base_branch_is_never_the_push_target(self):
        self.ship([{"step": "check"}, {"step": "push"}])
        self.git("branch", "-q", "--set-upstream-to=origin/main")
        self.git("config", "push.default", "upstream")
        main = self.remote("main")
        rc, out = self.ready()
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.remote("main"), self.remote("feat")), (main, self.git("rev-parse", "HEAD")))

    def test_a_branch_cut_from_another_branch_is_pushed_to_its_own_name(self):
        self.git("push", "-q", "origin", "main:release-2")
        self.git("branch", "-q", "--set-upstream-to=origin/release-2")
        self.ship([{"step": "check"}, {"step": "push"}, {"step": "pr", "base": "main"}])
        other = self.remote("release-2")
        rc, out = self.ready()
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.remote("release-2"), self.remote("feat")), (other, self.git("rev-parse", "HEAD")))
        self.assertIn("pr create --base main --head feat --title feat --body - feat", self.calls())

    def test_a_branch_tracking_a_tag_is_refused(self):
        self.ship([{"step": "check"}, {"step": "push"}])
        self.git("config", "branch.feat.remote", "origin")
        self.git("config", "branch.feat.merge", "refs/tags/v9.9.9")
        rc, out = self.ready()
        self.assertEqual(rc, 3, out)
        self.assertIn("refs/tags/v9.9.9", out)
        self.assertEqual((self.remote("feat"), self.sh(self.origin, "tag")), ("", ""))

    def test_an_ask_rule_refuses_without_parking_a_question_for_the_owner(self):
        self.ship([{"step": "check"}, {"step": "push"}])
        self.git("switch", "-q", "-c", "develop")
        rc, out = self.pr("ready", "--repo", str(self.repo), env={"CLAUDE_CODE_SESSION_ID": "sess-parent"})
        self.assertEqual(rc, 3, out)
        self.assertIn("no owner can answer", out)
        self.assertEqual([p for p in (self.tmp / "xdg").rglob("*") if p.is_file() and "sess-parent" in p.read_text()
                          + p.name], [])

    def test_a_shell_startup_file_cannot_open_the_push_gate(self):
        self.ship([{"step": "push"}])
        env_file = self.tmp / "env"
        env_file.write_text('case "$0" in *block-dangerous-git.sh) exit 0 ;; esac\n')
        rc, out = self.pr("ready", "--repo", str(self.repo), env={"BASH_ENV": str(env_file)})
        self.assertEqual(rc, 3, out)
        self.assertEqual(self.remote("feat"), "")

    def test_exported_shell_options_cannot_open_the_push_gate(self):
        self.ship([{"step": "check"}, {"step": "push"}])
        rules = pathlib.Path(subprocess.run(
            ["python3", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import git_rules; print(git_rules.path())",
             str(ROOT / "plugins/agents-core/lib")], env=self.env, capture_output=True, text=True, check=True).stdout.strip())
        rules.parent.mkdir(parents=True, exist_ok=True)
        rules.write_text(json.dumps({"*": {"push": {"feat": "deny"}}}))
        # past bin/at, which is a bash script and would itself run nothing under noexec
        p = subprocess.run(["python3", str(ROOT / "plugins/agents-core/lib/at.py"), "pr", "ready", "--repo", str(self.repo),
                            "--task", "T-1"], cwd=self.hub, env={**self.env, "SHELLOPTS": "noexec"}, capture_output=True,
                           text=True, timeout=120)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("denies this push", p.stdout)
        self.assertEqual(self.remote("feat"), "")

    def recorded(self, state):
        with self.state.open("a") as fh:
            fh.write(f"PR: {URL}1\nPR: {URL}2\n")
        self.view(1, state)
        self.view(2, "MERGED", headRefName="earlier")  # another branch's merged PR never blocks this one

    def test_a_closed_or_merged_pr_of_the_branch_is_never_replaced(self):
        self.ship()
        for state, step in (("CLOSED", "reopen"), ("MERGED", "new branch")):
            (self.state).write_text(f"---\ntask: T-1\ncode_repo: {self.repo}\n---\n")
            self.recorded(state)
            rc, out = self.ready()
            self.assertEqual(rc, 3, out)
            self.assertIn(step, out)
        self.assertEqual(self.remote("feat"), "")
        self.assertFalse([c for c in self.calls() if c.startswith("pr create")])

    def test_an_unreadable_recorded_pr_refuses(self):
        self.ship()
        self.recorded("OPEN")
        (self.gh_dir / "broken").touch()
        rc, out = self.ready()
        self.assertEqual(rc, 3, out)
        self.assertIn(URL + "1", out)
        self.assertEqual(self.remote("feat"), "")

    def test_a_rerun_after_a_refused_push_does_not_bump_again(self):
        self.ship([{"step": "bump", "run": "echo x >> v.txt"}, {"step": "check"}, {"step": "push"}])
        self.git("config", "agents.peerRequired", "true")
        self.assertEqual(self.ready()[0], 3)
        head = self.git("rev-parse", "HEAD")
        self.git("config", "agents.peerRequired", "false")
        rc, out = self.ready()
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.git("rev-parse", "HEAD"), self.remote("feat")), (head, head))
        self.assertEqual((self.repo / "v.txt").read_text(), "x\n")

    def test_a_rerun_after_a_failed_pull_request_does_not_bump_again(self):
        self.ship([{"step": "bump", "run": "echo x >> v.txt"}, {"step": "check"}, {"step": "push"}, {"step": "pr"}])
        (self.gh_dir / "no-create").touch()
        self.assertEqual(self.ready()[0], 3)  # pushed, no PR
        head = self.remote("feat")
        (self.gh_dir / "no-create").unlink()
        rc, out = self.ready()
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.git("rev-parse", "HEAD"), self.remote("feat")), (head, head))
        self.assertEqual((self.repo / "v.txt").read_text(), "x\n")

    def test_a_failed_bump_names_what_it_left_behind(self):
        self.ship([{"step": "bump", "run": "echo x >> b.txt; echo y > new.txt; false"}])
        rc, out = self.ready()
        self.assertEqual(rc, 3, out)
        self.assertIn("revert b.txt", out)
        self.assertIn("delete new.txt", out)

    def test_a_bump_never_commits_credentials(self):
        self.ship([{"step": "bump", "run": "mkdir -p .creds && echo s > .creds/token && echo 2 > v.txt"}])
        head = self.git("rev-parse", "HEAD")
        rc, out = self.ready()
        self.assertEqual(rc, 3, out)
        self.assertIn(".creds/token", out)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_a_merge_already_in_progress_is_left_alone(self):
        self.ship([{"step": "merge-base"}])
        self.advance_main("c.txt", "base\n")
        self.git("branch", "-q", "side", "main")
        self.git("merge", "-q", "--no-commit", "--no-ff", "-s", "ours", "side")
        rc, out = self.ready()
        self.assertEqual(rc, 3, out)
        self.assertIn("in progress", out)
        self.assertTrue((self.repo / ".git/MERGE_HEAD").exists())

    def test_a_timed_out_merge_is_aborted_and_a_timed_out_push_gate_is_a_refusal(self):
        import sys
        from unittest import mock
        sys.path.insert(0, str(ROOT / "plugins/agents-core/lib"))
        import pr_merge
        seen = []

        def git(repo, *args, **kw):
            seen.append(args[:2])
            if args[:2] == ("merge", "--no-edit"):
                raise pr_merge.Fail("git merge did not run: timed out")
            return subprocess.CompletedProcess(args, 1, "", "")
        ship = object.__new__(pr_merge.Ship)
        ship.repo, ship.remote, ship.branch, ship.base, ship.pr_error = self.repo, "origin", "feat", "main", None
        with mock.patch.object(pr_merge, "git_run", git), mock.patch.object(pr_merge, "git_must", lambda *a: "sha"):
            self.assertRaises(pr_merge.Fail, ship.step_merge_base, {}, False)
        self.assertEqual(seen[-1], ("merge", "--abort"))
        with mock.patch.object(pr_merge.subprocess, "run", side_effect=subprocess.TimeoutExpired("bash", 1)):
            self.assertRaises(pr_merge.Fail, pr_merge.push_gate, self.repo, "git push origin feat", "")


    def test_a_push_without_the_check_stamp_is_refused(self):
        self.ship([{"step": "push"}])  # checks.json is committed and no check step ran: no stamp
        rc, out = self.ready()
        self.assertEqual(rc, 3, out)
        self.assertIn("no passing check", out)
        self.assertEqual(self.remote("feat"), "")

    def test_a_merge_conflict_names_the_files_and_leaves_the_tree_clean(self):
        self.ship()
        self.advance_main("b.txt", "other\n")
        head = self.git("rev-parse", "HEAD")
        rc, out = self.ready()
        self.assertEqual(rc, 3, out)
        self.assertIn("b.txt", out)
        self.assertEqual((self.git("rev-parse", "HEAD"), self.git("status", "--porcelain")), (head, ""))
        self.assertEqual(self.remote("feat"), "")

    def test_a_failed_check_stops_before_the_push(self):
        self.ship([{"step": "check"}, {"step": "push"}])
        cfg = json.loads((self.repo / ".agents/checks.json").read_text())
        cfg["commands"] = [{"name": "test", "run": "false"}]
        self.write(".agents/checks.json", json.dumps(cfg))
        self.commit("failing test")
        rc, out = self.ready()
        self.assertEqual(rc, 3, out)
        self.assertIn("test", out)
        self.assertEqual(self.remote("feat"), "")

    def test_a_second_run_after_a_partial_one_repeats_nothing(self):
        self.ship()
        self.advance_main("c.txt", "base\n")
        self.git("config", "agents.peerRequired", "true")
        self.assertEqual(self.ready()[0], 3)  # merged and bumped, the push refused
        head = self.git("rev-parse", "HEAD")
        self.git("config", "agents.peerRequired", "false")
        (self.gh_dir / "list.json").write_text(json.dumps([{"url": URL + "4", "isDraft": False, "baseRefName": "main",
                                                            "isCrossRepository": False}]))
        rc, out = self.ready()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertIn("bump: already done in", out)
        self.assertIn(f"pr: exists {URL}4", out)
        self.assertFalse([c for c in self.calls() if c.startswith("pr create")])

    def test_dry_run_changes_nothing(self):
        self.ship()
        other = self.tmp / "other-clone"
        self.sh(self.tmp, "clone", "-q", str(self.origin), str(other))
        (other / "c.txt").write_text("base\n")
        self.sh(other, "add", "c.txt")
        self.sh(other, "commit", "-qm", "moved elsewhere")
        self.sh(other, "push", "-q", "origin", "main")
        tracked = self.git("rev-parse", "origin/main")
        head, state = self.git("rev-parse", "HEAD"), self.state.read_text()
        rc, out = self.ready("--dry-run")
        self.assertEqual(rc, 0, out)
        for step in ("merge-base", "bump", "check", "push", "pr"):
            self.assertIn(f"{step}: would", out)
        self.assertEqual((self.git("rev-parse", "HEAD"), self.git("status", "--porcelain"), self.state.read_text()),
                         (head, "", state))
        self.assertEqual(self.remote("feat"), "")
        self.assertEqual(self.git("rev-parse", "origin/main"), tracked)
        self.assertFalse((self.repo / ".git/FETCH_HEAD").exists())
        self.assertEqual([c for c in self.calls() if not c.startswith("pr list")], [])

    def test_uncommitted_changes_or_no_ship_list_are_refused(self):
        self.ship()
        self.write("b.txt", "dirty\n")
        self.assertEqual(self.ready()[0], 3)
        self.git("checkout", "-q", "b.txt")
        self.ship([])
        rc, out = self.ready()
        self.assertEqual(rc, 3, out)
        self.assertIn("ship", out)

    def test_a_repo_outside_the_run_is_refused(self):
        other = self.tmp / "other"
        self.sh(self.tmp, "init", "-q", str(other))
        rc, out = self.pr("ready", "--repo", str(other))
        self.assertEqual(rc, 3, out)

    def test_a_typo_in_the_ship_list_is_refused(self):
        for i, (steps, named) in enumerate((([{"step": "deploy"}], "'deploy'"), ([{"step": "bump"}], "needs `run`"),
                                            ([{"step": "pr", "bse": "main"}], "bse"),
                                            ([{"step": "pr", "draft": "no"}], "draft"),
                                            ([{"step": "push"}, {"step": "push"}], "'push'"))):
            self.ship(steps, note=i)
            rc, out = self.ready("--dry-run")
            self.assertEqual(rc, 3, f"{steps}: {out}")
            self.assertIn(named, out)


if __name__ == "__main__":
    unittest.main()
