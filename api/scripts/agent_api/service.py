import time
from dataclasses import asdict, replace

from agent_api.catalog import describe, named_providers, validate_request
from agent_api.configuration import job_settings, provider_settings
from agent_api.contract import MAXIMUM_RESULT_BYTES, CapabilityError, canonical_json
from agent_api.directives import DirectiveStore
from agent_api.files import file_digest, input_file, write_json
from agent_api.operations import OperationStore
from agent_api.providers.factory import create_provider
from agent_api.quick_defaults import complete_request, packaged_speech_model
from agent_api.runtime import WorkerExecutor


def fingerprint_inputs(request):
    fingerprints = {
        name: file_digest(input_file(request.input[name]))
        for name in ("path", "model_path")
        if name in request.input
    }
    if "references" in request.input:
        fingerprints["references"] = [
            file_digest(input_file(path)) for path in request.input["references"]
        ]
    if (
        request.input.get("provider") == "whisper-cpp"
        and "model_path" not in request.input
    ):
        fingerprints["packaged_model"] = packaged_speech_model()
    return fingerprints


def execution_charge(request):
    names = named_providers(request) or job_settings(request.capability).get(
        "default", []
    )
    paid = any(
        provider_settings(request.capability, name).get("paid") for name in names
    )
    return None if paid else 0


def failure(error):
    if not isinstance(error, CapabilityError):
        error = CapabilityError("execution_interrupted")
    return error.described()


class CapabilityService:
    def __init__(self, state_directory, executor=None):
        self.store = OperationStore(state_directory)
        self.executor = executor or WorkerExecutor()

    def run(self, operation_id, request):
        validate_request(request)
        request = complete_request(self.directed(request))
        fingerprints = fingerprint_inputs(request)
        replay = self.replay(operation_id, request, fingerprints)
        if replay is not None:
            return replay
        entry = validate_request(request)
        create_provider(entry["provider"]).preflight(request)
        replay = self.store.claim(operation_id, request, fingerprints)
        if replay is not None:
            return replay
        return self.execute_claimed(operation_id, request, fingerprints)

    def directed(self, request):
        directive = describe(request.capability).get("directive")
        if directive is None:
            return request
        if any(
            name in request.input
            for name in (directive["input"], *directive.get("unless", []))
        ):
            return request
        target = DirectiveStore(self.store.state_directory).target(directive["id"])
        return replace(request, input={**request.input, directive["input"]: target})

    def replay(self, operation_id, request, fingerprints):
        try:
            self.store.inspect(operation_id)
        except CapabilityError as error:
            if str(error) != "operation_not_found":
                raise
            return None
        return self.store.claim(operation_id, request, fingerprints)

    def execute_claimed(self, operation_id, request, fingerprints):
        directory = self.store.directory(operation_id)
        started = time.monotonic()
        try:
            write_json(
                directory / "request.json",
                {
                    "operation_id": operation_id,
                    "request": asdict(request),
                    "input_fingerprints": fingerprints,
                },
            )
            result = self.executor.execute(directory, request.timeout_seconds)
            if len(canonical_json(result)) > MAXIMUM_RESULT_BYTES - 1024:
                raise CapabilityError("response_too_large")
            if fingerprint_inputs(request) != fingerprints:
                raise CapabilityError("input_changed")
            return self.store.finish(
                operation_id,
                "succeeded",
                {
                    "output": result,
                    "elapsed_seconds": time.monotonic() - started,
                    "charge_usd": execution_charge(request),
                },
            )
        except BaseException as error:
            self.store.finish(
                operation_id,
                "failed",
                {**failure(error), "charge_usd": None},
            )
            raise
