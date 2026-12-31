import hashlib
import math
import warnings
from pathlib import Path

from PIL import Image, ImageOps

from media_image.contract import (
    MAXIMUM_IMAGE_BYTES,
    SIZE_MULTIPLE,
    ImageError,
    ReferenceImage,
)

REFERENCE_FORMATS = ("PNG", "JPEG", "WEBP")
REFERENCE_PIXELS = 1024 * 1024
MAXIMUM_REFERENCE_SHAPE = 3


def read_reference(path):
    path = Path(path)
    if not path.is_absolute():
        raise ImageError("reference_path_not_absolute")
    try:
        if not path.is_file():
            raise ImageError("reference_unavailable")
        if path.stat().st_size > MAXIMUM_IMAGE_BYTES:
            raise ImageError("reference_too_large")
        content = path.read_bytes()
    except OSError:
        raise ImageError("reference_unavailable") from None
    open_reference(path).close()
    return ReferenceImage(str(path), hashlib.sha256(content).hexdigest())


def open_reference(path):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path, formats=REFERENCE_FORMATS) as picture:
                return flattened(ImageOps.exif_transpose(picture))
    except (
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombWarning,
        Image.DecompressionBombError,
    ):
        raise ImageError("invalid_reference") from None


def flattened(picture):
    if not picture.has_transparency_data:
        return picture.convert("RGB")
    picture = picture.convert("RGBA")
    white = Image.new("RGBA", picture.size, "white")
    return Image.alpha_composite(white, picture).convert("RGB")


def write_references(references, directory):
    written = []
    for index, reference in enumerate(references):
        if read_reference(reference.path) != reference:
            raise ImageError("reference_changed")
        picture = open_reference(reference.path)
        scale = min(1, math.sqrt(REFERENCE_PIXELS / (picture.width * picture.height)))
        if scale < 1:
            picture = picture.resize(
                (
                    max(1, round(picture.width * scale)),
                    max(1, round(picture.height * scale)),
                ),
                Image.Resampling.LANCZOS,
            )
        target = directory / f"reference-{index}.png"
        picture.save(target)
        written.append(target)
    return written


def size_like(reference):
    picture = open_reference(reference.path)
    shape = picture.width / picture.height
    shape = min(MAXIMUM_REFERENCE_SHAPE, max(1 / MAXIMUM_REFERENCE_SHAPE, shape))
    width = math.sqrt(REFERENCE_PIXELS * shape)
    return tuple(
        round(side / SIZE_MULTIPLE) * SIZE_MULTIPLE for side in (width, width / shape)
    )
