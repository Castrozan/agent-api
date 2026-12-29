import os
from pathlib import Path

from agent_api.configuration import provider_registry
from agent_api.contract import CapabilityError


def needs_credential(provider):
    return "credential" in provider_registry().get(provider, {})


def credential(provider):
    source = provider_registry()[provider]["credential"]
    value = os.environ.get(source["variable"])
    if value:
        return value
    try:
        value = (Path.home() / ".secrets" / source["file"]).read_text().strip()
    except OSError:
        value = ""
    if not value:
        raise CapabilityError("missing_credentials")
    return value
