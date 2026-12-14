import json
import shutil

from agent_api.contract import CapabilityError
from agent_api.providers.processing import run_tool, tool


class ModelSheetProvider:
    def preflight(self, request):
        if shutil.which(tool("model-sheet")) is None:
            raise CapabilityError("model_sheet_unavailable")

    def execute(self, request, directory, operation_id):
        command = [tool("model-sheet"), "--map", "--json"]
        return json.loads(run_tool(command, directory, request.timeout_seconds))
