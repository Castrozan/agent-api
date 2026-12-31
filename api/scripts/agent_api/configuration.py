import json
import os
import shutil
from functools import cache
from pathlib import Path

from agent_api.contract import CapabilityError

CONFIG_VARIABLE = "AGENT_API_CONFIG"
OWNER_VARIABLE = "AGENT_API_PROVIDERS"
SOURCE_CONFIG = Path(__file__).resolve().parents[2] / "config"
JOB_FIELDS = {"default", "language", "providers"}


def invalid(reason):
    return CapabilityError(
        "invalid_provider_config",
        f"The provider settings are wrong: {reason}.",
        f"Correct the file that {OWNER_VARIABLE} names.",
    )


def config_directory():
    return Path(os.environ.get(CONFIG_VARIABLE) or SOURCE_CONFIG)


def shipped(name):
    return json.loads((config_directory() / name).read_text())


def merged(base, changes):
    if not isinstance(base, dict) or not isinstance(changes, dict):
        return changes
    return {
        **base,
        **{key: merged(base.get(key), value) for key, value in changes.items()},
    }


def owner_jobs():
    path = os.environ.get(OWNER_VARIABLE)
    if not path:
        return {}
    try:
        jobs = json.loads(Path(path).read_text())
    except (OSError, ValueError) as error:
        raise invalid(f"{path} cannot be read as JSON") from error
    if not isinstance(jobs, dict):
        raise invalid(f"{path} must hold an object of jobs")
    return jobs


def check_changes(shipped_jobs, changes):
    for name, job in changes.items():
        if name not in shipped_jobs:
            raise invalid(f"no job with providers is called {name}")
        if not isinstance(job, dict) or set(job) - JOB_FIELDS:
            raise invalid(f"{name} accepts only {', '.join(sorted(JOB_FIELDS))}")
        providers = job.get("providers", {})
        if not isinstance(providers, dict):
            raise invalid(f"the providers of {name} must be an object")
        for provider, settings in providers.items():
            if provider not in shipped_jobs[name]["providers"]:
                raise invalid(f"{name} has no provider called {provider}")
            if not isinstance(settings, dict):
                raise invalid(f"{provider} in {name} must be an object")


def check_job(name, job):
    default = job.get("default", [])
    if not isinstance(default, list) or ("default" in job and not default):
        raise invalid(f"the default of {name} must list at least one provider")
    for provider in default:
        if provider not in job["providers"]:
            raise invalid(f"{name} has no provider called {provider}")
        if needs_permission(job["providers"][provider]):
            raise invalid(
                f"{provider} is the default of {name}, is paid and is not approved"
            )
    for provider, settings in job["providers"].items():
        for field in ("paid", "approved"):
            if type(settings.get(field, False)) is not bool:
                raise invalid(f"{field} of {provider} in {name} must be true or false")


@cache
def configuration():
    settings = shipped("providers.json")
    changes = owner_jobs()
    check_changes(settings["jobs"], changes)
    jobs = merged(settings["jobs"], changes)
    for name, job in jobs.items():
        check_job(name, job)
    return {"providers": settings["providers"], "jobs": jobs}


def provider_registry():
    return configuration()["providers"]


def job_settings(capability):
    return configuration()["jobs"].get(capability, {"providers": {}})


def provider_settings(capability, provider):
    return job_settings(capability)["providers"].get(provider, {})


def available(settings):
    return "command" not in settings or shutil.which(settings["command"]) is not None


def limited_options(capability):
    return {
        option
        for settings in job_settings(capability)["providers"].values()
        for option in settings.get("options", ())
    }


def providers_taking(capability, option):
    return [
        name
        for name, settings in job_settings(capability)["providers"].items()
        if option in settings.get("options", ())
    ]


def refused_options(capability, provider, chosen):
    accepted = provider_settings(capability, provider).get("options", ())
    limited = limited_options(capability)
    return [name for name in chosen if name in limited and name not in accepted]


def default_provider(capability, chosen=()):
    job = job_settings(capability)
    default = [
        name
        for name in job["default"]
        if not refused_options(capability, name, chosen)
    ] or job["default"]
    return next(
        (name for name in default if available(job["providers"][name])), default[0]
    )


def needs_permission(settings):
    return settings.get("paid", False) and not settings.get("approved", False)


def price(capability):
    providers = job_settings(capability)["providers"]
    paid = [name for name, settings in providers.items() if settings.get("paid")]
    if not paid:
        return "free"
    free = [name for name in providers if name not in paid]
    blocked = [name for name in paid if needs_permission(providers[name])]
    parts = ["free: " + ", ".join(free)] if free else []
    parts.append("paid: " + ", ".join(paid))
    if blocked:
        parts.append("--allow-paid needed: " + ", ".join(blocked))
    return "; ".join(parts)


def provider_uses(capability):
    providers = job_settings(capability)["providers"]
    return "; ".join(
        f"{name} for {settings['use']}"
        for name, settings in providers.items()
        if "use" in settings
    )


def provider_input(capability):
    job = job_settings(capability)
    if "default" in job:
        choice = "Left out, the owner's choice is used: " + ", else ".join(
            job["default"]
        )
    else:
        choice = "Required, there is no default"
    uses = provider_uses(capability)
    return {
        "enum": list(job["providers"]),
        "description": f"{choice}. " + (f"Name {uses}." if uses else ""),
    }


def required_inputs(capability, required):
    if "default" in job_settings(capability):
        return [name for name in required if name != "provider"]
    return required


def option_note(capability, option):
    takers = providers_taking(capability, option)
    everyone = job_settings(capability)["providers"]
    if not takers or len(takers) == len(everyone):
        return ""
    return f" Only {', '.join(takers)}."


def capability_registry():
    entries = shipped("capabilities.json")
    for entry in entries:
        entry["price"] = price(entry["id"])
        inputs = entry["input_schema"].get("properties", {})
        for name, specification in inputs.items():
            note = option_note(entry["id"], name)
            if note:
                specification["description"] = (
                    specification.get("description", "") + note
                ).strip()
        if "provider" in inputs:
            inputs["provider"] = provider_input(entry["id"])
            entry["input_schema"]["required"] = required_inputs(
                entry["id"], entry["input_schema"]["required"]
            )
    return entries


def is_quick(capability):
    return any(
        entry["id"] == capability and entry.get("quick", False)
        for entry in capability_registry()
    )
