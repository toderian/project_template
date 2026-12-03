# Use bounded context settings on the actual guard

## Status: DONE

The worker verified 59 CLI cases, syntax, forward and reverse application. A 1 MiB valid configuration works. Oversized, symlink, FIFO, directory and malformed settings preserve the fallback. Scoped changes `at.py` and `test-at.sh` have repair SHA-256 `62047fd040cb8d4c5ebacfa2a22777134dd83219ee1e1a369b103e41dd0aa39a`.
