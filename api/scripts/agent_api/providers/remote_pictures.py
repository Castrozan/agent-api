from pathlib import Path

from agent_api.contract import CapabilityError
from agent_api.files import file_digest
from agent_api.providers.host_transport import host_command, run_on_host
from agent_api.providers.remote_operation import (
    UNREACHED,
    RemoteOperation,
    patiently,
)

MEMORY_MEGABYTES = 10240
CPU_PERCENT = 400


class RemotePicture(RemoteOperation):
    failure = "media_operation_failed"
    seconds_to_reach_host = 0

    def references(self):
        return self.request.input.get("references", [])

    def limits(self):
        return MEMORY_MEGABYTES, CPU_PERCENT

    def files(self):
        return {
            f"reference-{number}{Path(path).suffix}": path
            for number, path in enumerate(self.references())
        }

    def remote_input(self):
        copies = {"references": list(self.files())} if self.references() else {}
        return {**self.request.input, **copies}

    def run(self):
        try:
            output = super().run()
            image = patiently(lambda: self.fetch(output["image"]))
        except CapabilityError as error:
            if str(error) not in UNREACHED:
                raise
            raise CapabilityError(
                str(error), error.message, "Try again, or leave out --provider."
            ) from None
        return {
            **{name: output[name] for name in output if name != "receipt_path"},
            "host": self.entry["name"],
            "image": image,
            "request": {
                **output["request"],
                "references": [
                    {**reference, "path": path}
                    for reference, path in zip(
                        output["request"]["references"], self.references(), strict=True
                    )
                ],
            },
        }

    def fetch(self, image):
        target = self.directory / "image.png"
        with target.open("wb") as stream:
            run_on_host(
                host_command(self.entry, ["cat", image["gateway_path"]]), stdout=stream
            )
        if file_digest(target) != image["sha256"]:
            raise CapabilityError("artifact_changed")
        return {**image, "path": str(target), "gateway_path": str(target)}
