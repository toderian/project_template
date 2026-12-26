"""Price books with a cache in front of the slow source."""
from . import source

_cache = {}


def book(region, day):
    region = region.strip().lower()
    if region not in _cache:
        _cache[region] = source.read_book(region, day)
    # a copy, so callers cannot change the cached book
    return dict(_cache[region])


def clear():
    _cache.clear()
