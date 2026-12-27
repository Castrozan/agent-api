import json
import re
from pathlib import Path

GUIDE_DIRECTORY = Path(__file__).resolve().parent.parent.parent / "guides"
STAGE_DIRECTORY = Path(__file__).resolve().parent.parent / "stage"
HELPER_MODULES = ("kit", "mixer", "instruments")
CAMCORDER_MODULES = ("operator", "looks", "stamp", "lights", "modelling")
EXPORTED_HELPER = re.compile(
    r"^export (?:(?:async )?function (\w+)(\([\s\S]*?\)) \{$|const (\w+) = (\([^)]*\)) =>)"
    r"(?:(?:(?!export ).*\n)*?  const (\{[^}]*\}) = options;)?",
    re.MULTILINE,
)
STYLES = {
    "story": "Places, characters and real light: path-traced 3D drawn by Blender.",
    "motion": "Type, shapes, diagrams and fast loops: three.js drawn by the browser.",
    "camcorder": "Places and objects as if really filmed: hand-held tape or hand-cranked film.",
}


def helper_signatures(module):
    source = (STAGE_DIRECTORY / f"{module}.js").read_text()
    for match in EXPORTED_HELPER.finditer(source):
        function, parameters, constant, arrow_parameters, options = match.groups()
        signature = " ".join(
            f"{function or constant}{parameters or arrow_parameters}".split()
        )
        if options:
            defaults = " ".join(options.split())
            signature += " options " + defaults.replace(", ...route", "").replace(
                ", }", " }"
            )
        yield signature


def helper_reference(modules):
    lines = ["### Helper signatures", ""]
    for module in modules:
        lines += [f"`media-film/{module}`:", "", "```text"]
        lines += [*helper_signatures(module), "```", ""]
    return "\n".join(lines)


def guide_text(style):
    pages = [(GUIDE_DIRECTORY / f"{style}.md").read_text()]
    if style == "camcorder":
        pages.append((GUIDE_DIRECTORY / "motion.md").read_text())
        pages.append(helper_reference(HELPER_MODULES + CAMCORDER_MODULES))
    if style == "motion":
        pages.append(helper_reference(HELPER_MODULES))
    pages.append((GUIDE_DIRECTORY / "craft.md").read_text())
    return "\n".join(pages)


def show_guide(options):
    if options.style is None:
        content, text = (
            {"styles": STYLES},
            "\n".join(f"{style}: {use}" for style, use in STYLES.items()),
        )
    else:
        text = guide_text(options.style)
        content = {"style": options.style, "guide": text}
    print(json.dumps(content) if options.json else text)
