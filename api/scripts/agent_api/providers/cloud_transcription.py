import json
import time
from contextlib import suppress

import httpx

from agent_api.contract import CapabilityError
from agent_api.providers.credentials import credential
from agent_api.providers.network import response_failure

ELEVENLABS_URL = "https://api.elevenlabs.io/v1/speech-to-text"
GEMINI_URL = "https://generativelanguage.googleapis.com"
GEMINI_MODEL = "gemini-transcribe-1"
GEMINI_SPEAKER_LIMIT_SECONDS = 15 * 60
WAV_BYTES_PER_SECOND = 32000
CUE_SECONDS = 6
CUE_CHARACTERS = 84
CUE_SILENCE_SECONDS = 0.8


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


def elevenlabs_fields(options):
    fields = {
        "model_id": options.get("model", "scribe_v3"),
        "timestamps_granularity": "word",
        "diarize": "true",
        "tag_audio_events": str(options.get("audio_events", False)).lower(),
    }
    if options.get("language", "auto") != "auto":
        fields["language_code"] = options["language"]
    if options.get("clean"):
        fields["no_verbatim"] = "true"
    for name, field in (
        ("other_languages", "secondary_language_codes"),
        ("vocabulary", "keyterms"),
        ("speakers", "num_speakers"),
        ("numbers", "numbers_format"),
        ("instructions", "transcript_edit"),
        ("seed", "seed"),
    ):
        if name in options:
            fields[field] = options[name]
    labels = {"names": "infer_speaker_names", "roles": "detect_speaker_roles"}
    if options.get("label_speakers") in labels:
        fields[labels[options["label_speakers"]]] = "true"
    hidden = options.get("redact", [])
    found = [*options.get("entities", []), *hidden]
    if found:
        fields["entity_detection"] = list(dict.fromkeys(found))
    if hidden:
        fields["entity_redaction"] = hidden
    return fields


def transcribe_with_elevenlabs(client, audio_path, options):
    fields = elevenlabs_fields(options)
    with audio_path.open("rb") as audio:
        reply = client.transcribe(
            ELEVENLABS_URL,
            headers={"xi-api-key": credential("elevenlabs")},
            data=fields,
            files={"file": (audio_path.name, audio, "audio/wav")},
        )
    kinds = ("word", "audio_event") if options.get("audio_events") else ("word",)
    names = reply.get("speaker_names") or {}
    words = [
        {
            "text": word["text"],
            "start": word["start"],
            "end": word["end"],
            "speaker": names.get(word.get("speaker_id"), word.get("speaker_id")),
        }
        for word in reply["words"]
        if word["type"] in kinds
    ]
    extras = {
        name: reply[name]
        for name in ("edited_transcript", "entities")
        if reply.get(name) is not None
    }
    return fields["model_id"], reply["text"], words, extras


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


def gemini_mode(audio_path, options):
    if "source_text" in options:
        return {"type": "smart", "source_text": options["source_text"]}
    if options.get("clean"):
        return {"type": "smart"}
    mode = {"type": "verbatim", "timestamp_granularities": ["word"]}
    if audio_path.stat().st_size / WAV_BYTES_PER_SECOND <= GEMINI_SPEAKER_LIMIT_SECONDS:
        mode["diarization_mode"] = "speaker"
    return mode


def gemini_settings(audio_path, options):
    language = options.get("language", "auto")
    languages = [] if language == "auto" else [language]
    settings = {
        "language_codes": [*languages, *options.get("other_languages", [])],
        "mode": gemini_mode(audio_path, options),
    }
    if "vocabulary" in options:
        settings["custom_vocabulary"] = options["vocabulary"]
    return settings


def transcribe_with_gemini(client, audio_path, options):
    headers = {"x-goog-api-key": credential("gemini")}
    uploaded = upload_to_gemini(client, audio_path, headers)
    try:
        reply = client.transcribe(
            GEMINI_URL + "/v1beta/interactions",
            headers=headers,
            json={
                "model": GEMINI_MODEL,
                "store": False,
                "input": [
                    {"type": "audio", "uri": uploaded["uri"], "mime_type": "audio/wav"}
                ],
                "generation_config": {
                    "transcription_config": gemini_settings(audio_path, options)
                },
            },
        )
    finally:
        with suppress(CapabilityError):
            client.send(
                "DELETE", f"{GEMINI_URL}/v1beta/{uploaded['name']}", headers=headers
            )
    if reply["status"] != "completed":
        raise CapabilityError("provider_failed")
    contents = [
        content for step in reply["steps"] for content in step.get("content") or []
    ]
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
    return (
        GEMINI_MODEL,
        "".join(content.get("text") or "" for content in contents),
        words,
        {},
    )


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
        label = (
            f"{cue[0]['speaker']}: " if several_speakers and cue[0]["speaker"] else ""
        )
        line = label + " ".join(word["text"].strip() for word in cue)
        times = f"{subtitle_time(cue[0]['start'])} --> {subtitle_time(cue[-1]['end'])}"
        blocks.append(f"{number}\n{times}\n{line}\n")
    return "\n".join(blocks)


TRANSCRIBERS = {
    "elevenlabs": transcribe_with_elevenlabs,
    "gemini": transcribe_with_gemini,
}


def transcribe_in_cloud(provider, audio_path, options, directory, timeout_seconds):
    try:
        with CloudClient(directory, timeout_seconds) as client:
            model, text, words, extras = TRANSCRIBERS[provider](
                client, audio_path, options
            )
    except (KeyError, TypeError, ValueError, AttributeError):
        raise CapabilityError("invalid_provider_response") from None
    if not text.strip():
        raise CapabilityError("no_speech")
    (directory / "transcript.txt").write_text(text)
    answer = {"provider": provider, "model": model, "text": text, **extras}
    if not words:
        return answer
    (directory / "transcript.json").write_text(json.dumps(words, ensure_ascii=False))
    (directory / "transcript.srt").write_text(subtitles(words))
    return {
        **answer,
        "words": "transcript.json",
        "subtitles": "transcript.srt",
        "speakers": sorted({word["speaker"] for word in words if word["speaker"]}),
    }
