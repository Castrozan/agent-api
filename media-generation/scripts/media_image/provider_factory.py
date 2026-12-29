import os

from media_image.contract import ImageError
from media_image.local_provider import LocalImageProvider


def create_image_provider(provider_name):
    if provider_name == "local":
        return LocalImageProvider(os.environ.get("MEDIA_IMAGE_ENGINE"))
    raise ImageError("unsupported_provider")
