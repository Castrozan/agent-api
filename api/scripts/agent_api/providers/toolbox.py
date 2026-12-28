from agent_api.toolbox import load_workspaces, workspace, workspace_guide


class ToolboxProvider:
    def preflight(self, request):
        if "name" in request.input:
            workspace(request.input["name"])

    def execute(self, request, directory, operation_id):
        if "name" in request.input:
            return workspace_guide(request.input["name"])
        return {"workspaces": load_workspaces()}
