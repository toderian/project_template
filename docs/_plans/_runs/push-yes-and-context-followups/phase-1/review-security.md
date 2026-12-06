Verdict: PASS, 0 blocking

## Status: DONE
## Verdict: PASS
## Categories checked: A01 access control (owner-yes gate), A04 insecure design (binding the yes to the action), A08 integrity (forging the store), LLM01 prompt injection, Agentic: tool misuse and identity binding, failure-path data exposure.
## Findings:
1. [M] (diff) plugins/agents-core/lib/grants.py:352-356 — a ref can be a filler word, and that turns a bare yes into a named yes. Advisory.
   - Cause: `names` is not checked against `YES_FILLER` or the yes words. The agent can add `refs/tags/it`, `push`, `please` or `vit` to the push, or the rule protects a branch called `release`.
   - Effect: "yes push it", "ok, push", "yes please" or "yes, release" then count as named. They release a stale entry for 30 min, even when they answer a different question (Q4).
   - Not blocking: a bare yes could already release a quietly re-parked push before this change (finding 4).
   - Fix: remove filler and yes words from `names`. Strip the leading `v` only when a digit follows it (today branch `vendor` also matches "endor").
2. [L] (diff) grants.py:372 — `rec.get("ancestor") != harness_pid() != 0` means `ancestor != pid and pid != 0`. Advisory.
   - Effect: when `harness_pid()` returns 0 in the prompt hook, the check passes and a grant is written. The old `_live(p)` dropped the entry in that case.
   - Not exploitable alone: `yes()` checks the PID again through `_live` (line 309) when the grant is used.
   - Fix: `pid = harness_pid(); if not pid or rec.get("ancestor") != pid: unlink`.
3. [L] (diff) grants.py:377 — the "no" list misses "nah", "not now", "hold", "abort" and the curly "don’t". Advisory.
   - Effect: those only mark the entry stale. A yes that names the ref can still release it within 30 min, so this is acceptable.
4. [L] (pre-existing) block-dangerous-git.sh:264,279 and grants.py:322 — the grant covers less than the whole command.
   - The key holds the remote URL, the target branch and any `refs/tags/` tags.
   - It does not hold the source ref or commit: `git push origin evil:master` has the same key as `git push origin master`.
   - A bare tag (`v1.0`) is read as a branch. Tag pushes are never gated (line 411).
   - A bare yes binds to whatever was parked last. The agent can re-park the same key, which refreshes `ts` and clears `stale`, then ask an unrelated yes/no question. The owner's only signal is the `Recorded: one-use yes for <key>` system message.

## Answers
- **Q1:** only `answer()` creates a grant, through UserPromptSubmit and `owner-grant.sh:34`.
  - Subagent replies, tool output and task notifications do not go through that hook. `<task-notification>` is skipped at grants.py:365.
  - Wrapped prompts and multi-line pastes fail `_yes_ref`.
  - The `additionalContext` "Parked:" line is text for the agent only. It writes nothing and holds only the key, with no userinfo.
- **Q2:** refs match exactly, word by word, ignoring case; `1.28.0` maps to `v1.28.0`. There is one slot per session.
  - A second park with a different key is refused while the first entry is live and not stale (line 320).
  - A stale entry is replaced. A yes naming the old refs then marks the new entry stale and releases nothing (test_git_rules.py:249-252).
  - A replacement with the same branch but no tag can be released by "yes push master", which names that branch.
- **Q3:** the grant is used once. `take` deletes it (331-335), every owner prompt deletes an earlier yes (367), and the pending entry is deleted when the grant is written (388).
  - It is tied to the session (cleaned SID) and to the harness PID when used.
  - A force push is always refused (block-dangerous-git.sh:358,367). Changing the tags changes the key (line 279).
  - The replay test is at test-hooks.sh:76. The source commit is not bound (finding 4).
- **Q4:** a bare yes on a stale entry releases nothing (grants.py:382), except through finding 1.
- **Q5:** the agent cannot reach the store directly.
  - Bash commands naming the store path are refused (block-dangerous-git.sh:501), and so are `grants.py park|yes|prompt` and importing it (511-514).
  - The Write tool is refused there by block-write-sensitive.sh:25.
  - Remaining risk (accepted, pre-existing): a script file built from variables, running as the same user.
- **Q6:** a reply starting with no, nope, don't, dont, stop, wait or cancel deletes the entry (377).
  - An entry 30 min old (`REF_TTL`) is deleted at the next prompt (372). The grant expires after `YES_TTL` (309).
  - For blocking a new park, an entry stops counting after 10 min (`_live`).
  - Failure-path data: the pending file now also stores branch and tag names. Nothing new is logged.

## Tests at risk: none
- test-hooks.sh:57 changed its expectation from `none` to `PARKED`. It still checks that a later bare yes records nothing.

## Summary: the gate keeps its session, PID and one-use binding. Finding 1 (a filler-word ref turns a bare yes into a named one) should be fixed in a follow-up.

Report: docs/_plans/_runs/push-yes-and-context-followups/phase-1/review-security.md

Status: DONE