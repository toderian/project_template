"""JSON file store. The file is replaced on every save, so a reader never sees half a file."""
import json
import os


def load(path):
    try:
        with open(path) as fh:
            text = fh.read()
    except FileNotFoundError:
        text = ""
    return json.loads(text) if text else {"next_id": 1, "jobs": []}


def save(path, state):
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(state, fh)
    os.replace(tmp, path)
