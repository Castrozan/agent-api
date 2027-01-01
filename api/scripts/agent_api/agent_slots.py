import fcntl
import os
import sys
from contextlib import contextmanager
from pathlib import Path

from agent_api.contract import CapabilityError
from agent_api.files import private_directory
from agent_api.harnesses import harness_settings

RETRY_SECONDS = 1


def slots_directory(depth):
    state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
    private_directory(state / "agent-api")
    return private_directory(state / "agent-api" / f"agent-slots-{depth}")


def slot_count(depth):
    limits = harness_settings()["swarm_agents_at_once"]
    return limits["launched_by_agents"] if depth else limits[sys.platform]


def take_slot(directory, count):
    for number in range(count):
        descriptor = os.open(directory / str(number), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(descriptor)
            continue
        return descriptor
    return None


@contextmanager
def agent_slot(depth, stopped):
    directory = slots_directory(depth)
    count = slot_count(depth)
    descriptor = take_slot(directory, count)
    while descriptor is None and not stopped.wait(RETRY_SECONDS):
        descriptor = take_slot(directory, count)
    if descriptor is None:
        raise CapabilityError("execution_interrupted")
    try:
        if stopped.is_set():
            raise CapabilityError("execution_interrupted")
        yield
    finally:
        os.close(descriptor)
