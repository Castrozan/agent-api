import fcntl
import os
import secrets
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from media_image.contract import ImageError
from media_image.discovery import LOCAL_SIZES, LOCAL_STEPS, validate_provider_request
from media_image.image_decoder import decode_generated_image

GENERATION_SECONDS = 590


class LocalImageProvider:
    name = "local"
    requires_payment = False

    def __init__(self, engine):
        self.engine = engine

    def preflight(self, request):
        validate_provider_request(self.name, request)
        if not self.engine or not Path(self.engine).is_file():
            raise ImageError("local_runtime_unavailable")

    def generate(self, request, record_submission):
        turn = Path(gettempdir()) / f"media-image-{os.getuid()}.lock"
        with turn.open("w") as queue, TemporaryDirectory(
            prefix="media-image-"
        ) as temporary:
            fcntl.flock(queue, fcntl.LOCK_EX)
            directory = Path(temporary).resolve()
            target = directory / "image.png"
            description = directory / "prompt.txt"
            description.write_text(request.prompt, encoding="utf-8")
            try:
                drawing = subprocess.run(
                    [
                        str(argument)
                        for argument in self.arguments(request, description, target)
                    ],
                    cwd=directory,
                    stdin=subprocess.DEVNULL,
                    stdout=sys.stderr,
                    timeout=GENERATION_SECONDS,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                raise ImageError("provider_timeout") from None
            if drawing.returncode or not target.is_file():
                raise ImageError("local_generation_failed")
            return decode_generated_image(target.read_bytes())

    def arguments(self, request, description, target):
        width, height = LOCAL_SIZES[request.aspect_ratio]
        seed = secrets.randbelow(2**31) if request.seed is None else request.seed
        return [
            self.engine,
            description,
            target,
            seed,
            width,
            height,
            LOCAL_STEPS[request.quality],
        ]
