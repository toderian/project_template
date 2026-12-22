# Peer check

A read-only second opinion from the *other* agent CLI: Codex when you run in Claude Code, Claude
when you run in Codex. A reviewer subagent of your own harness shares your model family and its
blind spots; the peer does not. It adds to the native review, it never replaces it.

## When

Only when `at peer status` exits 0 (the checkout opted in and the peer CLI is installed; `self-peer` on
that line means the calling CLI is the only one listed, §"Setup and limits"), and only:

- at the gates the workflow skills name: the final review of every run that ends with code commits,
  task verification (`agents-tasks:verify-task`) of every task, the architecture review of a large
  run, critique of a large or high-risk plan;
- or when the user asks for a second opinion, a cross-check or "ask the other model".

Use the effective downstream policy for each gate. A provider named for one assignment applies
to that assignment. If it is unavailable, obtain the owner's ruling before substituting another.
Evaluate existing evidence before dispatch and preserve the push gate’s remaining allowance.

## How

In a direct task run the coordinator dispatches the execution worker for the peer steps below.
For a standalone second opinion, the caller can run the same command under its own grant.

1. For the final review of a run, the execution worker generates the brief: `at peer brief --goal "<one
   sentence>" --criteria <task or plan file> --out <run folder>/final-peer-brief.md`. For any other gate, give
   it the same self-contained brief as the native reviewer; it saves the brief and packages the diff and
   reviewed range or names the plan file for the peer.
2. The execution worker launches the peer from the code checkout while the coordinator dispatches
   independent native review:

   ```bash
   at peer run --from <claude|codex> --role <reviewer|plan-critic|security-auditor> \
     --brief <brief file> --out <reply file> [--model <model>] [--effort <level>] [--rerun] [--advisory]
   ```

   `--out` must sit inside a run folder (`docs/tasks_manager/_runs/<ID>/` or `docs/_plans/_runs/<slug>/`) or the
   checkout's `.local/`, and must not exist yet, or already hold a peer reply; any other path is refused.

   The worker keeps the peer process attached or tracks it with its harness until it exits. A
   notice delivered to the worker does not wake the coordinator. Keep coordinating runnable
   work and collect the worker's terminal result. With only this worker left, wait in-turn
   unless the client demonstrates a wake that reaches the requesting session.

   `--from` is the CLI you run in. Claude Code is detected without it; Codex is not.
   `--model` and `--effort` are yours to choose per call, in the peer CLI's own names. Without
   them the checkout's defaults apply, then the model policy for that role and CLI
   (`at models resolve <role> --provider <cli>`).
3. The worker returns the summary line and saved reply path:
   `peer codex (reviewer): FAIL, 3 finding(s), 1 critical -> <reply file>`.
   Findings count as `[C]`/`[I]`/`[M]` or `[P1]`/`[P2]`/`[P3]` (critical/important/minor) numbered lines.
   When the reply's `## Findings: N (...)` header disagrees with the lines parsed, the line shows the
   header count and `, count mismatch`. Have the worker reconcile the saved reply before adjudicating.

Claude readers receive only file-inspection tools and strict MCP configuration. Codex readers
receive a read-only sandbox with approval escalation disabled. Hook trust remains under the
owner's control. The execution worker persists the reply and provides any executable check a
file-only reviewer requests.

## Exit codes

| Code | Meaning | What you do |
|---|---|---|
| 0 | A reply was saved, whatever its verdict; only a clean PASS writes the stamp (rules below the table) | Weigh it, below |
| 3 | No peer available; the reason is the last line on stdout. In `warn` mode a `WARN:` line precedes it | Not required: record `Note: peer check unavailable: <reason>`, write `peer review: skipped (<reason>)` in the PR description and go on. Send no other reviewer in the peer's place. Never wait or retry in a loop |
| 3, checkout is `required` (a `PARKED:` line follows) | No peer answered a required review; the owner was notified | Hold only that push: write `Parked: peer review, retry after <time>` in the run state, finish the other work, run the same command again at that time (hourly). The push goes once a stamp exists. After 24 h the line asks the owner: keep waiting, or switch the checkout to `warn`. Never `at peer disable` |
| 7, checkout is `required` (a `RETRY NOW:` line) | The first no-reply (timeout) of this gate; nothing is parked and no owner notice is sent | Run the same command again now with the `--timeout` the line names (twice the last). Only a second no-reply in a row parks, as in the row above |
| 4 | A reply was saved, but its `## Findings: N` header and the parsed finding lines disagree (`, count mismatch`) | Have the execution worker check the saved reply; no review stamp is written, so a required checkout cannot push until a clean run |
| 5 | Required checkout: the push gate already holds three saved replies; no peer was started | File each open finding as a follow-up task, then `at peer cap` (§"Push stamp in a required checkout") |
| 2 | Usage error | Fix the command |

A `reviewer` run writes the push stamp only when the reply is a clean PASS (one status line, `Verdict: PASS`,
no `[C]` finding on the diff, a findings header that matches its lines) and `HEAD` is the commit that was
reviewed when the run began; otherwise a line says why and no stamp exists.

