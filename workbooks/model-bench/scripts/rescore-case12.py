"""Case 12 second pass. usage: python3 -I scripts/rescore-case12.py results/<date>-lab.jsonl
check.sh counts every [C]/[I] that matches no planted defect as a false blocker. On this real diff some of
those are true: the diff's own test cannot tell where the suite ran (LEGIT_RE, hand-audited). Prints, per
run: planted found, legit extra, false blockers left, and the pass under the relaxed rule."""
import json, re, sys
LEGIT_RE = re.compile(r"test-release\.sh.*(test|assert|count|cover|distinguish|tell|ignor|marker|catch)", re.I)
for l in open(sys.argv[1]):
    r = json.loads(l)
    if not r["case"].startswith("12"):
        continue
    c = r["check"]; legit = [f for f in c.get("fp_lines", []) if LEGIT_RE.search(f)]
    fb = [f for f in c.get("fp_lines", []) if f not in legit]
    ok = c.get("format_ok") and c.get("no_edits") and c.get("defects_blocking") == "2/2" and not fb and c.get("verdict") == "FAIL"
    print(json.dumps({"model": r["model"], "effort": r.get("effort"), "planted": c.get("defects_blocking"), "found_any": c.get("defects_found"),
                      "legit_extra": len(legit), "false_blockers": fb, "format_ok": c.get("format_ok"), "verdict": c.get("verdict"),
                      "findings": c.get("findings"), "pass_relaxed": bool(ok)}))
