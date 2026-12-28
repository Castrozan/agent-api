from agent_api.catalogs.local import capability, object_schema, text


def media_capabilities():
    return [
        capability(
            "image.generate",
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
            "media",
            "Speak a voice line or narration: only text is needed for a free local Kokoro voice; ElevenLabs is the "
            "paid cloud voice.",
            object_schema(
                {
                    "provider": {"enum": ["kokoro", "elevenlabs"]},
                    "model": text(100),
                    "text": text(4000),
                    "voice": text(100),
                    "language": {"enum": ["pt-br", "en-us"]},
                    "directions": text(1000),
                },
                ["text"],
            ),
            "speech_provider",
        ),
        capability(
            "movie.generate",
            "media",
            "Assemble explicit generated image and narration scenes through media-movie; inspect schema first.",
            object_schema({"request": {"type": "object"}}, ["request"]),
            "provider_plan",
        ),
        capability(
            "video.render",
            "media",
            "Render a trusted registered native recipe through media-video.",
            object_schema({"request": {"type": "object"}}, ["request"]),
        ),
        capability(
            "film.guide",
            "film",
            "Make a great film, promo, launch video, showreel or animated explainer from code: "
            "pick a style and get its guide and commands; without a style, list the styles. "
            "For a full film, read toolbox.guide first.",
            object_schema({"style": {"enum": ["story", "motion", "camcorder"]}}, []),
        ),
        capability(
            "media.providers",
            "media",
            "Read models and controls for an existing media API without generating anything.",
            object_schema({"kind": {"enum": ["image", "speech", "movie"]}}, ["kind"]),
        ),
        capability(
            "movie.schema",
            "media",
            "Read the existing movie scene request JSON Schema.",
            object_schema({}, []),
        ),
    ]
