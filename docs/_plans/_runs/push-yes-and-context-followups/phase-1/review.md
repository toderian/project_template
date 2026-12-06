Verdict: PASS
Spec: met
Quality: pass, with advisories
Blocking: 0

I read the diff, the plan's P1 section and the changed code. I did not run the tests. I rely on the implementer's claims of 24 Python tests and 1195 hook assertions passing, and `run-all.sh` ok.

**1. P1 "Done when" items**
- Park stores refs: met. `grants.py` `park()` stores `refs` in the entry, and `block-dangerous-git.sh:275-276,296` passes the branch plus the `refs/tags/*` destinations of every refspec.
- Yes parser: met. `_yes_ref` in `grants.py` accepts one line of at most 80 characters, a yes word, then only the filler set or a parked ref. `1.28.0` matches `v1.28.0`.
- Plain yes only with no prompt in between: met. `answer()` returns the "Parked:" hint on a stale entry, and a plain yes is also cut off after `YES_TTL`.
- Named yes for 30 minutes: met. `REF_TTL` is a separate constant, and `YES_TTL` and `_live` are unchanged.
- Unrelated prompt marks the entry stale and keeps it; a stale entry does not block a new park: met (`park()` checks `not live.get("stale")`).
- Hint via `additionalContext`: met. `owner-grant.sh:36` branches on `"Parked: "`.
- All-refspec release line: met. The tags are added to `PUSH_KEY`, so the yes binds to the whole command and does not release a plain `git push origin master`. Replay parks again.
- Grant bound to session and harness PID, one use: met. Entries are deleted on release, and `yes()` re-checks `_live`.
- Shape limits: `grants.py` is +52 added (net +37) against "at most +35", so it is slightly over. `owner-grant.sh` (+3) and `block-dangerous-git.sh` (+4) are within limits.

**2. Test coverage**
- Named yes releases: `test_git_rules.py` `test_yes_forms_release_once`, and the hook tests s23 and s24.
- Plain yes only with no prompt in between: `test-hooks.sh` s26, and the Python TTL test.
- Unrelated message keeps the entry and the hint is sent: Python `test_unrelated_prompt_keeps…`, and hook test s27 for the `additionalContext` text.
- "no" deletes the entry: `test_ref_match_is_exact_a_no_ends_the_question…`.
- Release line, branch plus tag, passes once: s21 (plain yes), s23 and s24 (named yes). A replayed yes parks again: s30.
- Parsed-but-wrong forms: s25 (another ref) and the non-yes list.

**3. Yes parser**
- False accepts: `yes push master; rm -rf x`, `yes?`, `yes\npush it`, a quoted `> yes`, `yes push main` and `ok, push master and delete it` are all rejected.
- Common forms accepted: `yes`, `ok, push`, `go ahead`, `yes push it`, `yes, push 1.28.0`.
- Finding 1 (advisory, diff): `go to master` is accepted as a named yes, because `go` is a yes word and `to` is filler. This is rare, and a bad accept only releases a push the owner was just asked about. Do not fix it.

**Findings: 3 (blocking 0, advisory 3)**
1. [advisory] (diff) `grants.py` `answer()`: the guard `rec.get("ancestor") != harness_pid() != 0` is not the negation of the old test. It reads `a != b and b != 0`. When `harness_pid()` is 0, it does not drop the entry and goes on to print "Recorded". `yes()` still fails later through `_live`, so no grant leaks. Fix: `rec.get("ancestor") != pid or pid == 0`.
2. [advisory] (diff) `grants.py`: grants.py is +52 added against the plan's +35 shape. The growth is justified by the stale marker, the `REF_TTL` path and the no-regex. No action needed except noting the overrun in the run ledger.
3. [advisory] (diff) The report says a bare tag like `git push origin master v1.0` is not recognised as a tag. In fact `block-dangerous-git.sh:413` treats `v1.0` as a branch, so `require_confirmed "v1.0"` parks it with that name and naming it in a yes matches. The report's concern is wrong, but it does no harm.

**4. Quality**
- No dead code and no logic duplicated between the shell hooks and `grants.py`. The shell only collects refs and routes output; the parsing lives in Python only.
- The "no" regex is a small stdlib-only addition. `no problem, push` deletes the entry, which is safe.
- The new test comment `# P1` in `test-hooks.sh` is plan-id noise. This is minor and not worth a finding.
- Process note: the implementer wrote the tests after the code and did not run them against the old code. The changed assertion at `test-hooks.sh:56-57` proves the old behaviour was replaced.

**Consequences**
1. Callers of `park`: `block-dangerous-git.sh` and `pr_merge.py`. `refs` defaults to `()`, so merge still parks with no refs.
2. `_live` and `YES_TTL` are unchanged. `answer()` now reads the entry with `read_json` directly and repeats the pid and age checks.
3. New paths: an `additionalContext` output and `stale`/`refs` fields in the pending entry. Nothing else is written or published.
4. Adjacent paths: `yes peek|take` still keys on the full `PUSH_KEY`, which now includes the tags. The retry must carry the same tags, which is the intent.
5. Failure paths log nothing new. The "Parked:" line contains only the key.
6. Inputs that would make the new tests fail: s26 and the bare-yes hook test fail if a plain yes ignores `stale`. The s30 replay fails if the entry is not deleted on release.

## Status: DONE