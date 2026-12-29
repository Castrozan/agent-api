from media_image.contract import MAXIMUM_PROMPT_CHARACTERS, ImageError

LOCAL_SIZES = {
    "1:1": (1024, 1024),
    "2:3": (832, 1248),
    "3:2": (1248, 832),
    "9:16": (768, 1344),
    "16:9": (1344, 768),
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
                "operations": ["text_to_image"],
                "output_formats": ["png"],
                "maximum_prompt_characters": MAXIMUM_PROMPT_CHARACTERS,
                "models": [
                    {
                        "model": LOCAL_MODEL,
                        "aspect_ratios": list(LOCAL_SIZES),
                        "qualities": list(LOCAL_STEPS),
                        "seed": True,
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
    if request.aspect_ratio not in model["aspect_ratios"]:
        raise ImageError("unsupported_aspect_ratio")
    if request.quality not in model["qualities"]:
        raise ImageError("unsupported_quality")
    if request.seed is not None and not model["seed"]:
        raise ImageError("unsupported_seed")
