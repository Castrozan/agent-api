import json


TOKEN_KINDS = ("input", "cached_input", "output")


def add_usage(seen, tokens, cost=None):
    before = seen.get("tokens") or dict.fromkeys(TOKEN_KINDS, 0)
    seen["tokens"] = {kind: before[kind] + tokens[kind] for kind in TOKEN_KINDS}
    if cost:
        seen["cost_usd"] = seen.get("cost_usd", 0) + cost


def total_usage(agents):
    total = {}
    for agent in agents:
        if "tokens" in agent:
            add_usage(total, agent["tokens"], agent.get("cost_usd"))
    return total


def events(text):
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


def claude_tokens(usage):
    return {
        "input": usage.get("input_tokens", 0)
        + usage.get("cache_creation_input_tokens", 0),
        "cached_input": usage.get("cache_read_input_tokens", 0),
        "output": usage.get("output_tokens", 0),
    }


def codex_tokens(usage):
    cached = usage.get("cached_input_tokens", 0)
    return {
        "input": usage.get("input_tokens", 0) - cached,
        "cached_input": cached,
        "output": usage.get("output_tokens", 0),
    }


def opencode_tokens(usage):
    cache = usage.get("cache") or {}
    return {
        "input": usage.get("input", 0) + cache.get("write", 0),
        "cached_input": cache.get("read", 0),
        "output": usage.get("output", 0) + usage.get("reasoning", 0),
    }


def read_claude(event, seen):
    seen["session"] = event.get("session_id") or seen["session"]
    if event.get("type") == "assistant":
        content = event["message"].get("content", [])
        seen["tool_calls"] += sum(part.get("type") == "tool_use" for part in content)
    if event.get("type") == "result":
        if usage := event.get("usage"):
            add_usage(seen, claude_tokens(usage), event.get("total_cost_usd"))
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
    if kind == "turn.completed" and event.get("usage"):
        seen["tokens"] = codex_tokens(event["usage"])
    if kind == "turn.failed":
        seen["error"] = str((event.get("error") or {}).get("message"))


def read_opencode(event, seen):
    seen["session"] = event.get("sessionID") or seen["session"]
    part = event.get("part") or {}
    if event.get("type") == "step_finish" and part.get("tokens"):
        add_usage(seen, opencode_tokens(part["tokens"]), part.get("cost"))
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
