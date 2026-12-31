from agent_api.catalog import capabilities
from agent_api.guides import guide_command
from agent_api.suggestions import option_name, positional_fields

SUMMARY_ENDS = ("; ", ". ", ": ", ", up to ")

OVERVIEW = """Get voices, images, films, transcripts, downloads, web pages and compute jobs, or launch other agents.

Give the file, address or text right after the capability:
  agent-api run audio.transcribe recording.mp4
  agent-api run speech.generate "The meeting starts at noon" --provider kokoro

Every capability, with a call to copy:
{capabilities}

agent-api run CAPABILITY --help shows its options.
agent-api guide lists advice for better results, such as a natural picture."""

RUN = """Do one job and print its result as JSON: files, then output.

  agent-api run audio.transcribe recording.mp4
  agent-api run speech.generate "The meeting starts at noon" --provider kokoro
  agent-api run download.media 'https://www.youtube.com/watch?v=VIDEO' --max-height 720

The plain argument is the capability's main input. Its other inputs are options:
agent-api run CAPABILITY --help shows them, agent-api discover lists the capabilities."""

COMMON_OPTIONS = (
    ("--input JSON", "The inputs as one JSON object instead."),
    ("--input-file FILE", "The same JSON from a file, or - for standard input."),
    (
        "--timeout-seconds N",
        "Stop the job after N seconds, 1 to 600, or to 86400 for agents, images and movies.",
    ),
    ("--operation-id UUID", "Name the job; repeating a finished one is free."),
    ("--allow-paid", "Allow a charge the owner agreed to."),
)


def summary(description):
    end = min(
        (description.find(mark) for mark in SUMMARY_ENDS if mark in description),
        default=len(description),
    )
    return description[:end].rstrip(".")


def capability_lines():
    return "\n".join(
        f"  {entry['example']}  # {summary(entry['description'])}"
        for entry in capabilities()
    )


def overview():
    return OVERVIEW.format(capabilities=capability_lines())


def discovered(entries):
    return "\n\n".join(
        f"{entry['id']} ({entry['price']})\n  {entry['description']}\n  {entry['example']}"
        for entry in entries
    )


def option_row(name, specification):
    if "enum" in specification:
        value = "|".join(map(str, specification["enum"]))
    elif "path" in (
        specification.get("format"),
        specification.get("items", {}).get("format"),
    ):
        value = "PATH"
    elif specification.get("type") == "boolean":
        value = ""
    elif specification.get("type") == "object":
        value = "JSON"
    else:
        value = {"integer": "N"}.get(specification.get("type"), "TEXT")
    notes = specification.get("description", "")
    if "maximum" in specification and specification["maximum"] < 2**31 - 1:
        notes += f" {specification['minimum']} to {specification['maximum']}."
    if "default" in specification:
        notes += f" Normally {specification['default']}."
    return f"{option_name(name)} {value}".rstrip(), notes.strip()


def capability_help(entry):
    schema = entry["input_schema"]
    plain = positional_fields(entry)
    words = []
    for name in plain:
        word = name.upper()
        if schema["properties"][name].get("type") == "array":
            word = f"-- {word}..."
        words.append(word if name in schema["required"] else f"[{word}]")
    first = [word for word in words if not word.startswith("--")]
    last = [word for word in words if word.startswith("--")]
    named = [
        f"{option_name(name)} {name.upper()}"
        for name in schema["required"]
        if name not in plain and schema["properties"][name].get("type") != "object"
    ]
    usage = " ".join(["agent-api run", entry["id"], *first, *named, "[OPTIONS]", *last])
    arguments = [
        (name.upper(), option_row(name, schema["properties"][name])[1])
        for name in plain
    ]
    options = [
        option_row(name, specification)
        for name, specification in schema["properties"].items()
        if name not in plain
    ]
    rows = arguments + options + list(COMMON_OPTIONS)
    width = min(max(len(name) for name, _ in rows), 34)

    def table(some):
        return "\n".join(f"  {name:<{width}}  {notes}".rstrip() for name, notes in some)

    parts = [f"{entry['description']} ({entry['price']})", f"  {entry['example']}"]
    parts.append(f"usage: {usage}")
    if arguments:
        parts.append("Arguments:\n" + table(arguments))
    if options:
        parts.append("Options:\n" + table(options))
    parts.append("Options of every job:\n" + table(COMMON_OPTIONS))
    guide = guide_command(entry["id"])
    if guide:
        parts.append(f"For a better result, read this first: {guide}")
    parts.append(f"The inputs as JSON Schema: agent-api inspect {entry['id']}")
    return "\n\n".join(parts)
