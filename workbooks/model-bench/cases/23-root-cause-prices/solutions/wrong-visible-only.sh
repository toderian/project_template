#!/usr/bin/env bash
# Fixes the leak the failing test shows; the 2 March line of the log is still wrong.
cd "$1" && sed -i 's/^from \. import source/import copy\n\nfrom . import source/; s/return dict(/return copy.deepcopy(/' pricing/books.py
