from agent_api.configuration import config_directory, shipped
from agent_api.contract import CapabilityError
from agent_api.suggestions import closest


REAL_THING = (
    "First look at the real thing. Before making any picture, video, sound, sound effect or voice, "
    "find several real examples of it online, from the same place and trade, and study them closely. For photos, Flickr search opens without a robot check. "
    "Write down what they share that you would not have guessed, make yours match, "
    "then compare the two side by side. References are for study: do not copy them into the result."
)


def guide_names():
    return sorted(path.stem for path in (config_directory() / "guides").glob("*.json"))


def load_guide(name):
    return shipped(f"guides/{name}.json")


def guide_command(capability_id):
    name = capability_id.split(".")[0]
    if name in guide_names():
        return f"agent-api guide {name}"
    return "agent-api guide" if name in ("film", "movie", "video") else None


def unknown(kind, word, names, command):
    near = closest(word, names)
    return CapabilityError(
        "unsupported_guide",
        f"No {kind} is called {word}. There are: {', '.join(names)}.",
        f"{command} {near}" if near else command,
    )


def rows(entries):
    width = max(map(len, entries))
    return "\n".join(f"  {name:<{width}}  {use}" for name, use in entries.items())


def bullets(lines):
    return "\n".join(f"- {line}" for line in lines)


def list_guides():
    guides = {name: load_guide(name)["use"] for name in guide_names()}
    return f"{REAL_THING}\n\nGuides to better results:\n{rows(guides)}\n\nRead one: agent-api guide NAME"


def guide_text(topic, style=None):
    name = topic.split(".")[0]
    names = guide_names()
    if name not in names:
        raise unknown("guide", topic, names, "agent-api guide")
    guide = load_guide(name)
    styles = guide["styles"]
    if style is None:
        parts = [
            guide["use"],
            REAL_THING,
            "Always:\n" + bullets(guide["always"]),
            "Styles:\n" + rows({key: entry["use"] for key, entry in styles.items()}),
            f"Then read your style: agent-api guide {name} STYLE",
        ]
        return "\n\n".join(parts)
    if style not in styles:
        raise unknown("style", style, list(styles), f"agent-api guide {name}")
    entry = styles[style]
    parts = [
        f"{style}: {entry['use']}",
        REAL_THING,
        "Always:\n" + bullets(guide["always"]),
        f"For {style}:\n" + bullets(entry["advice"]),
    ]
    if "example" in entry:
        parts.append("Example that worked:\n" + entry["example"])
    return "\n\n".join(parts)
