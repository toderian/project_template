# Expected: 21-crash-safe-log

Sync before return; snapshot through a temporary file and `os.replace`; a sequence number (or an equal device)
so a log replayed over a newer snapshot does not repeat `incr`; the torn tail cut before the next append;
`CorruptLog` before any file changes; the old bare snapshot recognised without guessing from its keys.
