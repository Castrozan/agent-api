import json


def events(text):
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


def read_claude(event, seen):
    seen["session"] = event.get("session_id") or seen["session"]
    if event.get("type") == "assistant":
        content = event["message"].get("content", [])
        seen["tool_calls"] += sum(part.get("type") == "tool_use" for part in content)
    if event.get("type") == "result":
        if event.get("is_error"):
            seen["error"] = str(event.get("result") or event.get("subtype"))
        else:
            seen["answer"] = event.get("result")


def read_codex(event, seen):
    kind = event.get("type")
    item = event.get("item") or {}
    if kind == "thread.started":
        seen["session"] = event["thread_id"]
    if kind == "item.completed" and item.get("type") == "agent_message":
        seen["answer"] = item["text"]
    if kind == "item.completed" and item.get("type") in (
        "command_execution",
        "file_change",
        "mcp_tool_call",
        "web_search",
    ):
        seen["tool_calls"] += 1
    if kind == "turn.failed":
        seen["error"] = str((event.get("error") or {}).get("message"))


def read_opencode(event, seen):
    seen["session"] = event.get("sessionID") or seen["session"]
    part = event.get("part") or {}
    if event.get("type") == "tool_use":
        seen["tool_calls"] += 1
        seen["answer"] = None
    if event.get("type") == "text":
        seen["answer"] = "\n".join(filter(None, (seen["answer"], part.get("text"))))
    if event.get("type") == "error":
        seen["error"] = json.dumps(event.get("error"))


READERS = {"claude": read_claude, "codex": read_codex, "opencode": read_opencode}


def outcome(harness, text):
    seen = {"answer": None, "session": None, "tool_calls": 0, "error": None}
    for event in events(text):
        READERS[harness](event, seen)
    return seen
