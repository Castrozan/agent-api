import json
import uuid
from dataclasses import asdict, dataclass
from typing import Protocol
from urllib.parse import urlsplit

from agent_api.explanations import explain

MAXIMUM_REQUEST_BYTES = 64 * 1024
MAXIMUM_RESULT_BYTES = 4 * 1024 * 1024
MAXIMUM_ARTIFACT_BYTES = 512 * 1024 * 1024


class CapabilityError(Exception):
    def __init__(self, code, message=None, next_step=None, accepts=None):
        super().__init__(code)
        self.message = message
        self.next_step = next_step
        self.accepts = accepts

    def described(self):
        message, next_step = explain(str(self))
        described = {
            "error": str(self),
            "message": self.message or message,
            "next": self.next_step or next_step,
        }
        if self.accepts:
            described["accepts"] = self.accepts
        return described


def canonical_json(value):
    try:
        return json.dumps(value, sort_keys=True, allow_nan=False).encode()
    except (ValueError, TypeError):
        raise CapabilityError("invalid_json") from None


def validate_operation_id(operation_id):
    try:
        if str(uuid.UUID(operation_id)) != operation_id:
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise CapabilityError("invalid_operation_id") from None


def validate_url(url):
    try:
        parsed = urlsplit(url)
        validate_url_authority(parsed)
    except (ValueError, TypeError):
        raise CapabilityError("invalid_url") from None
    if len(url) > 4096 or any(ord(character) <= 32 for character in url):
        raise CapabilityError("invalid_url")
    return url


def validate_url_authority(parsed):
    valid = (
        parsed.scheme in ("http", "https"),
        bool(parsed.hostname),
        parsed.username is None,
        parsed.password is None,
    )
    if not all(valid):
        raise ValueError
    if parsed.port == 0:
        raise ValueError


DEFAULT_TIMEOUT_SECONDS = 180
MAXIMUM_TIMEOUT_SECONDS = 600
SLOW_CAPABILITIES = {
    "image.generate": 1800,
    "movie.generate": 3600,
    "agent.run": 3600,
    "agent.swarm": 3600,
}
MAXIMUM_LONG_TIMEOUT_SECONDS = 86400
LONG_CAPABILITIES = ("agent.run", "agent.swarm", "image.generate", "movie.generate")


def maximum_timeout(capability):
    if capability in LONG_CAPABILITIES:
        return MAXIMUM_LONG_TIMEOUT_SECONDS
    return MAXIMUM_TIMEOUT_SECONDS


def validate_request_controls(capability, timeout_seconds):
    if not isinstance(capability, str):
        raise CapabilityError("invalid_capability")
    if not 1 <= len(capability) <= 100:
        raise CapabilityError("invalid_capability")
    if type(timeout_seconds) is not int:
        raise CapabilityError("invalid_deadline")
    if not 1 <= timeout_seconds <= maximum_timeout(capability):
        raise CapabilityError("invalid_deadline")


@dataclass(frozen=True)
class OperationRequest:
    capability: str
    input: dict
    timeout_seconds: int | None = None
    allow_paid: bool = False

    def __post_init__(self):
        if self.timeout_seconds is None:
            object.__setattr__(
                self,
                "timeout_seconds",
                SLOW_CAPABILITIES.get(self.capability, DEFAULT_TIMEOUT_SECONDS),
            )
        validate_request_controls(self.capability, self.timeout_seconds)
        if not isinstance(self.input, dict):
            raise CapabilityError("invalid_input")
        if type(self.allow_paid) is not bool:
            raise CapabilityError("invalid_payment_permission")
        if len(canonical_json(asdict(self))) > MAXIMUM_REQUEST_BYTES:
            raise CapabilityError("request_too_large")


class CapabilityProvider(Protocol):
    def preflight(self, request: OperationRequest) -> None: ...

    def execute(
        self, request: OperationRequest, directory, operation_id: str
    ) -> dict: ...
