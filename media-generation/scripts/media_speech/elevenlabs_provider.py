import base64
import http.client
import json
import urllib.error
import urllib.parse
import urllib.request
from media_speech.delivery import speech_model_capabilities

from media_speech.elevenlabs_alignment import normalize_trailing_separators

from media_speech.contract import (
    CharacterAlignment,
    SpeechError,
    SpeechRequest,
    SynthesizedSpeech,
)
from media_speech.discovery import (
    SpeechCapabilities,
    SpeechVoice,
    SpeechVoicePage,
    VoiceQuery,
)


API_BASE_URL = "https://api.elevenlabs.io"
USER_AGENT = "agent-api-media-speech"


class ProviderHttpError(Exception):
    def __init__(self, status_code):
        super().__init__(status_code)
        self.status_code = status_code


def request_provider(api_key, method, path, timeout, query=None, body=None):
    url = API_BASE_URL + path
    if query:
        url += "?" + urllib.parse.urlencode(query)
    headers = {"xi-api-key": api_key, "User-Agent": USER_AGENT}
    data = None
    if body is not None:
        headers["content-type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        return urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        status_code = error.code
        error.close()
        raise ProviderHttpError(status_code) from None
    except (urllib.error.URLError, OSError, http.client.HTTPException):
        raise SpeechError("provider_unavailable") from None


def validate_voice_search_response(response):
    if not isinstance(response["has_more"], bool) or not isinstance(
        response["voices"], list
    ):
        raise SpeechError("invalid_provider_response")
    if response["has_more"]:
        if not response["next_page_token"]:
            raise SpeechError("invalid_provider_response")
        VoiceQuery(page_token=response["next_page_token"])


def build_voice_page(response):
    validate_voice_search_response(response)
    return SpeechVoicePage(
        tuple(
            SpeechVoice(
                voice["voice_id"],
                voice.get("name") or voice["voice_id"],
                preview_url=voice.get("preview_url"),
            )
            for voice in response["voices"]
        ),
        response["next_page_token"] if response["has_more"] else None,
    )


class ElevenLabsSpeechProvider:
    name = "elevenlabs"
    model = "eleven_multilingual_v2"
    requires_payment = True

    @classmethod
    def describe(cls):
        return SpeechCapabilities(
            cls.name,
            cls.model,
            "cloud",
            cls.requires_payment,
            True,
            "character",
            False,
            "account",
        )

    def __init__(self, api_key: str | None, model=None):
        self.api_key = api_key
        self.model = model or type(self).model

    def preflight(self, request: SpeechRequest):
        if self.model not in {
            capability["model"] for capability in speech_model_capabilities(self.name)
        }:
            raise SpeechError("unsupported_model")
        if not self.api_key:
            raise SpeechError("missing_credentials")

    def list_voices(self, query: VoiceQuery):
        if not self.api_key:
            raise SpeechError("missing_credentials")
        try:
            response = request_provider(
                self.api_key,
                "GET",
                "/v2/voices",
                30,
                query={
                    key: value
                    for key, value in (
                        ("next_page_token", query.page_token),
                        ("page_size", query.page_size),
                        ("search", query.search),
                    )
                    if value is not None
                },
            )
            try:
                return build_voice_page(json.load(response))
            finally:
                response.close()
        except ProviderHttpError as error:
            categories = {
                401: "authentication_failed",
                403: "permission_denied",
                429: "rate_limited",
            }
            raise SpeechError(
                categories.get(error.status_code, "provider_failed")
            ) from None
        except (ValueError, AttributeError, TypeError, KeyError, SpeechError):
            raise SpeechError("invalid_provider_response") from None

    def synthesize(self, request: SpeechRequest):
        try:
            response = request_provider(
                self.api_key,
                "POST",
                "/v1/text-to-speech/"
                + urllib.parse.quote(request.voice, safe="")
                + "/with-timestamps",
                120,
                query={"output_format": "pcm_24000"},
                body={
                    "text": request.text,
                    "model_id": self.model,
                    "language_code": request.language.split("-")[0],
                },
            )
        except ProviderHttpError as error:
            categories = {
                401: "authentication_failed",
                402: "insufficient_balance",
                403: "permission_denied",
                422: "provider_rejected_request",
                429: "rate_limited",
            }
            raise SpeechError(
                categories.get(error.status_code, "provider_failed")
            ) from None
        try:
            data = json.load(response)
            pcm_audio = base64.b64decode(data["audio_base64"], validate=True)
            alignment = None
            if data.get("alignment") is not None:
                alignment = CharacterAlignment(
                    tuple(data["alignment"]["characters"]),
                    tuple(data["alignment"]["character_start_times_seconds"]),
                    tuple(data["alignment"]["character_end_times_seconds"]),
                )
            alignment, adjustments = normalize_trailing_separators(
                alignment, len(pcm_audio) / (24000 * 2)
            )
            character_cost = response.headers.get("character-cost")
            billed_characters = None
            if character_cost is not None:
                try:
                    billed_characters = int(character_cost)
                except ValueError:
                    raise SpeechError("invalid_usage") from None
                if billed_characters < 0:
                    raise SpeechError("invalid_usage")
            return SynthesizedSpeech(
                pcm_audio,
                24000,
                alignment,
                response.headers.get("request-id"),
                billed_characters,
                adjustments,
            )
        except (ValueError, AttributeError, TypeError, KeyError):
            raise SpeechError("invalid_provider_response") from None
        finally:
            response.close()
