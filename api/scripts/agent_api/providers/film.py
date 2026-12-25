import json
import shutil

from agent_api.contract import CapabilityError
from agent_api.providers.processing import run_tool, tool


class FilmProvider:
    def preflight(self, request):
        if shutil.which(tool("media-film")) is None:
            raise CapabilityError("media_film_unavailable")

    def execute(self, request, directory, operation_id):
        command = [tool("media-film"), "guide", "--json"]
        if "style" in request.input:
            command.append(request.input["style"])
        return json.loads(run_tool(command, directory, request.timeout_seconds))
