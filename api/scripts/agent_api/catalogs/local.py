def object_schema(properties, required):
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


def text(maximum=4096):
    return {"type": "string", "minLength": 1, "maxLength": maximum}


def capability(identifier, provider, description, input_schema, payment="none"):
    return {
        "id": identifier,
        "provider": provider,
        "description": description,
        "payment": payment,
        "input_schema": input_schema,
    }


def local_capabilities():
    return [
        capability(
            "web.crawl",
            "scrapy",
            "Crawl one origin without a browser; retain Markdown and optional CSS-extracted records as JSONL.",
            object_schema(
                {
                    "url": text(),
                    "max_pages": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 50,
                        "default": 10,
                    },
                    "max_depth": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 5,
                        "default": 2,
                    },
                    "extraction": object_schema(
                        {
                            "item_selector": text(500),
                            "fields": {
                                "type": "object",
                                "minProperties": 1,
                                "maxProperties": 20,
                                "propertyNames": {
                                    "pattern": "^[a-zA-Z][a-zA-Z0-9_]{0,63}$"
                                },
                                "additionalProperties": text(500),
                            },
                        },
                        ["item_selector", "fields"],
                    ),
                },
                ["url"],
            ),
        ),
        capability(
            "web.extract",
            "trafilatura",
            "Fetch a page and extract its main text and links without a browser.",
            object_schema({"url": text()}, ["url"]),
        ),
        capability(
            "web.download",
            "http",
            "Download one HTTP resource into a retained private artifact, up to 512 MiB.",
            object_schema({"url": text()}, ["url"]),
        ),
        capability(
            "download.metadata",
            "yt-dlp",
            "Inspect one supported media URL without downloading its media.",
            object_schema({"url": text()}, ["url"]),
        ),
        capability(
            "download.media",
            "yt-dlp",
            "Download one video or audio URL, up to 1080 pixels high unless max_height says otherwise; no playlists.",
            object_schema(
                {
                    "url": text(),
                    "audio_only": {"type": "boolean"},
                    "max_height": {"type": "integer", "minimum": 144, "maximum": 4320, "default": 1080},
                },
                ["url"],
            ),
        ),
        capability(
            "download.subtitles",
            "yt-dlp",
            "Get the subtitles or automatic captions of one video URL as text and VTT, without the video.",
            object_schema({"url": text(), "language": {**text(20), "default": "en"}}, ["url"]),
        ),
        capability(
            "media.probe",
            "ffmpeg",
            "Inspect local audio or video streams and duration.",
            object_schema({"path": text()}, ["path"]),
        ),
        capability(
            "audio.extract",
            "ffmpeg",
            "Convert local media into mono 16 kHz PCM WAV for transcription.",
            object_schema({"path": text()}, ["path"]),
        ),
        capability(
            "audio.transcribe",
            "hex",
            "Transcribe local audio/video into text; only path is needed. Hex is used where it is installed; "
            "whisper-cpp also writes timed JSON and SRT subtitles; elevenlabs and gemini are paid cloud services that "
            "add speaker labels. Raise the timeout, at most 600 seconds, for over an hour of speech, or over three "
            "minutes without a graphics card.",
            object_schema(
                {
                    "path": text(),
                    "provider": {"enum": ["hex", "whisper-cpp", "elevenlabs", "gemini"]},
                    "model_path": text(),
                    "language": text(20),
                },
                ["path"],
            ),
            "transcription_provider",
        ),
        capability(
            "document.convert",
            "pandoc",
            "Convert a local document to GitHub Markdown using Pandoc's sandbox.",
            object_schema(
                {
                    "path": text(),
                    "format": {
                        "enum": [
                            "docx",
                            "epub",
                            "html",
                            "markdown",
                            "rst",
                            "org",
                            "latex",
                        ]
                    },
                },
                ["path", "format"],
            ),
        ),
    ]
