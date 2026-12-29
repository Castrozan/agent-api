import re

from agent_api.contract import MAXIMUM_ARTIFACT_BYTES, CapabilityError, validate_url
from agent_api.providers.subtitles import choose_track, spoken_text

REFUSED_BY_SITE = re.compile(
    r"HTTP ?Error (?:401|403|429)\b|--cookies|captcha|rate-limited|being blocked",
    re.IGNORECASE,
)


def failure_name(error):
    return "download_refused" if REFUSED_BY_SITE.search(str(error)) else "download_failed"


def check_download_progress(progress):
    if progress.get("downloaded_bytes", 0) > MAXIMUM_ARTIFACT_BYTES:
        raise CapabilityError("artifact_too_large")


def media_format(chosen):
    if chosen.get("audio_only"):
        return "bestaudio/best"
    height = chosen.get("max_height", 1080)
    return f"bv*[height<={height}]+ba/b[height<={height}]/b"


def download_options(request, directory):
    return {
        "noplaylist": True,
        "playlist_items": "1",
        "lazy_playlist": True,
        "extract_flat": "in_playlist",
        "quiet": True,
        "noprogress": True,
        "no_warnings": True,
        "retries": 0,
        "fragment_retries": 0,
        "skip_unavailable_fragments": False,
        "extractor_retries": 0,
        "socket_timeout": min(request.timeout_seconds, 30),
        "max_filesize": MAXIMUM_ARTIFACT_BYTES,
        "concurrent_fragment_downloads": 1,
        "outtmpl": str(directory / "media.%(ext)s"),
        "progress_hooks": [check_download_progress],
        "format": media_format(request.input),
        "format_sort": ["res", "vcodec:h264", "acodec:aac"],
        "merge_output_format": "mp4/mkv",
    }


def require_single_media(info):
    if not isinstance(info, dict) or not info:
        raise CapabilityError("single_media_required")
    if info.get("_type") in ("playlist", "multi_video") or "entries" in info:
        raise CapabilityError("single_media_required")


def downloaded_artifact(directory):
    artifacts = [
        path
        for path in directory.glob("media.*")
        if path.is_file() and path.suffix != ".part"
    ]
    if len(artifacts) != 1:
        raise CapabilityError("download_incomplete")
    return artifacts[0].name


def describe_download(info, request, directory):
    require_single_media(info)
    result = {
        key: info.get(key)
        for key in ("id", "title", "duration", "webpage_url", "extractor", "ext")
    }
    if request.capability == "download.media":
        result["artifact"] = downloaded_artifact(directory)
    return result


def download_subtitles(downloader, info, request, directory):
    require_single_media(info)
    track, automatic = choose_track(info, request.input.get("language", "en"))
    downloader.params.update(
        skip_download=True,
        writesubtitles=not automatic,
        writeautomaticsub=automatic,
        subtitleslangs=[track],
        subtitlesformat="vtt",
    )
    downloader.process_ie_result(info, download=True)
    artifact = downloaded_artifact(directory)
    return {
        "language": track,
        "automatic": automatic,
        "text": spoken_text((directory / artifact).read_text()),
        "artifact": artifact,
    }


class DownloadProvider:
    def preflight(self, request):
        validate_url(request.input["url"])

    def execute(self, request, directory, operation_id):
        from yt_dlp import YoutubeDL
        from yt_dlp.utils import DownloadError

        try:
            with YoutubeDL(download_options(request, directory)) as downloader:
                info = downloader.extract_info(
                    request.input["url"],
                    download=request.capability == "download.media",
                )
                if request.capability == "download.subtitles":
                    return download_subtitles(downloader, info, request, directory)
                return describe_download(info, request, directory)
        except DownloadError as error:
            raise CapabilityError(failure_name(error)) from None
