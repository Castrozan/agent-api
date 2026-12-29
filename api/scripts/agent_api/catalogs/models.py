from agent_api.catalogs.local import capability, object_schema


def model_capabilities():
    return [
        capability(
            "model.map",
            "",
            "model-sheet",
            "Read every declared model at each effort with its intelligence, output speed and cost per task; choose a job's model and effort from it.",
            object_schema({}, []),
        ),
    ]
