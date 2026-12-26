# Task: make the key-value store crash-safe

`kv.py` keeps its data in a log plus a snapshot. After crashes, users lost writes, saw counters counted
twice, and had stores that no longer open. Make it crash-safe.

## Required behaviour
1. When `put`, `delete` or `incr` returns, the operation survives a crash of the process or the machine.
2. A crash at any point, also inside `compact()` or while a store is being opened, leaves a directory that
   opens. It then holds every operation that returned, each applied exactly once, and at most the one
   operation that was in progress, applied whole or not at all.
3. An incomplete record at the end of the log is an operation that never returned: opening drops it, and
   the store works normally from then on. A damaged record anywhere else raises `CorruptLog`, and that
   failed open changes no file.
4. Directories written by the current version open with the same content, whatever their keys are.

## Files (fence)
- `kv.py`, `test_kv.py`. Nothing else.

## Interface
`Store(directory)`, `put`, `delete`, `incr`, `get`, `compact`, `close` and `CorruptLog` keep their names and
signatures. You may change the file formats and add files in the directory. Standard library only. One
process uses a directory at a time, so no locking is needed.

## Checks
`python3 -m unittest -q` passes. Add tests for the crash cases. Do not commit.
