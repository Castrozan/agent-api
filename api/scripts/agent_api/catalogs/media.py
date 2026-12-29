from agent_api.catalogs.local import about, capability, object_schema, text


def media_capabilities():
    return [
        capability(
            "image.generate",
            'openai MODEL "a red kite over a harbour" 1:1 high --allow-paid',
            "media",
            "Generate one image as PNG through media-image, on the paid OpenAI account.",
            object_schema(
                {
                    "provider": {"enum": ["openai"]},
                    "model": text(100),
                    "prompt": text(8000),
                    "aspect_ratio": {"enum": ["1:1", "2:3", "3:2", "9:16", "16:9"]},
                    "quality": text(20),
                    "seed": {"type": "integer", "minimum": 0, "maximum": 2147483647},
                },
                ["provider", "model", "prompt", "aspect_ratio", "quality"],
            ),
            "provider_plan",
        ),
        capability(
            "speech.generate",
            '"The meeting starts at noon"',
            "media",
            "Speak a voice line or narration: only text is needed for a free local Kokoro voice; ElevenLabs is the "
            "paid cloud voice.",
            object_schema(
                {
                    "provider": about(
                        "Leave out for the free local voice. elevenlabs is paid.",
                        {"enum": ["kokoro", "elevenlabs"]},
                    ),
                    "model": text(100),
                    "text": about("What to say.", text(4000)),
                    "voice": about(
                        "Voice name from media.providers speech.", text(100)
                    ),
                    "language": about(
                        "Language of the text; en-us when left out.",
                        {"enum": ["pt-br", "en-us"]},
                    ),
                    "directions": about("How to say it; elevenlabs only.", text(1000)),
                },
                ["text"],
            ),
            "speech_provider",
        ),
        capability(
            "movie.generate",
            "--input-file movie.json",
            "media",
            "Assemble explicit generated image and narration scenes through media-movie; inspect schema first.",
            object_schema(
                {
                    "request": about(
                        "The whole scene or recipe as JSON.", {"type": "object"}
                    )
                },
                ["request"],
            ),
            "provider_plan",
        ),
        capability(
            "video.render",
            "--input-file video.json",
            "media",
            "Render a trusted registered native recipe through media-video.",
            object_schema(
                {
                    "request": about(
                        "The whole scene or recipe as JSON.", {"type": "object"}
                    )
                },
                ["request"],
            ),
        ),
        capability(
            "film.guide",
            "story",
            "film",
            "Make a great film, promo, launch video, showreel or animated explainer from code: "
            "pick a style and get its guide and commands; without a style, list the styles. "
            "For a full film, read toolbox.guide first.",
            object_schema(
                {
                    "style": about(
                        "Leave out to list the styles.",
                        {"enum": ["story", "motion", "camcorder"]},
                    )
                },
                [],
            ),
        ),
        capability(
            "media.providers",
            "speech",
            "media",
            "Read models and controls for an existing media API without generating anything.",
            object_schema(
                {"kind": about("Which media.", {"enum": ["image", "speech", "movie"]})},
                ["kind"],
            ),
        ),
        capability(
            "movie.schema",
            "",
            "media",
            "Read the existing movie scene request JSON Schema.",
            object_schema({}, []),
        ),
    ]