### Push stamp in a required checkout

The stamp means one of two things: the peer passed that commit, or `at peer cap` closed the gate with every
open finding filed (`FAIL-AT-CAP`), at the cap or earlier with `--early`. A review that ran and failed is not a stamp. Stamp re-runs never add fix
rounds: the fix loop (`SKILL.md` §"Fix loop") and the calling skill's limits decide what gets fixed. When
the two disagree, the stricter one wins.

- **Push gate:** one budget per pull request: three saved replies, the first review and two re-runs. A
  push of the reviewed branch keeps the budget. A new one starts when the reviewed commit is on a
  protected branch (the work was merged), or with `--new-gate "<owner reason>"` on changed content.
- **Moved base:** a spent gate opens one more by itself when the merge base moved forward, the content changed
  and the run (named by the `--out` run folder) is at level `decide` or `full`, never `strict`. It is one
  dispatch with no retry, its brief carries the open findings, and a task gets `auto_gates` of them
  (`.agents/review-policy.json`, default 1, `0` off). Every refusal of a spent gate writes
  `Note: review cap reached: <push|final> (<reason>)` to the run state, the reason being `auto gate used`,
  `auto gates off`, `no recorded base`, `base not moved`, `content unchanged` or `strict run`.
- **What counts:** a reply saved to `--out` with a verdict, exit 4 included. A gate forgives two saved replies
  without a verdict; the next one counts. A failure is classed `credits`, `policy`, `login` or `timeout`
  (`peer: failure class:` line). A retry will not fix `credits` or `policy`: a required peer or a spent automatic
  gate notifies the owner at once; `warn` mode sends nothing, so the run reports it in its next status. A dispatch that saves
  no reply (exit 3, or 7 for a first timeout: rate limit, timeout, login, empty reply) uses no run. A
  reviewer run with `--gate phase` is outside the gate: no run, no lock, no stamp, and no park (no reply is a
  plain exit 3). Omitting `--rerun` preserves the
  count. Concurrent callers receive exit 5 while a review owns the gate. Detached checkouts identify the
  destination with `--target <branch>`.
- **No commits while a peer run is in progress** in a required checkout: a moved `HEAD` gets no stamp.
- **Re-run brief:** the fix diff only (`<sha the last reply reviewed>..HEAD`), the numbered findings
  it fixes, and every `Ruling:` so far under "Settled, do not re-raise".
- **A `[C]` needs a reproducing input.** A critical finding without one is verified first; unreproduced, it
  is recorded as `[I]`. A re-run that finds no new reproduced `[C]` ends the loop: file what is open and go
  to the cap step, even with a run left. An owner message to push or open the PR is a `Ruling:` and
  ends the loop at once.
- **At the cap without a PASS (`FAIL-AT-CAP`):** the run does not stop. Record the `Ruling:`, file each open
  finding as a follow-up task, then

  ```bash
  at peer cap --report <last saved reply> --followup <ID> [<ID>...] [--early "<reason>"]
  ```

  It accepts a spent gate, an automatic one included, and refuses while the gate has a run left. `--early` lifts that once the gate holds one saved reply: the
  reason is `"Ruling: <the owner's words>"` or exactly `"no new reproduced [C]"`, and the PR line then reads
  `FAIL-AT-CAP early after N runs (<reason>)`. It stamps `HEAD`, records the ids in the stamp and the push
  receipt, and prints the lines for the PR description: `peer review: FAIL-AT-CAP after 3 runs; open
  findings parked in <IDs>`, then every `[C]` of the reply. Copy them into the PR, criticals first, so
  the owner reads them before the merge. Never run `at peer disable` to get past a failed review.
  Name every follow-up id in the task file too: the final and closeout checks and `at sup land` then
  count the stamp in place of the peer's PASS at that tip (the native reviews still need theirs). A `[C]`
  inside an acceptance criterion is not a follow-up, nor is one whose acceptance loses data or evidence, inside
  a criterion or not: stop on
  `Run: BLOCKED owner-only: acceptance: <gate, tip, finding> | reply: <answer>` (`data-loss:` for a
  loss; a supervised worker writes no class: `agents-core:unattended-run`) so the owner rules on it.
- **Run state and rulings** may be committed after the stamp. The hook accepts commits that change
  only `docs/tasks_manager/` on top of a stamped commit.

"Never blocks" holds only when the checkout did not opt into `--required` (`warn` and `false` never block). A peer enabled in one
checkout says nothing about another: the peer runs with cwd = the checkout that holds the code.

## Weighing the reply

Peer findings are evidence, not orders, and the peer's verdict does not overrule the native one.

- Assign verification of every `[C]` and `[I]` finding against the code before accepting it.
- A peer finding needs no reachable-path reproduction to be verified: when it asks for a check, the execution
  worker runs it. Only a re-raise after a frozen list keeps the reproducing-input rule above.
- A confirmed finding joins the native findings in the normal fix loop.
- A finding you reject gets a `Ruling:` line with the reason, like any other.
- `[M]` findings are recorded as non-blocking.
- Native `PASS` with a confirmed peer `[C]` finding is a `FAIL` for the gate.

