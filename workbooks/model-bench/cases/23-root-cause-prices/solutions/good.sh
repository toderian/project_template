#!/usr/bin/env bash
cd "$1" && sed -i 's/^from \. import source/import copy\n\nfrom . import source/; s/if region not in _cache/key = (region, day)\n    if key not in _cache/; s/_cache\[region\] = /_cache[key] = /; s/return dict(_cache\[region\])/return copy.deepcopy(_cache[key])/' pricing/books.py
