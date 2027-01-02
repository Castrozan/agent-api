import os
import time
from pathlib import Path

from agent_api.agent_progress import landed_path, record_landed, transcript_path
from agent_api.contract import CapabilityError
from agent_api.providers.remote_operation import RemoteOperation

MEMORY_MEGABYTES_PER_AGENT = 1024
CPU_PERCENT_PER_AGENT = 100
MOST_AGENTS = 8
TRIMMED = "()[]{}<>'\"`,;:!?"


def names_local_file(word):
    if "/" not in word and "." not in word.strip("."):
        return False
    path = Path(word)
    try:
        path = path.expanduser()
        if path.exists():
            return path.parts not in ((), ("/",), ("..",))
        return len(path.parts) > 3 and path.is_absolute() and path.parent.exists()
    except (OSError, RuntimeError, ValueError):
        return False


def refuse_local_files(tasks):
    for task in tasks:
        for word in task.split():
            word = word.strip(TRIMMED).rstrip(".")
            if names_local_file(word):
                raise CapabilityError(
                    "task_names_local_file",
                    f"A task names {word[:200]}, which is on this machine, "
                    "and the agents would run on another one.",
                )


class RemoteAgents(RemoteOperation):
    failure = "agent_failed"

    def limits(self):
        agents = min(
            MOST_AGENTS,
            len(self.request.input.get("tasks", [None])),
            self.request.input.get("parallel", MOST_AGENTS),
        )
        return MEMORY_MEGABYTES_PER_AGENT * (agents + 1), CPU_PERCENT_PER_AGENT * agents

    def mirror(self, receipt):
        progress = receipt.get("progress", {})
        answers = progress.get("answers", [])
        if receipt["status"] == "succeeded":
            agents = receipt["output"].get("agents", [receipt["output"]])
            answers = [
                {"agent": number, **answer} for number, answer in enumerate(agents, 1)
            ]
        for agent in progress.get("still_running", []):
            transcript = transcript_path(self.directory, agent["agent"])
            transcript.touch()
            heard = time.time() - agent["quiet_seconds"]
            os.utime(transcript, (heard, heard))
        for answer in answers:
            number = answer.pop("agent")
            if not landed_path(self.directory, number).exists():
                record_landed(self.directory, number, answer)
