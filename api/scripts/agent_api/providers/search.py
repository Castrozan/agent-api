import json
import re

from agent_api.configuration import job_settings
from agent_api.contract import CapabilityError
from agent_api.providers.network import NetworkClient

EXA_URL = "https://mcp.exa.ai/mcp"
PARALLEL_URL = "https://search.parallel.ai/mcp"
MCP_HEADERS = {"accept": "application/json, text/event-stream"}
NEXT_EXA_RESULT = re.compile(r"\n\n---\n\n(?=Title: )")
EXA_RESULT = re.compile(
    r"Title: (?P<title>.*)\nURL: (?P<url>.*)\n"
    r"(?:Published: (?P<published>.*)\n)?(?:Author: .*\n)?"
    r"(?:(?:Highlights|Text):\s*)?(?P<text>[\s\S]*)"
)


def reply_message(body):
    text = body.decode()
    events = [line[5:] for line in text.splitlines() if line.startswith("data:")]
    return json.loads(events[-1] if events else text)


def call_tool(client, url, tool, arguments):
    body = client.request(
        "POST",
        url,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        },
        MCP_HEADERS,
    )
    try:
        result = reply_message(body)["result"]
        text = "\n".join(part["text"] for part in result["content"])
    except (ValueError, KeyError, TypeError):
        raise CapabilityError("invalid_provider_response") from None
    if result.get("isError"):
        raise CapabilityError("provider_failed")
    return text


def exa_results(client, query, limit):
    text = call_tool(
        client,
        EXA_URL,
        "web_search_exa",
        {"query": query, "objective": query, "numResults": limit},
    )
    matches = [EXA_RESULT.match(part) for part in NEXT_EXA_RESULT.split(text.strip())]
    if not all(matches):
        raise CapabilityError("invalid_provider_response")
    return [
        {
            "title": match["title"],
            "url": match["url"],
            "published": None if match["published"] in (None, "N/A") else match["published"],
            "text": match["text"].strip(),
        }
        for match in matches
    ]


def parallel_results(client, query, limit):
    text = call_tool(
        client,
        PARALLEL_URL,
        "web_search",
        {"objective": query, "search_queries": [query[:200]]},
    )
    try:
        return [
            {
                "title": result["title"],
                "url": result["url"],
                "published": result.get("publish_date"),
                "text": "\n\n".join(result["excerpts"]),
            }
            for result in json.loads(text)["results"][:limit]
        ]
    except (ValueError, KeyError, TypeError):
        raise CapabilityError("invalid_provider_response") from None


SERVICES = {"exa": exa_results, "parallel": parallel_results}


class SearchProvider:
    def preflight(self, request):
        pass

    def execute(self, request, directory, operation_id):
        query = request.input["query"]
        limit = request.input.get("limit", 5)
        failures = {}
        with NetworkClient(request.timeout_seconds) as client:
            for name in job_settings("web.search")["default"]:
                try:
                    results = SERVICES[name](client, query, limit)
                except CapabilityError as error:
                    failures[name] = str(error)
                    continue
                if results:
                    return {"provider": name, "results": results}
        if failures:
            raise CapabilityError(list(failures.values())[-1])
        return {"provider": None, "results": []}
