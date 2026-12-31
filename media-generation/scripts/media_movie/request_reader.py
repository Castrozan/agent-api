from dataclasses import fields

from media_image.contract import ImageRequest, validate_operation_id
from media_image.references import read_reference
from media_movie.contract import (
    ImageSelection,
    MovieError,
    MovieRequest,
    MovieScene,
    NarrationSelection,
)
from media_speech.controls import SpeechControls, read_controls

CONTROL_NAMES = tuple(field.name for field in fields(SpeechControls))


def require_fields(value, required, optional=()):
    if (
        not isinstance(value, dict)
        or not set(required) <= set(value)
        or set(value) - set(required) - set(optional)
    ):
        raise MovieError("invalid_request")


def read_references(paths):
    if not isinstance(paths, list) or not all(isinstance(path, str) for path in paths):
        raise MovieError("invalid_request")
    return tuple(map(read_reference, paths))


def read_narration(narration):
    controls = {
        name: value for name, value in narration.items() if name in CONTROL_NAMES
    }
    spoken = {
        name: value for name, value in narration.items() if name not in CONTROL_NAMES
    }
    return NarrationSelection(**spoken, controls=read_controls(controls))


def read_movie_request(document):
    require_fields(
        document,
        ("experiment_id", "episode_id", "width", "height", "fps", "scenes"),
        ("operation_id",),
    )
    if "operation_id" in document:
        validate_operation_id(document["operation_id"])
    if (
        not isinstance(document["scenes"], list)
        or not 1 <= len(document["scenes"]) <= 24
    ):
        raise MovieError("invalid_scenes")
    scenes = []
    for scene in document["scenes"]:
        require_fields(scene, ("image", "narration"), ("duration_seconds", "motion"))
        image = scene["image"]
        narration = scene["narration"]
        require_fields(
            image,
            ("provider", "model", "prompt", "quality"),
            ("aspect_ratio", "seed", "width", "height", "references"),
        )
        require_fields(
            narration,
            ("provider", "model", "text", "voice", "language"),
            ("directions", *CONTROL_NAMES),
        )
        scenes.append(
            MovieScene(
                ImageSelection(
                    image["provider"],
                    ImageRequest(
                        image["prompt"],
                        image["model"],
                        image.get("aspect_ratio"),
                        image["quality"],
                        image.get("seed"),
                        image.get("width"),
                        image.get("height"),
                        read_references(image.get("references", [])),
                    ),
                ),
                read_narration(narration),
                scene.get("duration_seconds"),
                scene.get("motion", "static"),
            )
        )
    return MovieRequest(
        document["experiment_id"],
        document["episode_id"],
        document["width"],
        document["height"],
        document["fps"],
        tuple(scenes),
    )
