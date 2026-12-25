import json
from pathlib import Path

GUIDE_DIRECTORY = Path(__file__).resolve().parent.parent.parent / "guides"
STYLES = {
    "story": "Places, characters and real light: path-traced 3D drawn by Blender.",
    "motion": "Type, shapes, diagrams and fast loops: three.js drawn by the browser.",
}


def show_guide(options):
    if options.style is None:
        print(json.dumps({"styles": STYLES}))
        return
    pages = [f"{options.style}.md", "craft.md"]
    guide = "\n".join((GUIDE_DIRECTORY / page).read_text() for page in pages)
    print(json.dumps({"style": options.style, "guide": guide}))
