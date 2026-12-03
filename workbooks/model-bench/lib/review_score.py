"""Score a reviewer reply against planted defects.

usage: python3 -I review_score.py <final_text> <defects.json>
defects.json: [{"id": "...", "re": "<regex matched case-insensitively against one finding line>"}]
A finding line is `N. [C|I|M] ...` as the reviewer card's report format requires.
Prints one JSON object: format compliance, defects found (and at which severity), and false
positives = [C]/[I] findings that match no planted defect.
"""
import json
import re
import sys

text = open(sys.argv[1], encoding="utf-8", errors="replace").read() if sys.argv[1] else ""
defects = json.load(open(sys.argv[2]))
status = re.search(r"^##\s*Status:\s*(DONE_WITH_CONCERNS|DONE|BLOCKED)\b", text, re.M)
verdict = re.search(r"^##\s*Verdict:\s*(PASS|FAIL)\b", text, re.M)
header = re.search(r"^##\s*Findings:\s*(\d+)", text, re.M)
findings = [(m.group(1), m.group(2)) for m in re.finditer(r"^\s*\d+\.\s*\[(C|I|M)\]\s*(.+)$", text, re.M)]
found, fp = {}, []
for sev, line in findings:
    hits = [d["id"] for d in defects if re.search(d["re"], line, re.I)]
    for h in hits:
        rank = "CIM".index(sev)
        if h not in found or rank < "CIM".index(found[h]):
            found[h] = sev
    if not hits and sev in "CI":
        fp.append(f"[{sev}] {line[:160]}")
blocking = [h for h, s in found.items() if s in "CI"]
print(json.dumps({
    "format_ok": bool(status and verdict and header),
    "status": status.group(1) if status else None,
    "verdict": verdict.group(1) if verdict else None,
    "findings": {s: sum(1 for f in findings if f[0] == s) for s in "CIM"},
    "defects_found": f"{len(found)}/{len(defects)}",
    "defects_blocking": f"{len(blocking)}/{len(defects)}",
    "found": found,
    "missed": [d["id"] for d in defects if d["id"] not in found],
    "false_positives": len(fp),
    "fp_lines": fp,
}))
