import fcntl
import os
import secrets
import subprocess
import sys
import time
from glob import glob
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from media_image.contract import ImageError
from media_image.discovery import (
    DEFAULT_ASPECT_RATIO,
    LOCAL_SIZES,
    LOCAL_STEPS,
    validate_provider_request,
)
from media_image.image_decoder import decode_generated_image
from media_image.references import size_like, write_references

GENERATION_SECONDS = 1700
DRAWING_ATTEMPTS = 2
CARD_LOCK_OF_THE_VIDEO_KIT = Path.home() / ".cache/anime-kit/card.lock"


def lock_for_drawing():
    if CARD_LOCK_OF_THE_VIDEO_KIT.is_file() and not a_caller_has_open(
        CARD_LOCK_OF_THE_VIDEO_KIT
    ):
        return CARD_LOCK_OF_THE_VIDEO_KIT
    return Path(gettempdir()) / f"media-image-{os.getuid()}.lock"


def a_caller_has_open(file):
    process = os.getppid()
    while process:
        descriptors = glob(f"/proc/{process}/fd/*")
        if os.path.realpath(file) in map(os.path.realpath, descriptors):
            return True
        process = parent_of(process)
    return False


def parent_of(process):
    try:
        status = Path(f"/proc/{process}/status").read_text()
    except OSError:
        return 0
    return int(status.split("PPid:")[1].split()[0])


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
        with (
            lock_for_drawing().open("w") as queue,
            TemporaryDirectory(prefix="media-image-") as temporary,
        ):
            fcntl.flock(queue, fcntl.LOCK_EX)
            directory = Path(temporary).resolve()
            target = directory / "image.png"
            description = directory / "prompt.txt"
            description.write_text(request.prompt, encoding="utf-8")
            references = write_references(request.references, directory)
            deadline = time.monotonic() + GENERATION_SECONDS
            for _ in range(DRAWING_ATTEMPTS):
                try:
                    drawing = subprocess.run(
                        [
                            str(argument)
                            for argument in self.arguments(
                                request, description, target, references
                            )
                        ],
                        cwd=directory,
                        stdin=subprocess.DEVNULL,
                        stdout=sys.stderr,
                        timeout=deadline - time.monotonic(),
                        check=False,
                    )
                except subprocess.TimeoutExpired:
                    raise ImageError("provider_timeout") from None
                if drawing.returncode == 0 and target.is_file():
                    return decode_generated_image(target.read_bytes())
            raise ImageError("local_generation_failed")

    def size(self, request):
        if request.width is not None:
            return request.width, request.height
        if request.aspect_ratio is None and request.references:
            return size_like(request.references[0])
        return LOCAL_SIZES[request.aspect_ratio or DEFAULT_ASPECT_RATIO]

    def arguments(self, request, description, target, references):
        width, height = self.size(request)
        seed = secrets.randbelow(2**31) if request.seed is None else request.seed
        return [
            self.engine,
            description,
            target,
            seed,
            width,
            height,
            LOCAL_STEPS[request.quality],
            *references,
        ]
