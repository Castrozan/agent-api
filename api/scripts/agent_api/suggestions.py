import json
import shlex
from difflib import get_close_matches


def positional_fields(entry):
    properties = entry["input_schema"]["properties"]
    required = [
        name
        for name in entry["input_schema"]["required"]
        if name != "provider" and properties[name].get("type") != "object"
    ]
    if required or entry["input_schema"]["required"]:
        return required
    return list(properties)[:1]


def option_name(name):
    return "--" + name.replace("_", "-")


def option_words(name, value):
    if value is True:
        return [option_name(name)]
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False)
    if value.startswith("--"):
        return [f"{option_name(name)}={value}"]
    return [option_name(name), value]


def run_command(entry, inputs, allow_paid=False):
    words = ["agent-api", "run", entry["id"]]
    rest = dict(inputs)
    command = []
    for name in positional_fields(entry):
        value = rest.get(name)
        if isinstance(value, list) and all(isinstance(word, str) for word in value):
            command = ["--", *value]
        elif isinstance(value, str) and not value.startswith("--"):
            words.append(value)
        else:
            break
        del rest[name]
    for name, value in rest.items():
        words.extend(option_words(name, value))
    if allow_paid:
        words.append("--allow-paid")
    return shlex.join(words + command)


def closest(word, names):
    return next(iter(get_close_matches(word, list(names), 1, 0.6)), None)


def similar_capabilities(identifier, entries):
    wanted = identifier.lower().replace("_", ".").replace("-", ".")
    words = [word for word in wanted.split(".") if word]
    names = [entry["id"] for entry in entries]
    by_name = [name for name in names if words and set(words) <= set(name.split("."))]
    if by_name:
        return by_name
    near = get_close_matches(wanted, names, 3, 0.7)
    if near:
        return near
    parts = {part: name for name in names for part in name.split(".")}
    near = get_close_matches(wanted, list(parts), 1, 0.75)
    if near:
        return [name for name in names if near[0] in name.split(".")]
    return [
        entry["id"]
        for entry in entries
        if words
        and all(word in (entry["id"] + entry["description"]).lower() for word in words)
    ][:3]


def describe_field(name, specification, required):
    if "enum" in specification:
        kind = "|".join(map(str, specification["enum"]))
    elif specification.get("format") == "path":
        kind = "path"
    else:
        kind = {"string": "text", "array": "list"}.get(
            specification["type"], specification["type"]
        )
    limits = [specification.get("minimum"), specification.get("maximum")]
    if None not in limits:
        kind += f" {limits[0]} to {limits[1]}"
    if required:
        kind += ", required"
    if "default" in specification:
        kind += f", normally {specification['default']}"
    return f"{name}: {kind}"


def accepted_fields(entry):
    schema = entry["input_schema"]
    return [
        describe_field(name, specification, name in schema["required"])
        for name, specification in schema["properties"].items()
    ]
