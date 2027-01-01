import os

from agent_api.agent_progress import AGENT_CAPABILITIES, progress

LONG_TEXT = 12000
SHOWN_AT_EACH_END = 2000
PLUMBING = ("command.log", "command-output.json", "provider-reply.json")


def shorten(name, text, directory):
    path = directory / f"full-{name}.txt"
    if not path.exists():
        path.write_text(text)
        os.chmod(path, 0o600)
    left_out = len(text) - 2 * SHOWN_AT_EACH_END
    return (
        text[:SHOWN_AT_EACH_END]
        + f"\n\n[{left_out} characters left out here. Whole text: {path}]\n\n"
        + text[-SHOWN_AT_EACH_END:]
    )


def shortened(value, directory, name="output"):
    if isinstance(value, dict):
        return {
            key: shortened(
                each, directory, f"{name}-{key}" if name != "output" else key
            )
            for key, each in value.items()
        }
    if isinstance(value, list):
        return [
            shortened(each, directory, f"{name}-{index}")
            for index, each in enumerate(value)
        ]
    if isinstance(value, str) and len(value) > LONG_TEXT:
        return shorten(
            "".join(c if c.isalnum() else "-" for c in name), value, directory
        )
    return value


def kept_files(receipt, directory):
    return [
        str(directory / artifact["path"])
        for artifact in receipt.get("artifacts", [])
        if artifact["path"] not in PLUMBING
        and not artifact["path"].startswith(("transcript-", "agent-"))
    ]


def finished(receipt, directory):
    result = receipt["result"]
    return {
        "files": kept_files(receipt, directory),
        "output": shortened(result["output"], directory),
        "operation_id": receipt["operation_id"],
        "elapsed_seconds": round(result["elapsed_seconds"], 1),
        "charge_usd": result["charge_usd"],
    }


def inspected(receipt, directory, whole=False):
    shown = {"status": receipt["status"]}
    if receipt["status"] == "succeeded":
        shown.update(finished(receipt, directory))
        if whole:
            shown["output"] = receipt["result"]["output"]
    else:
        shown.update(receipt.get("result") or {})
        shown["operation_id"] = receipt["operation_id"]
    shown["folder"] = str(directory)
    shown["request"] = receipt["request"]
    if (
        receipt["request"]["capability"] in AGENT_CAPABILITIES
        and receipt["status"] != "succeeded"
    ):
        agents = progress(
            directory, receipt["request"]["input"], receipt["status"] == "running"
        )
        shown["progress"] = (
            agents if whole else shortened(agents, directory, "progress")
        )
    if "provider_submission" in receipt:
        shown["provider_submission"] = receipt["provider_submission"]
    return shown
