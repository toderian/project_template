"""Summarise a lab results file. usage: python3 -I scripts/summarize-lab.py results/<date>-lab.jsonl
Cost: Claude from the CLI's total_cost_usd; others are ESTIMATES from list prices (USD per 1M tokens):
uncached input, cached input, output (+ reasoning for GLM, whose output excludes it)."""
import json, sys, collections
PRICE = {  # in, cached, out  -- estimates; see docs/resources/models/model-matrix.md
    "gpt-6.2-sol": (2.0, 0.10, 10.0), "gpt-6.1-terra": (1.0, 0.05, 5.0), "gpt-6.2-astra": (8.0, 0.40, 40.0),
    "zai-coding-plan/glm-5.3": (1.40, 0.26, 4.40), "zai-coding-plan/glm-5.4": (1.40, 0.26, 4.40)}
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
# harness failures (binary missing during a CLI self-update: exit 127 in 0 s) are not model results
rows = [r for r in rows if not ((r.get("provider_out") or {}).get("exit") == 127 and (r.get("provider_out") or {}).get("wall_s") == 0)]
out = []
for r in rows:
    p, c = r.get("provider_out") or {}, r.get("check") or {}
    m = r["model"]
    if r["provider"] == "claude":
        cost, est = p.get("cost_usd"), False
    else:
        i, ca, o = PRICE.get(m, (0, 0, 0))
        toks_out = (p.get("tokens_out") or 0) + (p.get("tokens_reasoning") or 0 if r["provider"] == "oc-glm" else 0)
        cost, est = ((p.get("tokens_in") or 0) * i + (p.get("tokens_cached") or 0) * ca + toks_out * o) / 1e6, True
    zq = None
    if r.get("quota_before") and r.get("quota_after") and "windows" in r["quota_before"]:
        zq = r["quota_after"]["windows"][0]["used"] - r["quota_before"]["windows"][0]["used"]
    out.append(dict(case=r["case"][:2], model=m.split("/")[-1].replace("claude-", ""), effort=r.get("effort"),
        brief=r.get("brief", "").replace("brief.", "").replace("brief", "spec"), passed=c.get("pass"),
        beh=c.get("behaviour") or c.get("defects_blocking"), fp=c.get("false_positives"), bites=c.get("test_bites"),
        fence=c.get("outside_fence"), commit=c.get("commit_format_ok"), diff=c.get("diffstat"),
        wall=p.get("wall_s"), tin=p.get("tokens_in"), tout=(p.get("tokens_out") or 0) + (p.get("tokens_reasoning") or 0),
        tcache=p.get("tokens_cached"), tools=p.get("tool_calls"), turns=p.get("turns") or p.get("steps"),
        cost=round(cost, 3) if cost is not None else None, est=est, zai_credits=zq, exit=p.get("exit"), run=r["run_dir"]))
json.dump(out, open(sys.argv[1].replace(".jsonl", ".summary.json"), "w"), indent=1)
cols = "case model effort brief passed beh fp bites fence commit wall tin tout tcache tools turns cost est zai_credits".split()
print("\t".join(cols))
for o in sorted(out, key=lambda o: (o["case"], o["brief"], o["model"], o["effort"] or "")):
    print("\t".join(str(o[k]) for k in cols))
agg = collections.defaultdict(lambda: [0, 0, 0.0])
for o in out:
    a = agg[(o["model"], o["effort"])]; a[0] += 1; a[1] += bool(o["passed"]); a[2] += o["cost"] or 0
print("\nmodel\teffort\truns\tpass\tcost\tcost_per_pass")
for (m, e), (n, k, cst) in sorted(agg.items()):
    print(f"{m}\t{e}\t{n}\t{k}\t{cst:.3f}\t{(cst / k) if k else float('nan'):.3f}")
