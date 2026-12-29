from importlib import import_module

from agent_api.configuration import provider_registry
from agent_api.contract import CapabilityError


def create_provider(provider_name):
    try:
        module, name = provider_registry()[provider_name]["adapter"].split(".")
    except KeyError:
        raise CapabilityError("unsupported_provider") from None
    return getattr(import_module(f"agent_api.providers.{module}"), name)()
