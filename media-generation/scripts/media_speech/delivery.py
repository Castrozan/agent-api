from media_speech.contract import MAXIMUM_TEXT_CHARACTERS, SpeechError
from media_speech.controls import require_supported_controls

REGIONAL_ACCENT_CUES = {
    "pt-br": "strong Brazilian Portuguese accent",
    "en-gb": "British accent",
}
TAGGED_MODELS = ("eleven_v4", "eleven_v4_turbo", "eleven_v3")
DIRECTED_MODEL = "eleven_v4"
SHARED_CONTROLS = (
    "speed",
    "stability",
    "similarity",
    "seed",
    "text_normalization",
    "pronunciation_dictionaries",
    "voice_filter",
    "room",
    "room_level",
    "background_noise",
    "distance",
)
CONTEXT_CONTROLS = ("previous_text", "next_text")
ELEVENLABS_CONTROLS = {
    "eleven_multilingual_v2": (*CONTEXT_CONTROLS, "style", "speaker_boost"),
    "eleven_v4": (*CONTEXT_CONTROLS, "clone_strength"),
    "eleven_v4_turbo": (*CONTEXT_CONTROLS, "clone_strength"),
    "eleven_v3": (),
    "eleven_turbo_v2_5": CONTEXT_CONTROLS,
    "eleven_flash_v2_5": CONTEXT_CONTROLS,
}
ELEVENLABS_TEXT_LIMITS = {"eleven_v3": 5000}


def elevenlabs_model(model):
    tagged = model in TAGGED_MODELS
    return {
        "model": model,
        "delivery_instructions": "inline_audio_tags"
        if tagged
        else "text_and_ssml_breaks",
        "directions": tagged,
        "alignment": "character",
        "controls": [*SHARED_CONTROLS, *ELEVENLABS_CONTROLS[model]],
        "speed_range": [0.7, 1.2],
        "maximum_text_characters": ELEVENLABS_TEXT_LIMITS.get(
            model, MAXIMUM_TEXT_CHARACTERS
        ),
    }


def speech_model_capabilities(provider_name):
    if provider_name == "elevenlabs":
        return [elevenlabs_model(model) for model in ELEVENLABS_CONTROLS]
    if provider_name == "kokoro":
        return [
            {
                "model": "kokoro-v1.0-int8-model-files-v1.0",
                "delivery_instructions": "text",
                "directions": False,
                "alignment": "unavailable",
                "controls": ["speed"],
                "speed_range": [0.5, 2],
                "maximum_text_characters": MAXIMUM_TEXT_CHARACTERS,
            }
        ]
    raise SpeechError("unsupported_provider")


def require_supported_request(provider_name, model, request):
    capabilities = next(
        (
            entry
            for entry in speech_model_capabilities(provider_name)
            if entry["model"] == model
        ),
        None,
    )
    if capabilities is None:
        raise SpeechError("unsupported_model")
    if len(request.text) > capabilities["maximum_text_characters"]:
        raise SpeechError("text_too_long_for_model")
    if request.controls is not None:
        require_supported_controls(request.controls, capabilities)


def supports_audio_tags(provider_name, model):
    return provider_name == "elevenlabs" and model in TAGGED_MODELS


def direct_speech_text(text, provider_name, model, directions, language):
    cues = [
        *direction_cues(provider_name, model, directions),
        *accent_cues(provider_name, model, language),
    ]
    if not cues:
        return text
    return f"[{', '.join(cues)}] {text}"


def direction_cues(provider_name, model, directions):
    if directions is None:
        return []
    if not supports_audio_tags(provider_name, model):
        raise SpeechError("unsupported_delivery_instructions")
    validate_delivery_directions(directions)
    return [directions.strip()]


def accent_cues(provider_name, model, language):
    if not supports_audio_tags(provider_name, model):
        return []
    if language not in REGIONAL_ACCENT_CUES:
        return []
    return [REGIONAL_ACCENT_CUES[language]]


def validate_delivery_directions(directions):
    if not isinstance(directions, str):
        raise SpeechError("invalid_delivery_instructions")
    if not 1 <= len(directions.strip()) <= 200:
        raise SpeechError("invalid_delivery_instructions")
    if any(invalid_delivery_character(character) for character in directions):
        raise SpeechError("invalid_delivery_instructions")


def invalid_delivery_character(character):
    return character in "[]" or ord(character) < 32
