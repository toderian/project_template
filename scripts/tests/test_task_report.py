import json, os, shutil, subprocess, tempfile, unittest, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
AT = ROOT / "plugins/agents-core/bin/at"
TM = "docs/tasks_manager"
ROWS = "| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |\n|---|---|---|---|---|---|---|---|---|\n"
def task(i, status, extra=""):
    return f"| Field | Value |\n|---|---|\n| Task ID | {i} |\n| Status | {status} |\n\n## X\n\n### Phases\n\n#### Phase 1: A\n\n{extra}"
def state(i, base, rows, lines):
    return (f"---\ntask: {i}\ntask_file: x\nbase_rev: {base}\ncurrent_phase: 1\n---\n# Run ledger — {i}\n\n{ROWS}{rows}\n\n{lines}\n")
def row(n, status, sha="—"):
    return f"| {n} | {status} | 1 | — | — | n/a | 0 | {sha} | — |"
class Report(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL=str(self.tmp / "gitconfig"), GIT_CONFIG_NOSYSTEM="1")
        self.repo = self.tmp / "r"; self.repo.mkdir()
        self.g("init", "-q"); (self.repo / "f").write_text("0\n"); self.g("add", "-A")
        # author date differs from committer date: the file name must follow the committer date
        self.g("commit", "-q", "-m", "base", env={"GIT_AUTHOR_DATE": "2026-01-02T10:00:00+0000", "GIT_COMMITTER_DATE": "2026-01-05T10:00:00+0000"})
        self.base = self.sha()
        self.sha1 = self.commit("feat: TST-001 phase 1")
        self.sha2 = self.commit("feat: TST-001 phase 2")
        for d in ("_todos", "_todos_archived", "_runs/TST-001"):
            (self.repo / TM / d).mkdir(parents=True)
        self.put("_todos/TST-001-F_a.md", task("TST-001", "in_progress"))
        self.state("TST-001", [row(1, "committed", self.sha1), row(2, "committed", self.sha2)], "Decision: use sqlite — why: x\nRuling: F1 — accepted")
        self.g("add", "-A"); self.g("commit", "-qm", "chore: tasks")
    def g(self, *a, env=None):
        return subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                              capture_output=True, text=True, check=True, env=dict(self.env, **(env or {})))
    def sha(self):
        return self.g("rev-parse", "--short", "HEAD").stdout.strip()
    def commit(self, msg):
        (self.repo / "f").write_text(msg + "\n"); self.g("commit", "-qam", msg); return self.sha()
    def put(self, rel, text):
        p = self.repo / TM / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text)
    def state(self, i, rows, lines, base=None):
        (self.repo / TM / "_runs" / i).mkdir(parents=True, exist_ok=True)
        self.put(f"_runs/{i}/state.md", state(i, base or self.base, "\n".join(rows), lines))
    def at(self, *a):
        return subprocess.run([str(AT), "task", "report", *a], cwd=str(self.repo), capture_output=True, text=True, env=self.env)
    def ok(self, *a):
        p = self.at(*a); self.assertEqual(p.returncode, 0, p.stderr); self.assertNotIn("Traceback", p.stderr); return p
    def bad(self, *a):
        p = self.at(*a); self.assertEqual(p.returncode, 2, p.stdout); self.assertNotIn("Traceback", p.stderr)
        self.assertEqual(len(p.stderr.strip().splitlines()) <= 3, True, p.stderr); return p
    def rep(self, i="TST-001", day="2026-01-05"):
        return (self.repo / TM / "_reports" / f"{day}-{i}.md").read_text()
    def reports(self):
        d = self.repo / TM / "_reports"
        return {f: (d / f).read_text() for f in os.listdir(d)} if d.is_dir() else {}
    def needs(self, text):
        return text.split("## Needs you")[1].split("## Task")[0]

    def test_commits_in_row_order_dated_by_committer_date_and_rerun_identical(self):
        self.state("TST-001", [row(1, "committed", self.sha2), row(2, "committed", self.sha1)], "")
        self.ok("TST-001"); one = self.rep()              # committer date 01-05, not author date 01-02
        self.assertLess(one.index(f"- {self.sha2} feat: TST-001 phase 2"), one.index(f"- {self.sha1} feat: TST-001 phase 1"))
        before = self.reports()
        self.commit("chore: unrelated later commit")      # HEAD moves: the report must not
        self.ok("TST-001"); self.assertEqual(before, self.reports())
        self.g("add", "-A"); self.g("commit", "-qm", "chore: report with state")   # report + state.md in one commit
        self.ok("TST-001"); self.assertEqual(before, self.reports())
    def test_opt_in_codex_usage_counts_only_identified_owned_responses_in_dispatch_window(self):
        thread = "0199aaaa-0000-7000-8000-000000000001"
        time = "2026-01-05T00:00:02Z"
        home = self.tmp / "codex"
        self.env["CODEX_HOME"] = str(home)
        day = home / "sessions/2026/01/05"
        day.mkdir(parents=True)
        path = day / f"rollout-synthetic-{thread}.jsonl"
        meta = {"type": "session_meta", "payload": {"id": thread, "source": "exec", "thread_source": "user",
                                                    "cwd": str(self.repo)}}
        record = {"type": "token_usage_record", "timestamp": time, "payload": {
            "thread_id": thread, "response_id": "one",
            "usage": {"input_tokens": 70, "cached_input_tokens": 65, "cache_write_input_tokens": 3, "output_tokens": 4},
            "thread_token_usage": {"input_tokens": 900}, "turn_token_usage": {"input_tokens": 800}}}
        def log(*records):
            path.write_text("".join(json.dumps(r) + "\n" for r in records))
        def payload(**fields):
            return {**record, "payload": {**record["payload"], **fields}}
        def receipt(name, **fields):
            data = {"id": name, "provider": "codex", "role": "implementer", "context": "fresh",
                    "dispatch_cwd": str(self.repo.resolve()),
                    "started": "2026-01-05T00:00:00Z", "finished": "2026-01-05T00:00:04Z", **fields}
            self.put(f"_runs/TST-001/phase-1/dispatches/{name}.json", json.dumps(data))
        legacy = {"type": "event_msg", "payload": {"type": "token_count", "info": {
            "last_token_usage": {"input_tokens": 70}, "total_token_usage": {"input_tokens": 1000}}}}
        log(meta, record, record, legacy, payload(response_id="two"), payload(thread_id="parent"),
            {**payload(response_id="resumed"), "timestamp": "2026-01-05T01:00:00Z"},
            {"type": "response_item", "payload": {"text": "PRIVATE BODY"}}, payload(response_id=None))
        self.ok("TST-001", "--usage")
        self.assertIn("Codex usage unknown (no recorded Codex dispatches)", self.rep())
        receipt("first", codex_thread_id=thread, status="completed")
        receipt("duplicate", id="first", codex_thread_id=thread, status="completed")
        receipt("failed", status="failed")
        self.ok("TST-001")
        self.assertNotIn("Observed Codex usage", self.rep())
        self.ok("--usage", "TST-001")
        report = self.rep()
        self.assertIn("responses 2, input 140 (cached subset 130), cache writes 6, output 8", report)
        self.assertIn("Observed request input tokens (Codex, implementer): p50 70, p95 70", report)
        self.assertIn("1/2 recorded dispatches with identified responses", report)
        self.assertIn("incomplete for 1 implementer", report)
        self.assertIn("Provider-reported cost: unknown", report)
        self.assertNotIn("PRIVATE BODY", report)
        self.assertNotIn(thread, report)
        # Reused links must never charge a response to two overlapping reservations.
        receipt("overlap", codex_thread_id=thread, role="reviewer", status="failed")
        self.ok("TST-001", "--usage")
        self.assertEqual(self.rep().count("responses unknown, input unknown"), 2)
        log(meta, legacy)
        self.ok("TST-001", "--usage")
        self.assertEqual(self.rep().count("responses unknown, input unknown"), 2)
        # A local link must identify a regular rollout under the expected directory.
        outside = self.tmp / "elsewhere.jsonl"
        log(meta, record)
        path.rename(outside)
        path.symlink_to(outside)
        receipt("overlap", status="failed")
        self.ok("TST-001", "--usage")
        self.assertIn("0/3 recorded dispatches with identified responses", self.rep())
        path.unlink()
        log({"type": "session_meta", "payload": {"id": "different-thread"}}, record)
        self.ok("TST-001", "--usage")
        self.assertIn("0/3 recorded dispatches with identified responses", self.rep())
        for fields in ({"source": "cli"}, {"source": None}, {"thread_source": "subagent"}, {"thread_source": None},
                       {"parent_thread_id": "parent"}, {"forked_from_id": "parent"},
                       {"cwd": str(self.tmp / "different-repo")}, {"cwd": None}):
            with self.subTest(session_meta=fields):
                log({**meta, "payload": {**meta["payload"], **fields}}, record)
                self.ok("TST-001", "--usage")
                self.assertIn("0/3 recorded dispatches with identified responses", self.rep())
        log(meta, record)
        for fields in ({"session": thread}, {"codex_thread_id": thread, "dispatch_cwd": None}):
            with self.subTest(receipt=fields):
                receipt("first", status="completed", **fields)
                receipt("duplicate", id="first", status="completed", **fields)
                self.ok("TST-001", "--usage")
                self.assertIn("0/3 recorded dispatches with identified responses", self.rep())
        receipt("first", codex_thread_id=thread, status="completed")
        receipt("duplicate", id="first", codex_thread_id=thread, status="completed")
        later = "2026-01-05T01:00:00Z"
        log(meta, record, {**payload(response_id=None), "timestamp": later},
            {**record, "payload": {}, "timestamp": later})
        self.ok("TST-001", "--usage")
        self.assertIn("responses 1, input 70 (cached subset 65)", self.rep())
        self.assertNotIn("Codex usage incomplete", self.rep())
        log(meta, payload(usage={"input_tokens": 0, "cached_input_tokens": True, "output_tokens": -1}))
        self.ok("TST-001", "--usage")
        self.assertIn("responses 1, input 0 (cached subset unknown), cache writes unknown, output unknown", self.rep())

    def test_claude_root_usage_requires_matching_checkout_session_and_dispatch_window(self):
        import re
        sid = "0199aaaa-0000-7000-8000-000000000001"
        checkout = str(self.repo.resolve())
        self.env["CLAUDE_CONFIG_DIR"] = str(self.tmp / "claude")
        base = pathlib.Path(self.env["CLAUDE_CONFIG_DIR"]) / "projects" / re.sub(r"[^A-Za-z0-9]", "-", checkout)
        base.mkdir(parents=True)
        path = base / f"{sid}.jsonl"
        event = {"id": "review", "provider": "claude", "role": "reviewer", "status": "completed", "context": "fresh",
                 "session": sid, "claude_session_id": sid, "dispatch_cwd": checkout,
                 "started": "2026-01-05T00:00:01Z", "finished": "2026-01-05T00:00:03Z"}
        def receipt(name, **changes):
            self.put(f"_runs/TST-001/final/dispatches/{name}.json", json.dumps({**event, **changes}))
        def record(key, **overrides):
            return {"type": "assistant", "sessionId": sid, "cwd": checkout, "isSidechain": False,
                    "timestamp": "2026-01-05T00:00:02Z", "requestId": "r-" + key,
                    "message": {"id": "m-" + key, "role": "assistant", "model": "claude-test",
                                "content": "private text", "usage": {"input_tokens": 0, "output_tokens": 2,
                                "cache_read_input_tokens": 8, "cache_creation_input_tokens": 3}}, **overrides}
        def log(*rows):
            path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        def report():
            self.ok("TST-001", "--usage")
            return self.rep()
        receipt("fresh")
        first = record("1")
        log(first, first, record("foreign", sessionId="another"), record("side", isSidechain=True),
            record("earlier", timestamp="2026-01-05T00:00:00Z"), record("later", timestamp="2026-01-05T00:02:00Z"),
            record("other-repo", cwd="/other"), record("error", isApiErrorMessage=True), record("bad", requestId=None))
        expected = "responses 1, uncached input 0, cache reads 8, cache writes 3, output 2"
        result = report()
        self.assertIn(expected, result)
        self.assertIn("Observed request input tokens (Claude, reviewer): p50 11, p95 11", result)
        self.assertIn("Claude usage incomplete for 1 reviewer", result)
        self.assertNotIn("private text", result)
        self.assertNotIn(sid, result)
        def snapshot(output, reason):
            msg = {**first["message"], "stop_reason": reason, "usage": {**first["message"]["usage"], "output_tokens": output}}
            return {**first, "message": msg}
        provisional, final = snapshot(1, None), snapshot(37, "end_turn")
        for status in ("failed", "completed"):
            receipt("fresh", status=status)
            for block, output in ((provisional, "unknown"), (final, "37"), (first, "2")):
                with self.subTest(status=status, output=output):
                    log(block)
                    self.assertIn(f"responses 1, uncached input 0, cache reads 8, cache writes 3, output {output};",
                                  report())
        for rows in ((provisional, final), (final, provisional)):
            log(*rows)
            self.assertIn("cache writes 3, output 37", report())
        log(provisional, final, snapshot(38, "end_turn"))
        self.assertIn("cache writes 3, output unknown", report())
        boundary = {"type": "system", "subtype": "compact_boundary", "sessionId": sid, "cwd": checkout,
                    "isSidechain": False, "timestamp": event["started"], "uuid": "boundary",
                    "compactMetadata": {"trigger": "auto", "preTokens": 91, "postTokens": 8}}
        log(boundary, {**first, "uuid": "child", "parentUuid": "boundary"})
        self.assertIn("boundary-reported context 91 tokens before, 8 tokens after; next request input 11 tokens",
                      report())
        diagnostic = subprocess.run([str(AT), "doctor", "--context", "--usage", "TST-001"],
                                    cwd=self.repo, capture_output=True, text=True, env=self.env)
        self.assertEqual(diagnostic.returncode, 0, diagnostic.stderr)
        self.assertIn("boundary-reported context 91 tokens before, 8 tokens after; next request input 11 tokens",
                      diagnostic.stdout)
        self.assertIn("effective native trigger = unknown", diagnostic.stdout)
        for fields in ({"started": "invalid"}, {"context": "unknown"}, {"claude_session_id": None},
                       {"claude_session_id": "../file"}, {"dispatch_cwd": "/other"}, {"session": "returned-elsewhere"},
                       {"context": "resumed", "requested_session": None}):
            with self.subTest(fields=fields):
                receipt("fresh", **fields)
                self.assertIn("responses unknown, uncached input unknown", report())
        # A genuine resume may count new IDs. Replayed records from before it, even restamped, stay unowned.
        receipt("fresh", context="resumed", requested_session=sid)
        log(record("replay", timestamp="2026-01-05T00:00:00Z"), record("replay"), first)
        self.assertIn(expected, report())
        receipt("fresh")
        altered = {**first["message"], "usage": {**first["message"]["usage"], "input_tokens": True}}
        log(first, {**first, "message": altered})
        result = report()
        self.assertIn("responses 1, uncached input unknown, cache reads 8, cache writes 3, output 2", result)
        self.assertIn("0/1 identified responses with measured input", result)
        log(first, record("other", requestId=first["requestId"]))
        self.assertIn("responses unknown, uncached input unknown", report())
        log(first)
        receipt("second", id="repair", role="implementer")
        self.assertEqual(report().count("responses unknown, uncached input unknown"), 2)
        receipt("second", id="repair", role="implementer", claude_session_id=None)
        outside = self.tmp / "outside.jsonl"
        path.rename(outside)
        path.symlink_to(outside)
        self.assertEqual(report().count("responses unknown, uncached input unknown"), 2)

    def test_usage_withholds_unattributed_and_conflicting_receipts(self):
        def write(name, data):
            self.put(f"_runs/TST-001/phase-1/dispatches/{name}.json", json.dumps(data))
        verified = {"id": "ok", "role": "implementer", "provider": "codex", "cost_usd": 1.5, "status": "completed"}
        failed = {"role": "reviewer", "provider": "codex", "cost_usd": 20, "status": "failed"}
        conflict = {**failed, "id": "ambiguous"}
        other = {**conflict, "role": "coordinator", "cost_usd": 50}
        write("verified", verified)
        write("copy", verified)
        write("missing-id", failed)
        write("a", conflict)
        write("b", other)
        self.ok("TST-001", "--usage")
        report = self.rep()
        self.assertIn("1 receipt file(s) without a usable dispatch ID, 1 dispatch ID(s) with conflicting receipts", report)
        self.assertIn("Verified dispatches: 1 (completed=1)", report)
        self.assertIn("Provider-reported cost: total unknown; verified subtotal $1.5000", report)
        self.assertIn("0 verified dispatch(es) with identified responses; total coverage unknown", report)
        self.assertNotIn("Routing: reviewer", report)
        self.assertNotIn("Routing: coordinator", report)
        self.assertNotIn("Observed Codex usage (reviewer)", report)
        self.assertNotIn("Observed Codex usage (coordinator)", report)
        write("a", other)
        write("b", conflict)
        self.ok("TST-001", "--usage")
        self.assertEqual(self.rep(), report)
        # When only ambiguous evidence remains, the report must still describe the coverage gap.
        for name in ("verified", "copy"):
            (self.repo / TM / "_runs/TST-001/phase-1/dispatches" / f"{name}.json").unlink()
        self.ok("TST-001", "--usage")
        self.assertIn("Codex usage unknown (no verifiable Codex dispatch receipts)", self.rep())
        self.assertIn("Dispatch coverage unknown", self.rep())
        self.assertIn("Provider-reported cost: unknown", self.rep())

    def test_qualified_phase_commits_survive_report_and_archive_without_task_subjects(self):
        def git(code, *args):
            return subprocess.check_output(["git", "-C", str(code), "-c", "user.name=t", "-c", "user.email=t@t",
                                            *args], env=self.env, text=True).strip()

        def archive():
            return subprocess.run([str(AT), "task", "archive-evidence", "TST-001"], cwd=self.repo,
                                  env=self.env, capture_output=True, text=True)

        first, second = self.tmp / "one", self.tmp / "two"
        base = self.g("rev-parse", "HEAD").stdout.strip()
        git(self.repo, "clone", "-q", str(self.repo), str(first))
        git(first, "commit", "-qm", "shared change", "--allow-empty")
        shared = git(first, "rev-parse", "--short", "HEAD")
        git(self.repo, "clone", "-q", str(first), str(second))
        git(second, "commit", "-qm", "second only", "--allow-empty")
        specific = git(second, "rev-parse", "--short", "HEAD")
        (self.repo / ".local").mkdir()
        (self.repo / ".local/repos.map").write_text(f"alpha: {first}\nbeta: {second}\n")
        path = self.repo / TM / "_todos/TST-001-F_a.md"
        path.write_text(path.read_text().replace("| Status |", "| Repos | alpha, beta |\n| Status |")
                        + "\n## Completion summary\nDone.\n")
        notes = f"Note: Code base alpha {base}\nNote: Code base beta {base}"
        refs = [f"beta@{shared}", f"alpha@{shared}", f"beta@{specific}"]
        self.state("TST-001", [row(n, "committed", ref) for n, ref in enumerate(refs, 1)], notes, base)
        report = self.repo / self.ok("TST-001").stdout.strip()
        lines = [line for line in report.read_text().split("## Commits\n", 1)[1].splitlines() if line.startswith("- ")]
        self.assertEqual(lines[:3], [f"- {refs[0]} shared change", f"- {refs[1]} shared change",
                                     f"- {refs[2]} second only"])
        archived = archive()
        self.assertEqual(archived.returncode, 0, archived.stderr)
        self.assertEqual([line for line in path.read_text().splitlines() if line.startswith("Commit: ")],
                         ["Commit: " + ref.replace("@", " ") for ref in refs])

        # Morning reporting needs only the checkouts named by the rows. Closeout checks all declared repos.
        complete = path.read_text()
        path.write_text(complete.replace("| Repos | alpha, beta |", "| Repos | alpha, beta, unused |"))
        mixed = [*refs, self.sha1]
        self.state("TST-001", [row(n, "committed", ref) for n, ref in enumerate(mixed, 1)], notes, base)
        self.ok("TST-001")
        commits = report.read_text().split("## Commits\n", 1)[1]
        for ref in mixed:
            self.assertIn(f"- {ref} ", commits)
        refused = archive()
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("unused", refused.stderr)
        self.state("TST-001", [row(1, "committed", "unused@" + shared)], notes, base)
        self.assertIn("unused", self.bad("TST-001").stderr)
        path.write_text(complete)

        for wrong in (f"alpha@{specific}", f"unlisted@{shared}"):
            self.state("TST-001", [row(1, "committed", wrong)], notes, base)
            before = path.read_text()
            self.assertIn(wrong.split("@")[0], self.bad("TST-001").stderr)
            rejected = archive()
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn(wrong.split("@")[0], rejected.stderr)
            self.assertEqual(path.read_text(), before)
    def test_since_positive_leaves_out_reports_only_commits(self):
        self.ok("TST-001"); self.g("add", "-A"); self.g("commit", "-qm", "chore: only the report")
        self.commit("feat: later work"); head = self.g("rev-parse", "HEAD").stdout[:12]
        self.ok("TST-001", "--since", self.sha1); t = self.rep()
        sec = t.split("## Commits since")[1]
        self.assertIn(f"- {head} feat: later work", sec); self.assertIn("depends on HEAD", sec)
        self.assertNotIn("only the report", sec)
        self.ok("TST-001", "--since", "HEAD~1"); self.assertEqual(self.rep().count("feat: later work"), 1)  # recorded commits unaffected
    def test_symlinked_report_file_and_directory_are_refused(self):
        outside = self.tmp / "outside.md"; outside.write_text("keep\n")
        rd = self.repo / TM / "_reports"; rd.mkdir()
        (rd / "2026-01-05-TST-001.md").symlink_to(outside)
        self.bad("TST-001"); self.assertEqual(outside.read_text(), "keep\n")
        (rd / "2026-01-05-TST-001.md").unlink(); rd.rmdir()
        other = self.tmp / "elsewhere"; other.mkdir(); rd.symlink_to(other)
        self.bad("TST-001"); self.assertEqual(os.listdir(other), [])
    def test_blocked_row_shows_its_reason_and_open_parked_note(self):
        self.state("TST-001", [row(1, "committed", self.sha1), row(2, "blocked")],
                   "Phase 2: fix-loop cap reached with 2 open finding(s)\nPhase 1: complete\nNote: parked: which region?")
        self.ok("TST-001"); n = self.needs(self.rep())
        self.assertIn("- Phase 2 is blocked", n); self.assertIn("fix-loop cap reached", n)
        self.assertNotIn("Phase 1: complete", n); self.assertIn("- Note: parked: which region?", n)
    def test_driver_form_parked_note_follows_its_row(self):
        self.state("TST-001", [row(1, "committed", self.sha1), row(2, "parked")], "Note: parked phase 2: needs the key")
        self.ok("TST-001"); n = self.needs(self.rep())
        self.assertIn("- Phase 2 is parked", n); self.assertIn("Note: parked phase 2: needs the key", n)
    def test_parked_note_is_history_once_every_row_is_committed(self):
        self.state("TST-001", [row(1, "committed", self.sha1)], "Note: parked: rotate keys?")
        self.ok("TST-001"); t = self.rep()
        self.assertNotIn("rotate keys", self.needs(t)); self.assertIn("Nothing open.", t)
        self.assertIn("rotate keys", t.split("## Parked during the run")[1].split("## Commits")[0])
    def test_duplicate_ids_report_once(self):
        p = self.ok("TST-001", "TST-001"); self.assertEqual(len(p.stdout.split()), 1)
    def test_state_parse_error_and_unknown_task_exit_2_and_write_nothing(self):
        self.put("_runs/TST-001/state.md", "no front matter\n")
        self.bad("TST-001"); self.assertEqual(self.reports(), {})
        self.bad("TST-404")
        self.put("_todos/TST-005-F_x.md", task("TST-005", "open"))      # task file, no state, not archived
        self.bad("TST-005")
        self.put("_runs/TST-001/state.md", b"\xff\xfe\n".decode("latin1"))
        self.bad("TST-001", "TST-404"); self.assertEqual(self.reports(), {})   # one bad id: nothing written
    def test_archived_task_needs_base_line_or_since(self):
        self.put("_todos_archived/TST-003-F_c.md", task("TST-003", "done", "## Completion summary\n\nDone.\n- Decision: keep v1\n- Note: parked: rotate keys?\n"))
        p = self.bad("TST-003"); self.assertIn("Base:", p.stderr); self.assertIn("--since", p.stderr)
        self.ok("TST-003", "--since", self.base); t = self.rep("TST-003")
        self.assertIn("- Decision: keep v1", t); self.assertIn("Nothing open.", t)
        self.assertIn("rotate keys", t.split("## Parked during the run")[1])
        self.put("_todos_archived/TST-003-F_c.md", task("TST-003", "done", f"## Completion summary\n\n- Base: {self.base}\n"))
        self.ok("TST-003"); self.assertIn("2026-01-05-TST-003.md", self.reports())
    def test_archived_with_run_dir_reads_summary_and_todos_wins_over_archive(self):
        self.put("_todos_archived/TST-001-F_a.md", task("TST-001", "done", "## Completion summary\n\n- Decision: from archive\n"))
        os.remove(self.repo / TM / "_todos/TST-001-F_a.md")
        self.ok("TST-001"); t = self.rep()
        self.assertIn("- Decision: from archive", t); self.assertIn("- Decision: use sqlite", t); self.assertIn("Status: done", t)
        self.put("_todos/TST-001-F_a.md", task("TST-001", "in_progress"))
        self.ok("TST-001"); t = self.rep()
        self.assertIn("Status: in_progress", t); self.assertIn("Also present in _todos_archived", t)
    def test_hostile_git_config_changes_nothing(self):
        self.put("_runs/TST-001/state.md", state("TST-001", self.base, row(1, "committed", self.sha1), ""))
        self.ok("TST-001"); plain = self.reports()
        self.g("config", "log.showSignature", "true"); self.g("config", "core.abbrev", "40")
        self.g("config", "i18n.logOutputEncoding", "latin1"); self.g("config", "core.quotePath", "true")
        self.ok("TST-001", "--since", self.base)
        self.assertEqual(plain["2026-01-05-TST-001.md"], self.rep().split("\n## Commits since")[0])
        c = self.commit("feat: café ünïcode"); self.state("TST-001", [row(1, "committed", c)], "")
        self.ok("TST-001"); t = self.rep()
        self.assertIn(f"- {c} feat: café ünïcode", t); self.assertNotIn("No signature", t)
    def test_filesystem_errors_are_one_line_exit_2(self):
        rd = self.repo / TM / "_reports"; rd.write_text("a file\n")          # _reports is a file
        self.bad("TST-001"); rd.unlink()
        (rd / "2026-01-05-TST-001.md").mkdir(parents=True)                  # the target is a directory
        self.bad("TST-001"); shutil.rmtree(rd)
        rd.mkdir(); rd.chmod(0o500)                                         # read-only directory
        try:
            if os.access(rd, os.W_OK): self.skipTest("running as a user that ignores modes")
            self.bad("TST-001"); self.assertEqual(os.listdir(rd), [])
        finally:
            rd.chmod(0o755)
    def test_ledger_check_accepts_reports_dir(self):
        repo = self.tmp / "seeded"; shutil.copytree(ROOT / "plugins/agents-tasks/seed/docs", repo / "docs")
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True, env=self.env)
        run = lambda: subprocess.run([str(AT), "ledger", "check"], cwd=str(repo), capture_output=True, text=True, env=self.env)
        self.assertEqual(run().returncode, 0, "the seed alone must pass: " + run().stdout + run().stderr)
        (repo / TM / "_reports").mkdir(); (repo / TM / "_reports/2026-01-05-TST-001.md").write_text("# r\n")
        p = run(); self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
    def test_all_or_nothing_including_the_target_check(self):
        self.put("_todos/TST-002-F_b.md", task("TST-002", "open")); self.state("TST-002", [row(1, "committed", self.sha1)], "")
        (self.repo / TM / "_reports/2026-01-05-TST-002.md").mkdir(parents=True)
        self.bad("TST-001", "TST-002"); self.assertFalse((self.repo / TM / "_reports/2026-01-05-TST-001.md").exists())
    def test_symlinked_tasks_manager_is_refused(self):
        other = self.tmp / "moved"; shutil.move(str(self.repo / TM), str(other)); (self.repo / TM).symlink_to(other)
        self.bad("TST-001"); self.assertFalse((other / "_reports").exists())
    def test_symlinked_docs_is_refused(self):
        other = self.tmp / "moved"; shutil.move(str(self.repo / "docs"), str(other)); (self.repo / "docs").symlink_to(other)
        self.bad("TST-001"); self.assertFalse((other / "tasks_manager/_reports").exists())
    def test_phase_1_does_not_match_phase_12_lines(self):
        self.state("TST-001", [row(1, "blocked")], "Phase 1: reason one\nPhase 12: other phase")
        self.ok("TST-001"); n = self.needs(self.rep())
        self.assertIn("reason one", n); self.assertNotIn("other phase", n)
    def test_commit_cells(self):
        self.state("TST-001", [row(1, "committed", f"`{self.sha1.upper()}`"), row(2, "committed", "deadbeef"),
                               row(3, "committed", f"--output={self.tmp}/pwn")], "")
        self.ok("TST-001"); t = self.rep()
        self.assertIn(f"- {self.sha1} feat: TST-001 phase 1", t)             # backticks and upper case are read
        self.assertIn("- deadbeef\n", t); self.assertIn("not in this repository", t)   # missing object: no subject, one note
        self.assertFalse((self.tmp / "pwn").exists())                         # a non-hex cell never reaches git
        self.assertNotIn("--output", t.split("## Commits")[1])                # and is not listed as a commit
    def test_short_state_row_is_exit_2(self):
        self.state("TST-001", ["| 1 |"], ""); self.bad("TST-001")
    def test_file_mode_follows_umask_and_replace_keeps_mode(self):
        old = os.umask(0o027)
        try:
            self.ok("TST-001")
        finally:
            os.umask(old)
        f = self.repo / TM / "_reports/2026-01-05-TST-001.md"
        self.assertEqual(f.stat().st_mode & 0o777, 0o640)
        f.chmod(0o600); self.ok("TST-001"); self.assertEqual(f.stat().st_mode & 0o777, 0o600)
    def test_a_blocked_note_and_an_aborted_run_are_needs_you_and_a_finished_task_is_not(self):
        self.state("TST-001", [row(1, "committed", self.sha1), row(2, "blocked")], "Note: blocked phase 2: lane did not merge; work kept in /w/lane2\nNote: run aborted: old\nNote: run aborted: dirty tree")
        self.ok("TST-001"); n = self.needs(self.rep()); self.assertIn("work kept in /w/lane2", n); self.assertNotIn("Nothing open", n)
        self.state("TST-001", [row(1, "committed", self.sha1), row(2, "implementing")], "Note: run aborted: old\nNote: run aborted: dirty tree")
        self.ok("TST-001"); n = self.needs(self.rep()); self.assertIn("- Phase 2 is implementing", n); self.assertIn("run aborted: dirty tree", n); self.assertNotIn("old", n)
        one = self.reports(); self.ok("TST-001"); self.assertEqual(one, self.reports())
        self.state("TST-001", [row(1, "committed", self.sha1), row(2, "committed", self.sha2)], "Note: run aborted: dirty tree")
        self.ok("TST-001"); self.assertIn("Nothing open.", self.needs(self.rep()))
    def test_usage_errors(self):
        self.bad("../x"); self.assertIn("not a revision", self.bad("TST-001", "--since", "-x").stderr)
        self.bad("TST-001", "--since", "nope")
        self.assertEqual(self.reports(), {})
if __name__ == "__main__":
    unittest.main()
