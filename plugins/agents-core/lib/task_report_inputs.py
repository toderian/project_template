"""Read task report inputs without following links in run directories."""
import json
import os
import re
import stat
from contextlib import contextmanager, ExitStack


@contextmanager
def directory(path):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    path = path.absolute()
    with ExitStack() as stack:
        fd = os.open(path.anchor, flags)
        stack.callback(os.close, fd)
        for part in path.parts[1:]:
            fd = os.open(part, flags, dir_fd=fd)
            stack.callback(os.close, fd)
        yield fd


def read_text(parent, name):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=parent), encoding="utf-8") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError(f"{name} must be a regular file")
        return stream.read()


def task_state(path, taskid):
    from task_run import State
    try:
        with directory(path.parent) as parent:
            text = read_text(parent, path.name)
    except FileNotFoundError:
        return None
    state = State(path, text=text)
    if state.front.get("task") != taskid:
        raise ValueError(f"{taskid}: run state names a different task")
    return state


def activity_inputs(run):
    with directory(run) as parent:
        with os.scandir(parent) as entries:
            stages = sorted(entry.name for entry in entries if entry.is_dir(follow_symlinks=False)
                            or re.fullmatch(r"phase-[0-9]+|final", entry.name))
    for stage in stages:
        path = run / stage
        with directory(path) as parent:
            if stage.startswith("phase-"):
                for name in sorted(os.listdir(parent)):
                    if name.startswith("disposition-") and name.endswith(".json"):
                        yield "disposition", stage, name, json.loads(read_text(parent, name))
            try:
                receipts = os.open("dispatches", os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY, dir_fd=parent)
            except FileNotFoundError:
                continue
            try:
                for name in sorted(os.listdir(receipts)):
                    if name.endswith(".json"):
                        yield "dispatch", stage, name, json.loads(read_text(receipts, name))
            finally:
                os.close(receipts)
