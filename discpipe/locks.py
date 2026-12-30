"""Locks that give a shared resource to one process at a time.

The resources are the drive, the CPU, the library link, the agent and the drainer
session. The lock files are in ~/.disc-pipeline/locks, the same for each queue.
A stage that cannot get its lock exits, and the drainer tries again later.

The process that holds a lock writes the disc and the step in the lock file,
for disc-status. macOS releases the lock when the process ends for any reason,
so a step that crashed never looks active.
"""

import fcntl
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

DRIVE = "drive"
CPU = "cpu"
NET = "net"
AGENT = "agent"
SESSION = "session"


class Busy(RuntimeError):
    pass


LOCK_DIR = Path.home() / ".disc-pipeline" / "locks"

_held = {}


def _path(name):
    LOCK_DIR.mkdir(parents=True, exist_ok=True)
    return LOCK_DIR / f"{name}.lock"


@contextmanager
def hold(name, blocking=False):
    fd = os.open(_path(name), os.O_RDWR | os.O_CREAT, 0o644)
    flags = fcntl.LOCK_EX if blocking else fcntl.LOCK_EX | fcntl.LOCK_NB
    try:
        try:
            fcntl.flock(fd, flags)
        except OSError as exc:
            raise Busy(f"another process holds the {name} lock") from exc
        _held[name] = (fd, {})
        _write(name, {"pid": os.getpid(), "since": time.time()})
        try:
            yield
        finally:
            del _held[name]
            os.ftruncate(fd, 0)
    finally:
        os.close(fd)


def _write(name, record):
    """One write puts the new line in place, so a reader never gets part of it."""
    fd, _ = _held[name]
    line = json.dumps(record).encode() + b"\n"
    os.pwrite(fd, line, 0)
    os.ftruncate(fd, len(line))
    _held[name] = (fd, record)


def report(name, slug, step, percent=None):
    """Record the active step of a disc in a lock that this process holds."""
    if name not in _held:
        return
    record = _held[name][1]
    new = {**record, "slug": slug, "step": step, "percent": percent}
    if new != record:
        _write(name, new)


def holder(name):
    """Give the record of the process that holds a lock, or None.

    The lock is tested only when the file has a record. A test of a free lock
    can make a stage that starts at that moment step aside.
    """
    try:
        line = _path(name).read_bytes().split(b"\n")[0]
    except OSError:
        return None
    if not line or is_free(name):
        return None
    try:
        record = json.loads(line)
    except ValueError:
        return {}
    return record if isinstance(record, dict) else {}


def active_steps():
    """Give the record of each disc that has a step in progress, by slug."""
    records = (holder(name) for name in (DRIVE, CPU, NET, AGENT))
    return {r["slug"]: r for r in records if r and r.get("slug")}


def is_free(name):
    try:
        with hold(name):
            return True
    except Busy:
        return False
