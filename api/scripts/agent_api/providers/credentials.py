import os
from pathlib import Path

from agent_api.contract import CapabilityError

CREDENTIALS = {
    "elevenlabs": ("ELEVENLABS_API_KEY", "elevenlabs-api-key"),
    "gemini": ("GEMINI_API_KEY", "gemini-api-key"),
}


def credential(provider):
    variable, filename = CREDENTIALS[provider]
    value = os.environ.get(variable)
    if value:
        return value
    try:
        value = (Path.home() / ".secrets" / filename).read_text().strip()
    except OSError:
        value = ""
    if not value:
        raise CapabilityError("missing_credentials")
    return value
