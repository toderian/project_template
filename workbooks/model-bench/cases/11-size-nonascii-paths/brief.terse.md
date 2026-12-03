`at task size` (plugins/agents-core/lib/task_size.py) gets file names with non-ASCII characters wrong:
a new 130-line `café.py` shows up as a binary file and a modified `ü.py` as `+0 (new)`, so size flags
are missed. Fix it and add a regression test to scripts/tests/test_task_size.py. Don't push.
