from importlib import import_module

from agent_api.contract import CapabilityError

PROVIDER_TYPES = {
    "scrapy": ("crawling", "CrawlingProvider"),
    "trafilatura": ("web", "WebProvider"),
    "http": ("web", "WebProvider"),
    "yt-dlp": ("downloading", "DownloadProvider"),
    "ffmpeg": ("processing", "ProcessingProvider"),
    "hex": ("processing", "ProcessingProvider"),
    "pandoc": ("processing", "ProcessingProvider"),
    "media": ("media", "MediaProvider"),
    "model-sheet": ("model_sheet", "ModelSheetProvider"),
    "film": ("film", "FilmProvider"),
    "toolbox": ("toolbox", "ToolboxProvider"),
    "firecrawl": ("firecrawl", "FirecrawlProvider"),
    "systemd": ("compute", "ComputeProvider"),
}


def create_provider(provider_name):
    try:
        module, name = PROVIDER_TYPES[provider_name]
    except KeyError:
        raise CapabilityError("unsupported_provider") from None
    return getattr(import_module(f"agent_api.providers.{module}"), name)()
