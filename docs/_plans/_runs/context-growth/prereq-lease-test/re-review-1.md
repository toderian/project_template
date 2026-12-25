Status: DONE
Verdict: PASS

[Important] unbounded wrapped loop and `at` calls with no timeout: closed (scripts/tests/test_lease.py:31, scripts/tests/test_lease.py:272)

No new Critical or Important findings.

Checked by reading the code. I ran no test or command.

- Limits: the wrapped loop stops after 1200 polls (scripts/tests/test_lease.py:272). The state poll stops after 30 s or when `p` exits (:277). `p.wait` has a 30 s limit (:282), and every `self.at` call has 120 s (:31).
- Stuck call: `plugins/agents-core/bin/at` uses `exec python3`, so the timeout kills the process doing the work. The case then fails with `TimeoutExpired`.
- Claims: held (:279), second taker refused (:280) and free after the command ends (:283) are still asserted.
- Default timeout: callers can override it. The `self.at` calls in this file run short commands (`true`, `sys.exit(7)`, guard, take, release, list) or are expected to be refused. The long `sleep 30` wrapped runs use `Popen`, which the default does not affect. I found no passing case that 120 s should break.
- Cleanup: `release.touch`, `kill` and `wait` (:275) run before the temporary directory is removed. The orphaned `sh` then exits on the release file or the missing directory.

Report: docs/_plans/_runs/context-growth/prereq-lease-test/re-review-1.md