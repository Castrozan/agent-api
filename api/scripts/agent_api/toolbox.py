import json
import os
from pathlib import Path

from agent_api.contract import CapabilityError
from agent_api.inventory import self_name

TOOLBOX_VARIABLE = "AGENT_API_TOOLBOX"
TEXT = {"type": "string", "minLength": 1, "maxLength": 1000}
WORKSPACE_FIELDS = ("name", "use", "host", "directory", "start")
TOOLBOX_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {field: TEXT for field in WORKSPACE_FIELDS},
        "required": list(WORKSPACE_FIELDS),
        "additionalProperties": False,
    },
}


def load_workspaces():
    from jsonschema import Draft202012Validator

    toolbox_path = os.environ.get(TOOLBOX_VARIABLE)
    if not toolbox_path:
        return []
    try:
        workspaces = json.loads(Path(toolbox_path).read_bytes())
    except (ValueError, UnicodeError):
        raise CapabilityError("invalid_toolbox") from None
    if next(Draft202012Validator(TOOLBOX_SCHEMA).iter_errors(workspaces), None):
        raise CapabilityError("invalid_toolbox")
    return workspaces


def workspace(name):
    for entry in load_workspaces():
        if entry["name"] == name:
            return entry
    raise CapabilityError("unsupported_workspace")


def workspace_guide(name):
    entry = workspace(name)
    if entry["host"] != self_name():
        return {**entry, "guide": None, "read_on_host": entry["host"]}
    start = Path(entry["directory"]) / entry["start"]
    if not start.is_file():
        raise CapabilityError("workspace_start_missing")
    return {**entry, "guide": start.read_text()}
