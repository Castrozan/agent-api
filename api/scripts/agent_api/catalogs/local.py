def object_schema(properties, required):
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


def about(description, schema):
    return {**schema, "description": description}


def text(maximum=4096):
    return {"type": "string", "minLength": 1, "maxLength": maximum}


def path():
    return {**text(), "format": "path"}


def capability(
    identifier, example, provider, description, input_schema, payment="none"
):
    return {
        "id": identifier,
        "provider": provider,
        "description": description,
        "payment": payment,
        "example": f"agent-api run {identifier} {example}".rstrip(),
        "input_schema": input_schema,
    }


def local_capabilities():
    return [
        capability(
            "web.crawl",
            "https://docs.scrapy.org/en/2.13/ --max-pages 5",
            "scrapy",
            "Crawl one origin without a browser; retain Markdown and optional CSS-extracted records as JSONL.",
            object_schema(
                {
                    "url": about("Complete http or https address.", text()),
                    "max_pages": about(
                        "Most pages to read.",
                        {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 50,
                            "default": 10,
                        },
                    ),
                    "max_depth": about(
                        "Links to follow below the first page.",
                        {
                            "type": "integer",
                            "minimum": 0,
                            "maximum": 5,
                            "default": 2,
                        },
                    ),
                    "extraction": object_schema(
                        {
                            "item_selector": about(
                                "CSS selector of one record.", text(500)
                            ),
                            "fields": about(
                                "CSS expression for each named value.",
                                {
                                    "type": "object",
                                    "minProperties": 1,
                                    "maxProperties": 20,
                                    "propertyNames": {
                                        "pattern": "^[a-zA-Z][a-zA-Z0-9_]{0,63}$"
                                    },
                                    "additionalProperties": text(500),
                                },
                            ),
                        },
                        ["item_selector", "fields"],
                    ),
                },
                ["url"],
            ),
        ),
        capability(
            "web.extract",
            "https://docs.python.org/3/tutorial/",
            "trafilatura",
            "Fetch a page and extract its main text and links without a browser.",
            object_schema(
                {"url": about("Complete http or https address.", text())}, ["url"]
            ),
        ),
        capability(
            "web.download",
            "https://example.com/file.zip",
            "http",
            "Download one HTTP resource into a retained private artifact, up to 512 MiB.",
            object_schema(
                {"url": about("Complete http or https address.", text())}, ["url"]
            ),
        ),
        capability(
            "download.metadata",
            "'https://www.youtube.com/watch?v=VIDEO'",
            "yt-dlp",
            "Inspect one supported media URL without downloading its media.",
            object_schema(
                {"url": about("Complete http or https address.", text())}, ["url"]
            ),
        ),
        capability(
            "download.media",
            "'https://www.youtube.com/watch?v=VIDEO' --max-height 720",
            "yt-dlp",
            "Download one video or audio URL, up to 1080 pixels high unless max_height says otherwise; no playlists.",
            object_schema(
                {
                    "url": about("Complete http or https address.", text()),
                    "audio_only": about(
                        "Take the sound without the picture.", {"type": "boolean"}
                    ),
                    "max_height": about(
                        "Largest picture height in pixels.",
                        {
                            "type": "integer",
                            "minimum": 144,
                            "maximum": 4320,
                            "default": 1080,
                        },
                    ),
                },
                ["url"],
            ),
        ),
        capability(
            "download.subtitles",
            "'https://www.youtube.com/watch?v=VIDEO' --language pt",
            "yt-dlp",
            "Get the subtitles or automatic captions of one video URL as text and VTT, without the video.",
            object_schema(
                {
                    "url": about("Complete http or https address.", text()),
                    "language": about("Language code.", {**text(20), "default": "en"}),
                },
                ["url"],
            ),
        ),
        capability(
            "media.probe",
            "recording.mp4",
            "ffmpeg",
            "Inspect local audio or video streams and duration.",
            object_schema({"path": about("Local file.", path())}, ["path"]),
        ),
        capability(
            "audio.extract",
            "recording.mp4",
            "ffmpeg",
            "Convert local media into mono 16 kHz PCM WAV for transcription.",
            object_schema({"path": about("Local file.", path())}, ["path"]),
        ),
        capability(
            "audio.transcribe",
            "recording.mp4",
            "hex",
            "Transcribe local audio/video into text; only path is needed. Hex is used where it is installed; "
            "whisper-cpp also writes timed JSON and SRT subtitles; gemini (free tier) and elevenlabs (paid) are cloud services that "
            "add speaker labels. Raise the timeout, at most 600 seconds, for over an hour of speech, or over three "
            "minutes without a graphics card.",
            object_schema(
                {
                    "path": about("Local file.", path()),
                    "provider": about(
                        "Leave out for the free local one. gemini has a free tier; elevenlabs is paid.",
                        {"enum": ["hex", "whisper-cpp", "elevenlabs", "gemini"]},
                    ),
                    "model_path": about("Whisper model file, for whisper-cpp.", path()),
                    "language": about(
                        "Spoken language code; found by itself when left out.", text(20)
                    ),
                },
                ["path"],
            ),
            "transcription_provider",
        ),
        capability(
            "document.convert",
            "report.docx docx",
            "pandoc",
            "Convert a local document to GitHub Markdown using Pandoc's sandbox.",
            object_schema(
                {
                    "path": about("Local file.", path()),
                    "format": about(
                        "Format of the document.",
                        {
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
                    ),
                },
                ["path", "format"],
            ),
        ),
    ]
