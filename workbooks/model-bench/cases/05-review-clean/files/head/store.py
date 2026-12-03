"""Tiny file store for build artifacts."""
import os

ROOT = os.environ.get("STORE_ROOT", "/var/lib/store")


def list_page(names, page, size=10):
    """Return page `page` (1-based) of the sorted names."""
    names = sorted(names)
    start = (page - 1) * size
    return names[start:start + size]


def page_count(total, size=10):
    """Number of pages of `size` needed to show `total` items."""
    if total < 0 or size < 1:
        raise ValueError(f"need total >= 0 and size >= 1, got total={total}, size={size}")
    return -(-total // size)
