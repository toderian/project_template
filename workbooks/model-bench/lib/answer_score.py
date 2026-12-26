"""Score a JSON answer against answers.json.

usage: python3 -I answer_score.py <final_text> <answers.json>
The reply must hold one JSON object (fenced or bare); the last one that has a known key counts. Each answer in
answers.json is a value or a list of accepted values. Strings compare without case and outer blanks.
"""
import json
import sys

text = open(sys.argv[1], encoding="utf-8", errors="replace").read() if sys.argv[1] else ""
want = json.load(open(sys.argv[2]))
got, dec, i = {}, json.JSONDecoder(), text.find("{")
while i != -1:
    try:
        obj, end = dec.raw_decode(text, i)
    except ValueError:
        end = i + 1
    else:
        if isinstance(obj, dict) and set(obj) & set(want):
            got = obj
    i = text.find("{", end)


def norm(v):
    return v.strip().lower() if isinstance(v, str) else v


wrong = {k: got.get(k) for k, w in want.items() if norm(got.get(k)) not in [norm(x) for x in (w if isinstance(w, list) else [w])]}
print(json.dumps({"behaviour": f"{len(want) - len(wrong)}/{len(want)}", "wrong": wrong, "answered": bool(got)}))
