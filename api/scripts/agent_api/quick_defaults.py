import os
import shutil
from dataclasses import replace
from pathlib import Path

from agent_api.contract import CapabilityError

SPEECH_MODEL_VARIABLE = "AGENT_API_SPEECH_MODEL"
KOKORO_VOICES = {"en-us": "af_heart", "pt-br": "pf_dora"}


def packaged_speech_model():
    model = os.environ.get(SPEECH_MODEL_VARIABLE)
    if not model or not Path(model).is_file():
        raise CapabilityError("speech_model_unavailable")
    return model


def complete_speech(chosen):
    provider = chosen.get("provider", "kokoro")
    language = chosen.get("language", "en-us")
    voice = chosen.get("voice")
    if voice is None and provider == "kokoro":
        voice = KOKORO_VOICES[language]
    if voice is None:
        raise CapabilityError("voice_required")
    return {**chosen, "provider": provider, "language": language, "voice": voice}


def complete_transcription(chosen):
    whisper = "model_path" in chosen or shutil.which("hex") is None
    return {"provider": "whisper-cpp" if whisper else "hex", **chosen}


def complete_request(request):
    if request.capability == "audio.transcribe":
        return replace(request, input=complete_transcription(request.input))
    if request.capability != "speech.generate":
        return request
    return replace(request, input=complete_speech(request.input))
