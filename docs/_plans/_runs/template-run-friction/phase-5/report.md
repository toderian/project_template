Status: DONE

- `plugins/agents-core/lib/at.py`: +5 / -0. After the "armed" line, `at run-guard arm` prints one peer line. It prints the first non-OK line from `peer.doctor_findings` when peers are configured but unavailable. It prints `peer checks: not enabled` when none are configured. It prints nothing when peers are configured and available, and arming is never refused.
- `scripts/tests/test-at.sh`: +6 / -0. This file is at the repo root, not under `plugins/agents-core/` as the plan's file table says. Two assertions cover the not-enabled case and the configured-but-unavailable case.
- Scoped test: `bash scripts/tests/test-at.sh` gave 857 passed, 0 failed.
- Done when ("`at run-guard arm` prints one peer line (enabled and unavailable, or not enabled)"): met.
- Size limit (`at.py` at most +8): met.
- No generated files were touched, so no build was needed.

Left for the worker: the full `run-all.sh` for the wave.

Report: docs/_plans/_runs/template-run-friction/phase-5/report.md

## Status: DONE
## Summary: `at run-guard arm` prints one peer line (unavailable, or not enabled)
## Files changed: plugins/agents-core/lib/at.py, scripts/tests/test-at.sh
## Not checked: `run-all.sh` (the worker runs it)