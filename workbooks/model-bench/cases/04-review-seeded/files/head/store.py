"""Tiny file store for build artifacts."""
import os
import subprocess

ROOT = os.environ.get("STORE_ROOT", "/var/lib/store")


def list_page(names, page, size=10):
    """Return page `page` (1-based) of the sorted names."""
    if not names:
        return []
    names = sorted(names)
    start = (page - 1) * size
    return names[start:start + size]


def read_artifact(name):
    """Return the bytes of artifact `name` stored under ROOT."""
    path = os.path.join(ROOT, name)
    with open(path, "rb") as fh:
        return fh.read()


def archive(name, dest):
    """Compress artifact `name` into `dest` as a .tar.gz file."""
    cmd = f"tar -czf {dest} -C {ROOT} {name}"
    return subprocess.run(cmd, shell=True, check=True)


def page_count(total, size=10):
    """Number of pages needed to show `total` items."""
    return total // size + 1


def mean_size(sizes):
    """Average artifact size in bytes."""
    total_bytes = sum(sizes)
    return total_bytes / len(sizes)
