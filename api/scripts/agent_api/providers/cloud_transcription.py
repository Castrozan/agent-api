import json
import os
import time
from contextlib import suppress
from pathlib import Path

import httpx

from agent_api.contract import CapabilityError
from agent_api.providers.network import response_failure

CREDENTIALS = {
    "elevenlabs": ("ELEVENLABS_API_KEY", "elevenlabs-api-key"),
    "gemini": ("GEMINI_API_KEY", "gemini-api-key"),
}
ELEVENLABS_URL = "https://api.elevenlabs.io/v1/speech-to-text"
GEMINI_URL = "https://generativelanguage.googleapis.com"
GEMINI_MODEL = "gemini-transcribe-1"
GEMINI_SPEAKER_LIMIT_SECONDS = 15 * 60
WAV_BYTES_PER_SECOND = 32000
CUE_SECONDS = 6
CUE_CHARACTERS = 84
CUE_SILENCE_SECONDS = 0.8


def credential(provider):
    variable, filename = CREDENTIALS[provider]
    value = os.environ.get(variable)
    if value:
        return value
    try:
        value = (Path.home() / ".secrets" / filename).read_text().strip()
    except OSError:
        value = ""
    if not value:
        raise CapabilityError("missing_credentials")
    return value


class CloudClient:
    def __init__(self, directory, timeout_seconds):
        self.reply_path = directory / "provider-reply.json"
        self.deadline = time.monotonic() + timeout_seconds
        self.client = httpx.Client(follow_redirects=False, trust_env=False)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.client.close()

    def send(self, method, url, **options):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise CapabilityError("deadline_exceeded")
        try:
            response = self.client.request(method, url, timeout=remaining, **options)
        except httpx.TimeoutException:
            raise CapabilityError("deadline_exceeded") from None
        except (httpx.HTTPError, OSError):
            raise CapabilityError("network_failed") from None
        if not response.is_success:
            raise response_failure(response.status_code)
        return response

    def transcribe(self, url, **options):
        response = self.send("POST", url, **options)
        self.reply_path.write_bytes(response.content)
        return response.json()


def transcribe_with_elevenlabs(client, audio_path, language):
    fields = {
        "model_id": "scribe_v3",
        "timestamps_granularity": "word",
        "diarize": "true",
        "tag_audio_events": "false",
    }
    if language != "auto":
        fields["language_code"] = language
    with audio_path.open("rb") as audio:
        reply = client.transcribe(
            ELEVENLABS_URL,
            headers={"xi-api-key": credential("elevenlabs")},
            data=fields,
            files={"file": (audio_path.name, audio, "audio/wav")},
        )
    words = [
        {
            "text": word["text"],
            "start": word["start"],
            "end": word["end"],
            "speaker": word.get("speaker_id"),
        }
        for word in reply["words"]
        if word["type"] == "word"
    ]
    return fields["model_id"], reply["text"], words


def upload_to_gemini(client, audio_path, headers):
    size = str(audio_path.stat().st_size)
    opened = client.send(
        "POST",
        GEMINI_URL + "/upload/v1beta/files",
        headers={
            **headers,
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": size,
            "X-Goog-Upload-Header-Content-Type": "audio/wav",
        },
        json={"file": {"display_name": "recording"}},
    )
    with audio_path.open("rb") as audio:
        return client.send(
            "POST",
            opened.headers["x-goog-upload-url"],
            headers={
                "Content-Length": size,
                "X-Goog-Upload-Offset": "0",
                "X-Goog-Upload-Command": "upload, finalize",
            },
            content=audio,
        ).json()["file"]


def transcribe_with_gemini(client, audio_path, language):
    headers = {"x-goog-api-key": credential("gemini")}
    mode = {"type": "verbatim", "timestamp_granularities": ["word"]}
    if audio_path.stat().st_size / WAV_BYTES_PER_SECOND <= GEMINI_SPEAKER_LIMIT_SECONDS:
        mode["diarization_mode"] = "speaker"
    uploaded = upload_to_gemini(client, audio_path, headers)
    try:
        reply = client.transcribe(
            GEMINI_URL + "/v1beta/interactions",
            headers=headers,
            json={
                "model": GEMINI_MODEL,
                "store": False,
                "input": [{"type": "audio", "uri": uploaded["uri"], "mime_type": "audio/wav"}],
                "generation_config": {
                    "transcription_config": {
                        "language_codes": [] if language == "auto" else [language],
                        "mode": mode,
                    }
                },
            },
        )
    finally:
        with suppress(CapabilityError):
            client.send("DELETE", f"{GEMINI_URL}/v1beta/{uploaded['name']}", headers=headers)
    if reply["status"] != "completed":
        raise CapabilityError("provider_failed")
    contents = [content for step in reply["steps"] for content in step.get("content") or []]
    words = [
        {
            "text": annotation["text"],
            "start": float(annotation["start_offset"].removesuffix("s")),
            "end": float(annotation["end_offset"].removesuffix("s")),
            "speaker": annotation.get("speaker"),
        }
        for content in contents
        for annotation in content.get("annotations") or []
        if annotation["type"] == "word_info"
    ]
    return GEMINI_MODEL, "".join(content.get("text") or "" for content in contents), words


def starts_new_cue(cue, word):
    return (
        word["speaker"] != cue[-1]["speaker"]
        or word["start"] - cue[-1]["end"] > CUE_SILENCE_SECONDS
        or word["end"] - cue[0]["start"] > CUE_SECONDS
        or len(" ".join(item["text"] for item in [*cue, word])) > CUE_CHARACTERS
    )


def subtitle_time(seconds):
    milliseconds = round(seconds * 1000)
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02},{milliseconds:03}"


def subtitles(words):
    cues = []
    for word in words:
        if not cues or starts_new_cue(cues[-1], word):
            cues.append([])
        cues[-1].append(word)
    several_speakers = len({word["speaker"] for word in words}) > 1
    blocks = []
    for number, cue in enumerate(cues, 1):
        label = f"{cue[0]['speaker']}: " if several_speakers and cue[0]["speaker"] else ""
        line = label + " ".join(word["text"].strip() for word in cue)
        times = f"{subtitle_time(cue[0]['start'])} --> {subtitle_time(cue[-1]['end'])}"
        blocks.append(f"{number}\n{times}\n{line}\n")
    return "\n".join(blocks)


TRANSCRIBERS = {
    "elevenlabs": transcribe_with_elevenlabs,
    "gemini": transcribe_with_gemini,
}


def transcribe_in_cloud(provider, audio_path, language, directory, timeout_seconds):
    try:
        with CloudClient(directory, timeout_seconds) as client:
            model, text, words = TRANSCRIBERS[provider](client, audio_path, language)
    except (KeyError, TypeError, ValueError, AttributeError):
        raise CapabilityError("invalid_provider_response") from None
    if not text.strip():
        raise CapabilityError("no_speech")
    (directory / "transcript.txt").write_text(text)
    (directory / "transcript.json").write_text(json.dumps(words, ensure_ascii=False))
    (directory / "transcript.srt").write_text(subtitles(words))
    return {
        "provider": provider,
        "model": model,
        "text": text,
        "words": "transcript.json",
        "subtitles": "transcript.srt",
        "speakers": sorted({word["speaker"] for word in words if word["speaker"]}),
    }
