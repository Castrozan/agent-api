import json

from agent_api.catalog import describe
from agent_api.files import input_file, write_json
from agent_api.providers.processing import run_tool, tool


class HandwritingProvider:
    def preflight(self, request):
        input_file(request.input["path"])

    def execute(self, request, directory, operation_id):
        fields = describe(request.capability)["input_schema"]["properties"]
        defaults = {name: field["default"] for name, field in fields.items() if "default" in field}
        path = directory / "submission.json"
        write_json(path, {**defaults, **request.input})
        command = [tool("media-handwriting"), "--request-file", str(path)]
        command += ["--output", str(directory / "image.png")]
        return json.loads(run_tool(command, directory, request.timeout_seconds))
