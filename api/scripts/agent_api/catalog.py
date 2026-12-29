import shlex

from agent_api.configuration import (
    capability_registry,
    needs_permission,
    provider_registry,
    provider_settings,
)
from agent_api.contract import CapabilityError
from agent_api.input_errors import input_error
from agent_api.suggestions import positional_fields, run_command, similar_capabilities


def providers():
    return [{"id": name, **description} for name, description in provider_registry().items()]


def capabilities(query="", provider=None):
    entries = capability_registry()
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


def named_providers(request):
    if request.capability != "movie.generate":
        return [request.input["provider"]] if "provider" in request.input else []
    scenes = request.input["request"].get("scenes")
    narrations = [
        scene.get("narration")
        for scene in (scenes if isinstance(scenes, list) else [])
        if isinstance(scene, dict)
    ]
    return [
        narration["provider"]
        for narration in narrations
        if isinstance(narration, dict) and isinstance(narration.get("provider"), str)
    ]


def blocked_provider(request):
    return next(
        (
            name
            for name in named_providers(request)
            if needs_permission(provider_settings(request.capability, name))
        ),
        None,
    )


def payment_error(entry, request, provider):
    message = (
        f"{entry['id']} would charge the {provider} account. "
        "Add --allow-paid only when the owner agreed to pay for this."
    )
    return CapabilityError(
        "payment_permission_required",
        message,
        run_command(entry, request.input, allow_paid=True),
    )


def validate_request(request):
    entry = validate_input(request)
    provider = blocked_provider(request)
    if provider is not None and not request.allow_paid:
        raise payment_error(entry, request, provider)
    return entry