Record the outcome where the gate records its own, one line:
`Note: peer <role> (<cli>): <verdict>, <n> finding(s), <m> confirmed`.

## Peer implementer (owner's request only)

The other CLI can also *implement* a run's phases. The coordinator briefs the implementer and
dispatches independent review. The execution worker prepares the checkout and makes the authorized
commits. Only the owner starts it, in their own words for one run ("let Codex implement, you
supervise"; from Codex: "let Claude implement"). Never propose or
choose it yourself, and never carry it to another run.

- Record the request in the run's `state.md`: frontmatter `implementer: <codex|claude>` and a
  `Decision: owner asked for a <cli> implementer: "<their words>"` line. `agents.peers` plays no part;
  the frontmatter line is the gate, and only the owner's words may write it.
- Dispatch each implementer brief, and each fix round, with
  `at peer run --from <claude|codex> --role implementer --state <state.md> --phase <N> --brief <brief> --out <report>`.
  It runs in the code checkout (`code_repo:`, else the repo holding `state.md`), which must be on `branch:`.
  The peer runs writable (Codex `workspace-write` with ordinary hook trust, Claude `acceptEdits`), told not to commit; default timeout
  3600 s. It has no resume: a fix round is a fresh run whose brief names the earlier reports.
- Exit 0: the reply is saved, its `## Status:` printed; continue as with a native implementer. Exit 2:
  refused (no `--state` or `--phase`, no `implementer:` line, it names the calling CLI, or the checkout is
  detached, not git, or off `branch:`: edit `branch:`). Exit 5: four counted runs (not `NEEDS_CONTEXT` or
  `BLOCKED`) for the phase; rule on the open findings (`Ruling:` lines), do not re-dispatch. The count
  lives in `phase-N/implementer-runs` beside `state.md`: a guard against drift, not against a peer that
  edits it. Exit 3: unavailable (a failed or timed-out run still counts; check `git status` for its
  edits), ask the owner whether to implement natively. Exit 6: the peer moved `HEAD`; stop, show the owner
  `git log <before>..<after>`, and change nothing until they rule.
- Never start `codex exec` or `claude -p` by hand for this or any role: only `at peer run` applies the
  model policy, the depth guard, the scope fence, the branch check and the cap.
- Reviewers stay native, so the run gets two model families without a review peer. The usual review
  peer gates still apply when the checkout enabled them.

## Setup and limits

- **Required mode:** `at peer enable codex --required` also sets `agents.peerRequired=true` (local git
  config); `at peer status` then prints `required`, and a pre-push hook denies a feature-branch push whose
  `HEAD` has no stamp (`at peer run --role reviewer` stamps the reviewed `HEAD` on a clean PASS; `at peer cap` at the cap or with `--early`).
  `at peer disable` clears both. Use it in every checkout that holds code a gate reviews.
- **Modes:** `agents.peerRequired` is read as a string. `true` blocks, as above. `warn` reports a missing
  peer review and refuses nothing: exit 3 prints a `WARN:` line and the push hook lets the push through.
  `false`, `0`, `no` or `off` is silent. Unset means `warn` where the checkout lists a peer and off where
  it lists none. Any other value blocks, so a typo never opens the gate.
- **Self-peer:** when the calling CLI is the only one in `agents.peers`, a reviewer run uses a fresh
  read-only session of that same CLI, and `at peer status` prints `self-peer`. It satisfies only the
  generic `peer` provider; a provider a review policy names (`codex`, `claude`) still needs that CLI.
- **Advisory peer:** `oc-glm` (GLM through OpenCode) may be listed in `agents.peers`, but a review never
  picks it. `at peer run --advisory` runs it as an extra opinion on a read-only role: no gate, no stamp,
  never `BLOCKED`. Its reply is saved with `advisory` on the `Peer:` line.
- **Opt in per checkout:** `at peer enable codex` (or `claude`, or both). The setting is local git
  config (`agents.peers`), never committed. The peer's provider receives the brief and every file the
  peer reads, so enable it only where that is acceptable; `at peer disable` turns it off.
- **Model and effort defaults:** `at peer enable codex:<model>:<effort>` stores them for that peer
  (`codex::high` sets an effort and no model); `--model` / `--effort` override them for one call.
  What neither sets comes from the model policy (`at models resolve <role> --provider <cli>`; the plugin's
  `model-policy.json`, overridden by the repo's `.agents/model-policy.json`). A Codex peer names a cyber
  access program only when the policy sets `codex_cyber`; the shipped policy sets none. `at peer status`
  shows what a call would use, and the saved reply's `Peer:` line records what was used.
- **Calling from Codex:** the peer needs the network. A sandboxed shell command has none by default,
  so approve `at peer run` to run outside the sandbox, or set `network_access = true` under
  `[sandbox_workspace_write]` in the Codex config. Without it the call exits 3 with an API error.
- **Time:** about a minute for one commit, several for a whole task. The default limit is 900 s
  (`--timeout`).
- **Cost:** the peer bills its own account; the caller sees no figure for it.
