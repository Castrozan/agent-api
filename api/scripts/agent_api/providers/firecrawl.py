from agent_api.contract import CapabilityError
from agent_api.providers.network import NetworkClient


class FirecrawlProvider:
    def preflight(self, request):
        pass

    def execute(self, request, directory, operation_id):
        data = {**request.input, "formats": ["markdown"], "onlyMainContent": True}
        with NetworkClient(request.timeout_seconds) as client:
            result = client.json("POST", "https://api.firecrawl.dev/v2/scrape", data)
        if result.get("success") is not True:
            raise CapabilityError("provider_failed")
        return result
