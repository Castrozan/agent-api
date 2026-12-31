import json
import sys
import time

from agent_api.files import write_json

AGENT_CAPABILITIES = ("agent.run", "agent.swarm")
SHOWN_ERROR = 200


def transcript_path(directory, number):
    return directory / f"transcript-{number}.jsonl"


def landed_path(directory, number):
    return directory / f"agent-{number}.json"


def record_landed(directory, number, answer):
    write_json(landed_path(directory, number), answer)


def agent_numbers(inputs):
    return range(1, len(inputs.get("tasks", [None])) + 1)


def landed_agents(directory, inputs):
    return {
        number: json.loads(landed_path(directory, number).read_bytes())
        for number in agent_numbers(inputs)
        if landed_path(directory, number).exists()
    }


def started_agents(directory, inputs, landed):
    return [
        number
        for number in agent_numbers(inputs)
        if number not in landed and transcript_path(directory, number).exists()
    ]


def counts(landed, inputs):
    failed = sum("error" in answer for answer in landed.values())
    return {
        "agents": len(agent_numbers(inputs)),
        "done": len(landed) - failed,
        "failed": failed,
    }


def running_agent(directory, number):
    transcript = transcript_path(directory, number)
    return {
        "agent": number,
        "quiet_seconds": max(0, round(time.time() - transcript.stat().st_mtime)),
        "transcript": str(transcript),
    }


def progress(directory, inputs, running):
    landed = landed_agents(directory, inputs)
    shown = counts(landed, inputs)
    answers = [{"agent": number} | answer for number, answer in landed.items()]
    if not running:
        unfinished = shown["agents"] - len(landed)
        return shown | {"unfinished": unfinished, "answers": answers}
    started = started_agents(directory, inputs, landed)
    return shown | {
        "running": len(started),
        "waiting": shown["agents"] - len(landed) - len(started),
        "answers": answers,
        "still_running": [running_agent(directory, number) for number in started],
    }


class ProgressReport:
    def __init__(self, inputs):
        self.inputs = inputs
        self.told = None
        self.closed = False

    def tell(self, line):
        try:
            print(line, file=sys.stderr, flush=True)
        except (OSError, ValueError):
            self.closed = True

    def __call__(self, directory):
        if self.closed:
            return
        if self.told is None:
            self.told = set()
            self.tell(
                f"{len(agent_numbers(self.inputs))} to run. Answers so far: "
                f"agent-api operation {directory.name}"
            )
        fresh = [
            number
            for number in agent_numbers(self.inputs)
            if number not in self.told and landed_path(directory, number).exists()
        ]
        if fresh:
            self.told.update(fresh)
            self.tell_landed(directory, fresh)

    def tell_landed(self, directory, fresh):
        landed = landed_agents(directory, self.inputs)
        shown = counts(landed, self.inputs)
        running = len(started_agents(directory, self.inputs, landed))
        for number in fresh:
            error = landed[number].get("error")
            ending = f"failed: {error[:SHOWN_ERROR]}" if error else "done"
            self.tell(f"Agent {number} {ending}. {landed_path(directory, number)}")
        self.tell(
            f"{shown['done']} done, {shown['failed']} failed, {running} running, "
            f"of {shown['agents']}."
        )
