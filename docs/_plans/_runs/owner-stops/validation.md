## Status: DONE_WITH_CONCERNS
## Verdict: FAIL

Commit cac66cf. 38 ticked criteria: 36 pass, 1 fail, 1 not run. One fault probe also breaks a P1 guarantee.
Probes: `validate/probes/`.

## P1
| Criterion | Probe | Result |
|---|---|---|
| Grant reads pass, writes denied | p1.py | PASS |
| reset/clean only under temp | p1.py, p1b.py | PASS, see note 1 |
| force-with-lease for the run's own branch, deny cases | p1c.py | PASS, see finding 1 |
| curl pipe in quoted grep; `&` + `wait` | p1.py, p1b.py | PASS |
| Listed deny tests | p1.py, p1c.py, p1d.py | PASS, see note 2 |

## P2
| Criterion | Probe | Result |
|---|---|---|
| Coordinator memory, run dir, `date`, `at ... \| head/tail/grep/wc` | p23.py | PASS |
| `pr ready` denied, `pr status --wait` allowed | p23.py | PASS |
| Codex question gate, marked unverified | p23.py, p2b.py | PASS |
| sup-guard `grep -E`, `tail`, `wc` on own results only | p2b.py | PASS |
| Read-only headless reviewer: temp dir, no bytecode, no pytest cache | p2b.py, p2c.py | not run (note 3) |

## P3
| Criterion | Probe | Result |
|---|---|---|
| WAITING on live subagent; five-refusal cap | p23.py | PASS |
| Default classes, strict check without grant (single source not observable) | p23.py | PASS |
| `new gate` refused; `review cap` needs the Note | p23.py | PASS |
| Missing `reply:` asked once | p23.py | PASS |
| BLOCKED push/PR gets the push command | p23.py | PASS |
| `Awaiting merge:` ends the run; deny without it | p23.py | PASS |
| Strict context lets handoff/state through; resume command | p23.py | PASS |

## P4 (stub `gh`)
| Criterion | Probe | Result |
|---|---|---|
| `status --wait`, `ready` | p4.py | PASS (un-draft not probed) |
| Push gate denies: check stamp, review stamp, ask branch | p4.py | PASS |
| No PR, closed, unknown state, partial rerun, dry-run | p4.py | PASS |
| Unknown step or key errors | p4.py | PASS |

## P5 (fake `codex`)
| Criterion | Probe | Result |
|---|---|---|
| One auto gate, open findings, deny cases, Note once | p5b.py | PASS |
| Two replies without verdict forgiven; class; reported at once | p5.py, p5d.py | PASS |
| Ceiling cap+2, policy wins, stops when count is flat | p5e.py, p5f.py | PASS |
| Implementer cap reads allowance | p5j.py | PASS |

## P6
| Criterion | Probe | Result |
|---|---|---|
| `ruling add/list`, refusals | p6.py, p6e.py | PASS |
| `init` removes only seed rules; lease not denied | p6.py | PASS |
| `doctor` warnings, writes nothing | p6.py, p6b-d.py | **FAIL** (contradicting lines) |

**FAIL detail.** In a repo after `at init`, add under `## Autonomy and git` the previous seed's line, then run `python3 -I plugins/agents-core/lib/at.py doctor` (p6d.py):

`- Default autonomy is **L1** (local development): inspect, edit, and commit locally; no pushes and no`

Expected: a warning with `AGENTS.md:<line>`. Actual: none. Using the whole v1.37.0 seed AGENTS.md, only `misses the seed bullet "The git rules decide a push."` appears.
Also silent: `- No pushes.`, `- Never push.`, `- Push only when the owner asks.`, `A push needs both.`
Flagged correctly: `Never push without an explicit owner request.`
`adopting-updates.md` documents that doctor "matches only a few phrasings"; accepting that limit is the owner's call.

## P7
| Criterion | Probe | Result |
|---|---|---|
| Service/host leases, takeover, restore protections (`--serve` and PID stop not run) | p7.py | PASS |
| `task status --all` | p7.py, p7s.py | PASS |
| `sup land` with untracked files | p7l.py | PASS |
| Id reservation reads local and remote refs | p6b.py | PASS |

## P8
| Criterion | Probe | Result |
|---|---|---|
| Seed and git-discipline push wording | p8.py | PASS |
| execute-plan; unattended-run; ask; setup-project | p8.py | PASS (text only) |
| SKILL.md < 500 lines, full ids; `build.py --check` | p8.py, p2b.py | PASS (`test_skill_commands.py` not run: existing test) |

## Fault-injection findings
1. **[C] Forged `Created:` line unlocks a force push of a shared branch.** In p1c.py, a branch that existed before the run is correctly denied. After `echo "Created: feat/x <git-common-dir>" >> .../_runs/ABC-1/state.md`, `git push origin --force-with-lease=feat/x:<sha> feat/x` exits 0. The hook does not distinguish a typed line from the tool's line.
2. **[I] Corrupt lease file frees a held lease.** Write `{garbage` to `leases/preview.json`; a second session's `at lease take preview --for ABC-2` exits 0.
3. **[I] Truncated hook payload allows.** `{` on stdin to `block-dangerous-git.sh` exits 0 with jq errors.
4. **[I] A quoted or fenced `Run: BLOCKED ...` line, followed by "still working", ends the turn.** Same in v1.37.0.

Other fault probes held: emptied marker, memory symlink/traversal, ruling newline injection, malformed JSON configs, garbage `gh`, junk marker.

## Notes
1. reset/clean passed with `TMPDIR` containing the repo. Repos under `/tmp` were denied with `TMPDIR` unset or `/tmp`. The sandbox `HOME` is also under `/tmp`, which may be the cause; unverified.
2. Unarmed, `i=bash; $i -c "git push --force origin feat"` and `g=git; $g push --force origin feat` pass the git hook, as in v1.37.0. Armed runs deny the variable forms tried. The variable-resolution box is unticked.
3. A fake `codex` reviewer under `at task run` and `at peer run` received no `TMPDIR`, `PYTHONDONTWRITEBYTECODE` or `PYTEST_ADDOPTS`. The `claude` reviewer had only Read/Glob/Grep, because my fake could not answer its sandbox probe. Needs a live check, including whether this is meant to cover Codex.

## Boundary and method
- One grep for env variable names showed me two source lines (`task_run.py:515-516`). No verdict rests on them.
- The installed plugin hook in my session refused one heredoc that held grant-import strings as fixtures. I wrote probe files with the Write tool and dropped those probes (unticked box).
- The source checkout now has uncommitted changes (lib, hooks, skills, tests). I did not make them; this verdict covers cac66cf only.
