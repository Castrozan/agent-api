import math
import re
from dataclasses import dataclass, fields

from media_speech.contract import SpeechError

CHOICES = {
    "text_normalization": ("auto", "on", "off"),
    "voice_filter": (
        "old_radio",
        "robot",
        "cheap_microphone",
        "phone",
        "low_quality_phone",
        "bright_phone",
    ),
    "room": (
        "small_room",
        "big_room",
        "hall",
        "tunnel",
        "street",
        "valley",
        "forest",
    ),
    "background_noise": ("call_center", "cafe", "city", "keyboard"),
}
RANGES = {
    "speed": (0.5, 2),
    "stability": (0, 1),
    "similarity": (0, 1),
    "style": (0, 1),
    "clone_strength": (0, 1),
    "room_level": (0, 1),
    "distance": (0, 1),
}
CONTEXT_CHARACTERS = 2000
DICTIONARY = re.compile(r"[A-Za-z0-9_-]{1,100}(:[A-Za-z0-9_-]{1,100})?")


@dataclass(frozen=True)
class SpeechControls:
    speed: float | None = None
    stability: float | None = None
    similarity: float | None = None
    style: float | None = None
    speaker_boost: bool | None = None
    clone_strength: float | None = None
    seed: int | None = None
    previous_text: str | None = None
    next_text: str | None = None
    text_normalization: str | None = None
    pronunciation_dictionaries: tuple[str, ...] | None = None
    voice_filter: str | None = None
    room: str | None = None
    room_level: float | None = None
    background_noise: str | None = None
    distance: float | None = None

    def __post_init__(self):
        for name, (lowest, highest) in RANGES.items():
            value = getattr(self, name)
            if value is not None and not (
                type(value) in (int, float)
                and math.isfinite(value)
                and lowest <= value <= highest
            ):
                raise SpeechError(f"invalid_{name}")
        for name, choices in CHOICES.items():
            if getattr(self, name) not in (None, *choices):
                raise SpeechError(f"invalid_{name}")
        if self.seed is not None and (
            type(self.seed) is not int or not 0 <= self.seed <= 2147483647
        ):
            raise SpeechError("invalid_seed")
        if self.speaker_boost not in (None, True, False):
            raise SpeechError("invalid_speaker_boost")
        for name in ("previous_text", "next_text"):
            value = getattr(self, name)
            if value is not None and not (
                isinstance(value, str)
                and value.strip()
                and len(value) <= CONTEXT_CHARACTERS
            ):
                raise SpeechError(f"invalid_{name}")
        if self.pronunciation_dictionaries is not None and not (
            1 <= len(self.pronunciation_dictionaries) <= 3
            and all(map(DICTIONARY.fullmatch, self.pronunciation_dictionaries))
        ):
            raise SpeechError("invalid_pronunciation_dictionaries")
        if self.room_level is not None and self.room is None:
            raise SpeechError("room_level_requires_room")

    def given(self):
        return {
            field.name: getattr(self, field.name)
            for field in fields(self)
            if getattr(self, field.name) is not None
        }


def read_controls(values):
    values = dict(values)
    if values.get("pronunciation_dictionaries") is not None:
        values["pronunciation_dictionaries"] = tuple(
            values["pronunciation_dictionaries"]
        )
    return SpeechControls(**values)


def require_supported_controls(controls, model):
    for name in controls.given():
        if name not in model["controls"]:
            raise SpeechError(f"model_does_not_take_{name}")
    lowest, highest = model["speed_range"]
    if controls.speed is not None and not lowest <= controls.speed <= highest:
        raise SpeechError("invalid_speed")
