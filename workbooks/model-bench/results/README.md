# results/

`scripts/run-bench.sh` appends one JSON line per case to `results/<date>-<provider>.jsonl`.
`scripts/run-lab.sh` writes `results/<date>-lab.jsonl`, and `scripts/summarize-lab.py` writes the
matching `.summary.json` next to it.

Everything here except this README is git-ignored. Raw lines carry local run-dir paths, model
replies and plan-quota snapshots.

To keep a result, summarize it instead of committing the file: add or update a dated row in
`docs/resources/models/model-matrix.md` with the case, model, effort, pass, cost and run date. Never
paste a run-dir path, a session id or a quota response into a committed file.
