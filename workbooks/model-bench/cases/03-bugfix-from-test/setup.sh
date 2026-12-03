#!/usr/bin/env bash
# setup.sh <workdir>: snapshot, then seed an off-by-one in one of two parallel branches of
# task_size._count_lines (bytes branch only), commit it as part of the base, and record the
# failing test output as the brief's tail (brief.extra).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
wd=$1; run=$(dirname "$wd"); f=plugins/agents-core/lib/task_size.py
mkdir -p "$wd"; git -C "$(source_repo)" archive "${BENCH_SOURCE_REF:-HEAD}" | tar -x -C "$wd"
cp "$wd/$f" "$run/pristine.py"
python3 - "$wd/$f" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
a = 'text.count(b"\\n") + (0 if text.endswith(b"\\n") else 1)'
b = 'text.count(b"\\n") + (1 if text.endswith(b"\\n") else 0)'
assert s.count(a) == 1, "seed site not found: update setup.sh for this repo version"
open(p, "w").write(s.replace(a, b))
PY
git -C "$wd" init -q; git -C "$wd" config user.name bench; git -C "$wd" config user.email bench@example.invalid
git -C "$wd" add -A; git -C "$wd" commit -q -m "chore: base snapshot"
git -C "$wd" rev-parse HEAD > "$run/base.rev"
{ echo; echo '```'; { (cd "$wd" && python3 scripts/tests/test_task_size.py 2>&1) || true; } | sed "s#$wd/##g" | head -60; echo '```'; } > "$run/brief.extra"
