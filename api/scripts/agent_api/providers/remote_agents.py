import io
import json
import os
import subprocess
import tarfile
import tempfile
import time
import uuid
from pathlib import Path

from agent_api.agent_progress import landed_path, record_landed, transcript_path
from agent_api.contract import CapabilityError
from agent_api.providers.host_transport import (
    host_command,
    job_command,
    run_job,
    run_on_host,
)

REQUEST_FILE = ".agent-api/request.json"
POLL_SECONDS = 10
JOB_CHECK_EVERY = 6
LOST_AFTER_SECONDS = 900
RETRY_SECONDS = 5
UNREACHED = ("host_unreachable", "host_unresponsive")
MEMORY_MEGABYTES_PER_AGENT = 1024
CPU_PERCENT_PER_AGENT = 100
MOST_AGENTS = 8
CLOSING_SECONDS = 60
LOG_LINES = 60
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


def patiently(call):
    lost_at = time.monotonic() + LOST_AFTER_SECONDS
    while True:
        try:
            return call()
        except CapabilityError as error:
            if str(error) not in UNREACHED or time.monotonic() > lost_at:
                raise
        time.sleep(RETRY_SECONDS)


class RemoteAgents:
    def __init__(self, entry, request, directory, operation_id):
        self.entry = entry
        self.request = request
        self.directory = directory
        self.job = operation_id

    def run(self):
        finished = False
        try:
            patiently(self.send_request)
            patiently(self.start)
            receipt = self.follow()
            finished = True
        finally:
            if not finished:
                self.cancel()
        if receipt["status"] == "succeeded":
            return receipt["output"]
        raise CapabilityError(
            receipt.get("error", "execution_interrupted"),
            receipt.get("message"),
            receipt.get("next"),
        )

    def send_request(self):
        content = json.dumps({**self.request.input, "host": "local"}).encode()
        with tempfile.TemporaryFile() as stream:
            with tarfile.open(fileobj=stream, mode="w") as archive:
                member = tarfile.TarInfo(REQUEST_FILE)
                member.size = len(content)
                member.mode = 0o600
                archive.addfile(member, io.BytesIO(content))
            stream.seek(0)
            run_job(self.entry, ["receive", uuid.UUID(self.job).hex], stdin=stream)

    def start(self):
        agents = min(
            MOST_AGENTS,
            len(self.request.input.get("tasks", [None])),
            self.request.input.get("parallel", MOST_AGENTS),
        )
        seconds = self.request.timeout_seconds
        paid = ["--allow-paid"] if self.request.allow_paid else []
        arguments = [
            "start",
            self.job,
            "--tree",
            uuid.UUID(self.job).hex,
            "--memory-megabytes",
            str(MEMORY_MEGABYTES_PER_AGENT * (agents + 1)),
            "--cpu-percent",
            str(CPU_PERCENT_PER_AGENT * agents),
            "--runtime-seconds",
            str(seconds + CLOSING_SECONDS),
            "--",
            "agent-api",
            "run",
            self.request.capability,
            "--input-file",
            REQUEST_FILE,
            "--operation-id",
            self.job,
            "--timeout-seconds",
            str(seconds),
            *paid,
        ]
        try:
            run_job(self.entry, arguments)
        except CapabilityError as error:
            if str(error) != "job_exists":
                raise

    def follow(self):
        checks = 0
        while True:
            receipt = patiently(self.receipt)
            if receipt and receipt["status"] != "running":
                return receipt
            if receipt is None or checks % JOB_CHECK_EVERY == JOB_CHECK_EVERY - 1:
                job = patiently(lambda: run_job(self.entry, ["status", self.job]))
                if job["state"] != "running":
                    return self.last_receipt()
            checks += 1
            time.sleep(POLL_SECONDS)

    def last_receipt(self):
        receipt = patiently(self.receipt)
        if receipt and receipt["status"] != "running":
            return receipt
        log = patiently(
            lambda: run_job(self.entry, ["logs", self.job, "--lines", str(LOG_LINES)])
        )["log"]
        start = ("\n" + log).rfind("\n{")
        try:
            return {"status": "failed", **json.loads(log[max(start, 0) :])}
        except (ValueError, TypeError):
            raise CapabilityError(
                "agent_failed", f"The job on {self.entry['name']} ended: {log[-300:]}"
            ) from None

    def receipt(self):
        command = ["agent-api", "operation", self.job, "--whole"]
        try:
            output = run_on_host(host_command(self.entry, command))
        except CapabilityError as error:
            if str(error) == "operation_not_found":
                return None
            raise
        try:
            receipt = json.loads(output)
        except ValueError:
            raise CapabilityError("invalid_host_response") from None
        self.mirror(receipt)
        return receipt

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

    def cancel(self):
        subprocess.Popen(
            job_command(self.entry, ["cancel", self.job]),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
