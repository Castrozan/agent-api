from jsonschema import Draft202012Validator

from agent_api.catalogs.cloud import cloud_capabilities
from agent_api.catalogs.compute import compute_capabilities
from agent_api.catalogs.local import local_capabilities
from agent_api.catalogs.media import media_capabilities
from agent_api.catalogs.models import model_capabilities
from agent_api.catalogs.toolbox import toolbox_capabilities
from agent_api.contract import CapabilityError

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


def describe(capability_id):
    entry = next(
        (entry for entry in capabilities() if entry["id"] == capability_id), None
    )
    if entry is None:
        raise CapabilityError("unsupported_capability")
    return entry


def discover(query="", provider=None):
    return [
        {key: value for key, value in entry.items() if key != "input_schema"}
        for entry in capabilities(query, provider)
    ]


def validate_input(request):
    entry = describe(request.capability)
    if next(
        Draft202012Validator(entry["input_schema"]).iter_errors(request.input), None
    ):
        raise CapabilityError("invalid_input")
    return entry


def requires_payment(entry, request):
    if entry["payment"] == "speech_provider":
        return request.input["provider"] != "kokoro"
    if entry["payment"] == "transcription_provider":
        return request.input["provider"] in ("elevenlabs", "gemini")
    return entry["payment"] == "provider_plan"


def validate_request(request):
    entry = validate_input(request)
    if requires_payment(entry, request) and not request.allow_paid:
        raise CapabilityError("payment_permission_required")
    return entry
