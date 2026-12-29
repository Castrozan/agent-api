from agent_api.catalogs.local import about, capability, object_schema, text


def toolbox_capabilities():
    return [
        capability(
            "toolbox.guide",
            "",
            "toolbox",
            "Find the workspace and deeper tools for a big job, such as a full film: without a name, list them; "
            "with a name, read where to start.",
            object_schema(
                {"name": about("Workspace; leave out to list them.", text(63))}, []
            ),
        ),
    ]
