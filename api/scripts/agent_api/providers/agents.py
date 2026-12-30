import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agent_api.agent_events import outcome
from agent_api.contract import CapabilityError
from agent_api.harnesses import (
    chosen_harnesses,
    harness_models,
    harness_settings,
    interrupt_command,
    launch_command,
    reason_needed,
    resolve,
)

DEPTH_VARIABLE = "AGENT_API_AGENT_DEPTH"


def depth():
    return int(os.environ.get(DEPTH_VARIABLE, "0"))


def failure_text(process, log):
    if process.returncode == 0:
        return None
    lines = [line.strip() for line in log.read_text(errors="replace").splitlines()]
    said = next((line for line in reversed(lines) if line), "")
    return f"It exited with status {process.returncode}. {said[-300:]}".strip()


def interrupt(harness, session):
    command = interrupt_command(harness, session)
    if command:
        subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )


def launch(task, choice, inputs, transcript):
    harness, model = choice
    command, typed = launch_command(
        harness, model, inputs["effort"], task, inputs.get("session")
    )
    log = transcript.with_suffix(".log")
    process = None
    try:
        with transcript.open("wb") as stream, log.open("wb") as errors:
            process = subprocess.run(
                command,
                input=(typed or "").encode(),
                stdout=stream,
                stderr=errors,
                cwd=inputs.get("directory"),
                env={**os.environ, DEPTH_VARIABLE: str(depth() + 1)},
                check=False,
            )
    finally:
        seen = outcome(harness, transcript.read_text(errors="replace"))
        if process is None or process.returncode:
            interrupt(harness, seen["session"])
    error = seen.pop("error") or failure_text(process, log)
    if not error and not seen["answer"]:
        error = "It ended without an answer."
    return seen | ({"error": error} if error else {})


class AgentProvider:
    def preflight(self, request):
        inputs = request.input
        if request.capability == "agent.models":
            return
        if depth() >= harness_settings()["deepest"]:
            raise CapabilityError("agents_too_deep")
        directory = inputs.get("directory")
        if directory and not Path(directory).is_dir():
            raise CapabilityError("directory_unavailable")
        harness, model = resolve(inputs["model"], inputs.get("harness"))
        if reason_needed(harness, model, inputs["effort"]) and not inputs.get("reason"):
            raise CapabilityError("reason_required")

    def execute(self, request, directory, operation_id):
        if request.capability == "agent.models":
            return self.models(request.input)
        choice = resolve(request.input["model"], request.input.get("harness"))
        chosen = {"harness": choice[0], "model": choice[1]}
        if request.capability == "agent.run":
            result = launch(
                request.input["task"], choice, request.input, directory / "transcript-1.jsonl"
            )
            if "error" in result:
                raise CapabilityError("agent_failed", result["error"])
            return chosen | result
        return chosen | self.swarm(request.input, choice, directory)

    def models(self, inputs):
        words = inputs.get("search", "").lower().split()
        found = {
            name: [
                model
                for model in harness_models(name)
                if all(word in model.lower() for word in words)
            ]
            for name in chosen_harnesses(None)
        }
        return {name: models for name, models in found.items() if models}

    def swarm(self, inputs, choice, directory):
        def work(numbered):
            number, task = numbered
            path = directory / f"transcript-{number}.jsonl"
            return {"task": task} | launch(task, choice, inputs, path)

        pool = ThreadPoolExecutor(inputs.get("parallel", 8))
        try:
            agents = list(pool.map(work, enumerate(inputs["tasks"], 1)))
        finally:
            pool.shutdown(cancel_futures=True)
        failed = sum("error" in agent for agent in agents)
        if failed == len(agents):
            raise CapabilityError("agent_failed", agents[0]["error"])
        return {"failed": failed, "agents": agents}
