import json
import os
import re
import subprocess
from pathlib import Path

from agent_api.contract import MAXIMUM_RESULT_BYTES, CapabilityError
from agent_api.files import input_file
from agent_api.providers.credentials import credential, needs_credential
from agent_api.quick_defaults import packaged_speech_model

DEDICATED_CARD = re.compile(r"^ggml_vulkan: (\d+) = .*\| uma: 0 \|", re.MULTILINE)


def tool(name):
    return os.environ.get("AGENT_API_" + name.upper().replace("-", "_"), name)


def tool_failure(arguments, directory):
    program = Path(arguments[0]).name
    lines = (directory / "command.log").read_text(errors="replace").split("\n")
    said = next((line.strip() for line in reversed(lines) if line.strip()), "")
    message = f"{program} could not do this job"
    return CapabilityError("tool_failed", f"{message}: {said[-300:]}" if said else None)


def run_tool(arguments, directory, timeout_seconds):
    output = directory / "command-output.json"
    with output.open("wb") as stream, (directory / "command.log").open("ab") as log:
        try:
            process = subprocess.run(
                arguments,
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=log,
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise CapabilityError("deadline_exceeded") from None
    if process.returncode:
        raise tool_failure(arguments, directory)
    if output.stat().st_size > MAXIMUM_RESULT_BYTES:
        raise CapabilityError("response_too_large")
    return output.read_bytes()


def dedicated_card_arguments():
    listing = subprocess.run(
        [tool("whisper-cli"), "--help"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )
    card = DEDICATED_CARD.search(listing.stderr)
    return ["--device", card[1]] if card else []


def run_whisper(arguments, directory, timeout_seconds):
    command = [tool("whisper-cli"), *arguments]
    try:
        run_tool([*command, *dedicated_card_arguments()], directory, timeout_seconds)
    except CapabilityError as error:
        if str(error) != "tool_failed":
            raise
        run_tool([*command, "--no-gpu"], directory, timeout_seconds)


def hex_error(directory):
    try:
        code = json.loads((directory / "command-output.json").read_bytes())["code"]
    except (ValueError, TypeError, KeyError):
        return CapabilityError("tool_failed")
    return CapabilityError(
        "hex_" + code.replace("-", "_"),
        f"Hex could not transcribe it: {code.replace('-', ' ')}.",
        "Add --provider whisper-cpp to use the other local transcriber.",
    )


def transcribe_with_hex(audio_path, options, directory, timeout_seconds):
    language = options.get("language", "auto")
    choices = [] if language == "auto" else ["--language", language]
    if "model" in options:
        choices += ["--model", options["model"]]
    try:
        reply = run_tool(
            [tool("hex"), "transcribe", "--json", *choices, str(audio_path)],
            directory,
            timeout_seconds,
        )
    except CapabilityError as error:
        if str(error) != "tool_failed":
            raise
        raise hex_error(directory) from None
    text = json.loads(reply)["text"]
    (directory / "transcript.txt").write_text(text)
    return {"provider": "hex", "text": text}


def whisper_choices(options):
    choices = ["--translate"] if options.get("translate") else []
    if "vocabulary" in options:
        choices += ["--prompt", ", ".join(options["vocabulary"])]
        choices.append("--carry-initial-prompt")
    return choices


class ProcessingProvider:
    def preflight(self, request):
        input_file(request.input["path"])
        if needs_credential(request.input.get("provider")):
            credential(request.input["provider"])
        if request.input.get("translate") and "model_path" not in request.input:
            raise CapabilityError("translation_model_required")
        if "model_path" in request.input:
            model = input_file(request.input["model_path"])
            language = request.input.get("language", "auto")
            if ".en." in model.name and language != "en":
                raise CapabilityError("english_model_requires_english")

    def execute(self, request, directory, operation_id):
        path = str(input_file(request.input["path"]))
        if request.capability == "media.probe":
            data = run_tool(
                [
                    tool("ffprobe"),
                    "-v",
                    "error",
                    "-show_format",
                    "-show_streams",
                    "-of",
                    "json",
                    path,
                ],
                directory,
                request.timeout_seconds,
            )
            return json.loads(data)
        if request.capability == "document.convert":
            data = run_tool(
                [
                    tool("pandoc"),
                    "--sandbox",
                    "--from=" + request.input["format"],
                    "--to=gfm",
                    path,
                ],
                directory,
                request.timeout_seconds,
            )
            (directory / "document.md").write_bytes(data)
            return {"artifact": "document.md", "markdown": data.decode("utf-8")}
        audio_path = directory / "audio.wav"
        run_tool(
            [
                tool("ffmpeg"),
                "-nostdin",
                "-v",
                "error",
                "-i",
                path,
                "-map",
                "0:a:0",
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-c:a",
                "pcm_s16le",
                "-threads",
                "2",
                str(audio_path),
            ],
            directory,
            request.timeout_seconds,
        )
        if request.capability == "audio.extract":
            return {"artifact": audio_path.name, "sample_rate": 16000, "channels": 1}
        language = request.input.get("language", "auto")
        provider = request.input["provider"]
        if provider == "hex":
            return transcribe_with_hex(
                audio_path, request.input, directory, request.timeout_seconds
            )
        if needs_credential(provider):
            from agent_api.providers.cloud_transcription import transcribe_in_cloud

            return transcribe_in_cloud(
                provider,
                audio_path,
                request.input,
                directory,
                request.timeout_seconds,
            )
        model_path = (
            str(input_file(request.input["model_path"]))
            if "model_path" in request.input
            else packaged_speech_model()
        )
        prefix = directory / "transcript"
        run_whisper(
            [
                "--model",
                model_path,
                "--file",
                str(audio_path),
                "--threads",
                str(max(2, os.cpu_count() // 2)),
                "--language",
                language,
                "--output-json",
                "--output-txt",
                "--output-srt",
                "--output-file",
                str(prefix),
                "--no-prints",
                *whisper_choices(request.input),
            ],
            directory,
            request.timeout_seconds,
        )
        transcript = prefix.with_suffix(".json")
        if transcript.stat().st_size > MAXIMUM_RESULT_BYTES:
            raise CapabilityError("response_too_large")
        return {
            "provider": "whisper-cpp",
            "transcript": json.loads(transcript.read_bytes()),
            "text": prefix.with_suffix(".txt").read_text(),
            "subtitles": "transcript.srt",
            "model": model_path,
        }
