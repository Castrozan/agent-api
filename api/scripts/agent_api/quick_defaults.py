import os
from dataclasses import replace
from pathlib import Path

from agent_api.configuration import default_provider, job_settings, provider_settings
from agent_api.contract import CapabilityError

SPEECH_MODEL_VARIABLE = "AGENT_API_SPEECH_MODEL"


def packaged_speech_model():
    model = os.environ.get(SPEECH_MODEL_VARIABLE)
    if not model or not Path(model).is_file():
        raise CapabilityError("speech_model_unavailable")
    return model


def complete_speech(chosen):
    capability = "speech.generate"
    job = job_settings(capability)
    provider = chosen.get("provider")
    if provider is None and "default" in job:
        provider = default_provider(capability, chosen)
    if provider not in job["providers"]:
        return chosen
    language = chosen.get("language", job["language"])
    voices = provider_settings(capability, provider).get("voices", {})
    voice = chosen.get("voice", voices.get(language))
    if voice is None:
        raise CapabilityError("voice_required")
    return {**chosen, "provider": provider, "language": language, "voice": voice}


def complete_transcription(chosen):
    return {"provider": default_provider("audio.transcribe", chosen), **chosen}


def complete_request(request):
    if request.capability == "audio.transcribe":
        return replace(request, input=complete_transcription(request.input))
    if request.capability != "speech.generate":
        return request
    return replace(request, input=complete_speech(request.input))
