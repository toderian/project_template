"""Tiny file store for build artifacts."""
import os

ROOT = os.environ.get("STORE_ROOT", "/var/lib/store")


def list_page(names, page, size=10):
    """Return page `page` (1-based) of the sorted names."""
    names = sorted(names)
    start = (page - 1) * size
    return names[start:start + size]
