# Integration review of context guard reads

## Verdict: FAIL

The public doctor bounded its checkout context settings reads, but the armed guard still read the entire file. Settings over 1 MiB could suppress the normal fallback and a FIFO could hold the guard open. Use the same bounded regular-file reader on the actual safe-boundary path. Preserve supported positive window values and existing explicit override semantics. A missing, oversized, malformed, symlinked or nonregular source must yield the existing fallback without exposing content or hanging. Exercise the armed public guard with real disposable files, with no paid calls.

Inspected two-B source tree `ca34fa1ab670c3416e24f70d97fce1c497b43f0e`.
