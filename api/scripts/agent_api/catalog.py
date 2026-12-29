import shlex

from agent_api.catalogs.cloud import cloud_capabilities
from agent_api.catalogs.compute import compute_capabilities
from agent_api.catalogs.local import local_capabilities
from agent_api.catalogs.media import media_capabilities
from agent_api.catalogs.models import model_capabilities
from agent_api.catalogs.toolbox import toolbox_capabilities
from agent_api.contract import CapabilityError
from agent_api.input_errors import input_error
from agent_api.suggestions import positional_fields, run_command, similar_capabilities

PROVIDERS = {
    "scrapy": {
        "execution": "local",
        "documentation": "https://docs.scrapy.org/",
    },
    "trafilatura": {
        "execution": "local",
        "documentation": "https://trafilatura.readthedocs.io/",
    },
    "http": {"execution": "local", "documentation": "https://www.python-httpx.org/"},
    "yt-dlp": {
        "execution": "local",
        "documentation": "https://github.com/yt-dlp/yt-dlp",
    },
    "ffmpeg": {
        "execution": "local",
        "documentation": "https://ffmpeg.org/documentation.html",
    },
    "hex": {
        "execution": "local",
        "documentation": "https://github.com/anomalyco/hex",
    },
    "elevenlabs": {
        "execution": "cloud",
        "documentation": "https://elevenlabs.io/docs/api-reference/speech-to-text/convert",
    },
    "gemini": {
        "execution": "cloud",
        "documentation": "https://ai.google.dev/gemini-api/docs/transcribe",
    },
    "whisper-cpp": {
        "execution": "local",
        "documentation": "https://github.com/ggml-org/whisper.cpp",
    },
    "pandoc": {"execution": "local", "documentation": "https://pandoc.org/MANUAL.html"},
    "media": {
        "execution": "local_and_cloud",
        "documentation": "media-image providers; media-speech providers; media-movie schema",
    },
    "film": {
        "execution": "local",
        "documentation": "media-film --help",
    },
    "model-sheet": {
        "execution": "local",
        "documentation": "model-sheet --map",
    },
    "toolbox": {
        "execution": "local",
        "documentation": "agent-api run toolbox.guide",
    },
    "firecrawl": {
        "execution": "cloud",
        "documentation": "https://docs.firecrawl.dev/",
        "unauthenticated_access": "limited",
    },
    "systemd": {
        "execution": "local_and_remote",
        "documentation": "https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html",
    },
}


def providers():
    return [{"id": name, **description} for name, description in PROVIDERS.items()]


def capabilities(query="", provider=None):
    entries = (
        local_capabilities()
        + media_capabilities()
        + toolbox_capabilities()
        + model_capabilities()
        + cloud_capabilities()
        + compute_capabilities()
    )
    words = query.lower().split()
    return [
        entry
        for entry in entries
        if (provider is None or provider == entry["provider"])
        and all(
            word in (entry["id"] + " " + entry["description"]).lower() for word in words
        )
    ]


def unknown_capability(identifier, arguments):
    entries = capabilities()
    similar = similar_capabilities(identifier, entries)
    message = f"No capability is called {identifier}."
    if not similar:
        return CapabilityError(
            "unsupported_capability", message, "agent-api discover lists them all."
        )
    if len(similar) > 1:
        message += f" The nearest are {', '.join(similar)}."
    next_step = next(entry["example"] for entry in entries if entry["id"] == similar[0])
    if arguments:
        next_step = shlex.join(["agent-api", "run", similar[0], *arguments])
    return CapabilityError("unsupported_capability", message, next_step)


def describe(capability_id, arguments=()):
    entry = next(
        (entry for entry in capabilities() if entry["id"] == capability_id), None
    )
    if entry is None:
        raise unknown_capability(capability_id, arguments)
    return entry


def discover(query="", provider=None):
    return [
        {key: value for key, value in entry.items() if key != "input_schema"}
        for entry in capabilities(query, provider)
    ]


def validate_input(request):
    from jsonschema import Draft202012Validator

    entry = describe(request.capability)
    errors = list(
        Draft202012Validator(entry["input_schema"]).iter_errors(request.input)
    )
    if errors:
        raise input_error(entry, request.input, errors)
    return entry


def requires_payment(entry, request):
    if entry["payment"] == "speech_provider":
        return request.input.get("provider", "kokoro") != "kokoro"
    if entry["payment"] == "transcription_provider":
        return request.input.get("provider") in ("elevenlabs", "gemini")
    return entry["payment"] == "provider_plan"


def payment_error(entry, request):
    provider = request.input.get("provider")
    account = f"the {provider} account" if provider else "an account"
    message = (
        f"{entry['id']} would charge {account}. "
        "Add --allow-paid only when the owner agreed to pay for this."
    )
    if entry["payment"] == "provider_plan":
        next_step = run_command(entry, request.input, allow_paid=True)
    else:
        main = {name: request.input[name] for name in positional_fields(entry)}
        next_step = run_command(entry, main)
        message += " The next command is free."
    return CapabilityError("payment_permission_required", message, next_step)


def validate_request(request):
    entry = validate_input(request)
    if requires_payment(entry, request) and not request.allow_paid:
        raise payment_error(entry, request)
    return entry
