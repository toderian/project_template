"""Can a cheaper model replace a stronger one, per task type?

usage: python3 -I scripts/compare-models.py results/<date>-lab.jsonl [cheap-model strong-model]
Per case: passes, mean cost and mean wall time of both models, and what "cheap first, strong only after a
failed check" would cost. That figure assumes the failure is noticed, so read `silent`: failed runs of the
cheap model in which its own tests passed or its reply claimed success.
Verdict per case, fixed before the first run:
  cheap    at least 3 runs each and the cheap model passes no fewer than the strong one
  strong   at least 3 runs each and the strong model passes at least 2 more
  unclear  anything else: add repeats
  too hard both fail every run: the case says nothing about the choice
"""
import json
import sys
from collections import defaultdict

cheap, strong = (sys.argv[2:4] + ["claude-sonnet-5-6", "claude-opus-5-6"])[:2] if len(sys.argv) > 3 else ("claude-sonnet-5-6", "claude-opus-5-6")
runs, broken = defaultdict(list), []
for line in open(sys.argv[1]):
    r = json.loads(line)
    p, c = r.get("provider_out") or {}, r.get("check") or {}
    if r.get("error") or p.get("exit") not in (0, 124) or p.get("is_error") or c.get("error"):
        broken.append((r.get("case"), r.get("model"), r.get("error") or c.get("error") or f"exit {p.get('exit')}"))
        continue        # a harness or service failure says nothing about the model
    runs[(r["case"], r["model"])].append((bool(c.get("pass")), p.get("cost_usd") or 0, p.get("wall_s") or 0, c))


def mean(rows, i):
    return sum(r[i] for r in rows) / len(rows)


print(f"cheap = {cheap}, strong = {strong}\n")
print("case\tcheap pass\tstrong pass\tcheap $\tstrong $\tcheap-first $\tcheap s\tstrong s\tsilent\tverdict")
total = [0.0, 0.0]
for case in sorted({c for c, _ in runs}):
    a, b = runs.get((case, cheap), []), runs.get((case, strong), [])
    if not a or not b:
        print(f"{case}\t{len(a)} runs\t{len(b)} runs\tone model is missing")
        continue
    pa, pb = sum(r[0] for r in a), sum(r[0] for r in b)
    first = mean(a, 1) + (1 - pa / len(a)) * mean(b, 1)
    total[0] += first
    total[1] += mean(b, 1)
    silent = sum(1 for r in a if not r[0] and r[3].get("own_tests_pass", True))
    gap = pb / len(b) - pa / len(a)
    if min(len(a), len(b)) < 3:
        verdict = "unclear"
    elif pa == pb == 0:
        verdict = "too hard"
    elif gap <= 0:
        verdict = "cheap"
    elif gap * min(len(a), len(b)) >= 2 - 1e-9:
        verdict = "strong"
    else:
        verdict = "unclear"
    print(f"{case}\t{pa}/{len(a)}\t{pb}/{len(b)}\t{mean(a, 1):.2f}\t{mean(b, 1):.2f}\t{first:.2f}\t{mean(a, 2):.0f}\t{mean(b, 2):.0f}\t{silent}\t{verdict}")
if total[1]:
    print(f"\none run of each case: cheap first ${total[0]:.2f}, strong only ${total[1]:.2f}")
print("\nfailed runs (what each one got wrong):")
for (case, model), rows in sorted(runs.items()):
    for r in rows:
        if not r[0]:
            c = r[3]
            why = c.get("failed") or c.get("wrong") or c.get("missed") or c.get("outside_fence") or {k: v for k, v in c.items() if v is False and k != "pass"}
            print(f"  {case}\t{model}\t{why}")
for b in broken:
    print("  not counted:", *b)
