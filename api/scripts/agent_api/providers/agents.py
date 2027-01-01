import os
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agent_api.agent_events import outcome, total_usage
from agent_api.agent_progress import record_landed, transcript_path
from agent_api.agent_slots import agent_slot
from agent_api.contract import CapabilityError
from agent_api.harnesses import (
    checked_effort,
    chosen_harnesses,
    harness_models,
    harness_settings,
    interrupt_command,
    launch_command,
    reason_needed,
    resolve,
)
from agent_api.inventory import LOCAL_HOST, host
from agent_api.providers.remote_agents import RemoteAgents, refuse_local_files

DEPTH_VARIABLE = "AGENT_API_AGENT_DEPTH"


def depth():
    return int(os.environ.get(DEPTH_VARIABLE, "0"))


def agent_environment():
    marks = harness_settings()["caller_marks"]
    kept = {name: value for name, value in os.environ.items() if name not in marks}
    return kept | {DEPTH_VARIABLE: str(depth() + 1)}


def remote_host(inputs):
    entry = host(inputs.get("host", LOCAL_HOST))
    return None if entry["transport"] == "local" else entry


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


def launch(task, choice, inputs, directory, number):
    transcript = transcript_path(directory, number)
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
                env=agent_environment(),
                check=False,
            )
    finally:
        seen = outcome(harness, transcript.read_text(errors="replace"))
        if process is None or process.returncode:
            interrupt(harness, seen["session"])
    error = seen.pop("error") or failure_text(process, log)
    if not error and not seen["answer"]:
        error = "It ended without an answer."
    answer = seen | ({"error": error} if error else {})
    record_landed(directory, number, answer)
    return answer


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
        if remote_host(inputs):
            if directory:
                raise CapabilityError("directory_is_local")
            refuse_local_files(inputs.get("tasks") or [inputs["task"]])
            return
        harness, model = resolve(inputs["model"], inputs.get("harness"))
        checked_effort(harness, model, inputs["effort"])
        if reason_needed(harness, model, inputs["effort"]) and not inputs.get("reason"):
            raise CapabilityError("reason_required")

    def execute(self, request, directory, operation_id):
        if request.capability == "agent.models":
            return self.models(request.input)
        entry = remote_host(request.input)
        if entry:
            return RemoteAgents(entry, request, directory, operation_id).run()
        choice = resolve(request.input["model"], request.input.get("harness"))
        chosen = {"harness": choice[0], "model": choice[1]}
        if request.capability == "agent.run":
            result = launch(request.input["task"], choice, request.input, directory, 1)
            if "error" in result:
                raise CapabilityError("agent_failed", result["error"])
            return chosen | result
        return chosen | self.swarm(request.input, choice, directory)

    def models(self, inputs):
        words = inputs.get("search", "").lower().split()
        found = {}
        unavailable = {}
        for name in chosen_harnesses(None):
            try:
                offered = harness_models(name)
            except CapabilityError as error:
                unavailable[name] = error.message
                continue
            found[name] = {
                model: ", ".join(efforts)
                for model, efforts in offered.items()
                if all(word in model.lower() for word in words)
            }
        listed = {name: models for name, models in found.items() if models}
        return listed | ({"unavailable": unavailable} if unavailable else {})

    def swarm(self, inputs, choice, directory):
        stopped = threading.Event()

        def work(numbered):
            number, task = numbered
            with agent_slot(depth(), stopped):
                answer = launch(task, choice, inputs, directory, number)
            return {"task": task} | answer

        pool = ThreadPoolExecutor(inputs.get("parallel", 8))
        try:
            agents = list(pool.map(work, enumerate(inputs["tasks"], 1)))
        finally:
            stopped.set()
            pool.shutdown(cancel_futures=True)
        failed = sum("error" in agent for agent in agents)
        if failed == len(agents):
            raise CapabilityError("agent_failed", agents[0]["error"])
        return {"failed": failed, **total_usage(agents), "agents": agents}
