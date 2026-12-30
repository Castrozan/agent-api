import json
import shutil
import subprocess
from fnmatch import fnmatch
from functools import cache
from pathlib import Path

from agent_api.configuration import shipped
from agent_api.contract import CapabilityError
from agent_api.suggestions import closest

LISTING_SECONDS = 60


@cache
def harness_settings():
    return shipped("harnesses.json")


def installed_harnesses():
    return {
        name: harness
        for name, harness in harness_settings()["harnesses"].items()
        if shutil.which(harness["start"][0])
    }


def file_models(path):
    try:
        entries = json.loads(Path(path).expanduser().read_text())["models"]
    except (OSError, ValueError, KeyError):
        return []
    return [entry["slug"] for entry in entries]


def command_models(command):
    try:
        listing = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=LISTING_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return []
    return [line.strip() for line in listing.stdout.splitlines() if "/" in line]


@cache
def harness_models(name):
    source = harness_settings()["harnesses"][name]["models"]
    if "names" in source:
        return source["names"]
    if "file" in source:
        return file_models(source["file"])
    return command_models(source["command"])


def matching_model(name, wanted):
    models = harness_models(name)
    if wanted in models:
        return wanted
    for model in models:
        if model.split("/")[-1] == wanted or fnmatch(wanted, model):
            return model if "*" not in model else wanted
    return None


def chosen_harnesses(harness):
    installed = installed_harnesses()
    if harness is None:
        return list(installed)
    if harness not in installed:
        raise CapabilityError(
            "harness_unavailable",
            f"{harness} is not a harness on this machine. "
            f"It has: {', '.join(installed) or 'none'}.",
        )
    return [harness]


def resolve(model, harness=None):
    names = chosen_harnesses(harness)
    for name in names:
        found = matching_model(name, model)
        if found:
            return name, found
    known = {
        offered.split("/")[-1]: offered
        for name in names
        for offered in harness_models(name)
    }
    near = closest(model.split("/")[-1], known)
    place = harness or "any harness here"
    message = f"No model called {model} runs in {place}."
    raise CapabilityError(
        "unknown_model",
        f"{message} The nearest is {known[near]}." if near else message,
    )


def reason_needed(harness, model, effort):
    if not harness_settings()["harnesses"][harness].get("reason_needed"):
        return False
    dear = harness_settings()["reason_needed"]
    return effort in dear["efforts"] or any(
        fnmatch(model, pattern) for pattern in dear["models"]
    )


def filled(words, values):
    return [word.format(**values) for word in words]


def launch_command(name, model, effort, task, session=None):
    harness = harness_settings()["harnesses"][name]
    values = {"model": model, "effort": effort, "session": session}
    command = filled(harness["start"], values)
    if session:
        command += filled(harness["continue"], values)
    command += harness.get("last", [])
    if harness["task"] == "argument":
        return [*command, "--", task], None
    return command, task


def interrupt_command(name, session):
    command = harness_settings()["harnesses"][name].get("interrupt")
    return filled(command, {"session": session}) if command and session else None
