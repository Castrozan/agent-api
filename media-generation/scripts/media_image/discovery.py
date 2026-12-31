from media_image.contract import (
    MAXIMUM_PIXELS,
    MAXIMUM_PROMPT_CHARACTERS,
    MAXIMUM_REFERENCES,
    MAXIMUM_SIDE,
    MINIMUM_SIDE,
    SIZE_MULTIPLE,
    ImageError,
)

LOCAL_SIZES = {
    "1:1": (1024, 1024),
    "2:3": (832, 1248),
    "3:2": (1248, 832),
    "3:4": (880, 1184),
    "4:3": (1184, 880),
    "4:5": (912, 1136),
    "5:4": (1136, 912),
    "9:16": (768, 1344),
    "16:9": (1344, 768),
    "21:9": (1536, 656),
}
LOCAL_MODEL = "flux.3-image-klein"
LOCAL_STEPS = {"standard": 16}
DEFAULT_ASPECT_RATIO = "1:1"


def describe_image_providers():
    return {
        "providers": [
            {
                "provider": "local",
                "execution": "local",
                "requires_payment": False,
                "requires_credentials": False,
                "operations": ["text_to_image", "references_to_image", "edit_image"],
                "output_formats": ["png"],
                "maximum_prompt_characters": MAXIMUM_PROMPT_CHARACTERS,
                "models": [
                    {
                        "model": LOCAL_MODEL,
                        "aspect_ratios": list(LOCAL_SIZES),
                        "qualities": list(LOCAL_STEPS),
                        "seed": True,
                        "references": {
                            "maximum": MAXIMUM_REFERENCES,
                            "formats": ["png", "jpeg", "webp"],
                            "without_size": "keeps the shape of the first",
                        },
                        "size": {
                            "multiple_of": SIZE_MULTIPLE,
                            "minimum_side": MINIMUM_SIDE,
                            "maximum_side": MAXIMUM_SIDE,
                            "maximum_pixels": MAXIMUM_PIXELS,
                        },
                        "layout": "bounding boxes written in the prompt",
                        "delivery_instructions": "prompt",
                        "usage": "not_applicable",
                    }
                ],
                "account_usage": {
                    "status": "not_applicable",
                    "scope": "local",
                    "metrics": [],
                },
            },
        ]
    }


def named_provider(provider_name):
    provider = next(
        (
            entry
            for entry in describe_image_providers()["providers"]
            if entry["provider"] == provider_name
        ),
        None,
    )
    if provider is None:
        raise ImageError("unsupported_provider")
    return provider


def default_model(provider_name):
    return named_provider(provider_name)["models"][0]


def provider_model(provider_name, model_name):
    model = next(
        (
            entry
            for entry in named_provider(provider_name)["models"]
            if entry["model"] == model_name
        ),
        None,
    )
    if model is None:
        raise ImageError("unsupported_model")
    return model


def validate_provider_request(provider_name, request):
    model = provider_model(provider_name, request.model)
    if request.aspect_ratio not in (None, *model["aspect_ratios"]):
        raise ImageError("unsupported_aspect_ratio")
    if request.quality not in model["qualities"]:
        raise ImageError("unsupported_quality")
    if request.seed is not None and not model["seed"]:
        raise ImageError("unsupported_seed")
