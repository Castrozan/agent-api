from agent_api.catalogs.local import about, capability, object_schema, text


def cloud_capabilities():
    return [
        capability(
            "web.search",
            '"crawl4ai documentation" --limit 3',
            "firecrawl",
            "Search the web through Firecrawl's limited anonymous access.",
            object_schema(
                {
                    "query": about("What to look for.", text(1000)),
                    "limit": about(
                        "Most results.",
                        {"type": "integer", "minimum": 1, "maximum": 10},
                    ),
                },
                ["query"],
            ),
        ),
        capability(
            "web.scrape",
            "https://docs.python.org/3/tutorial/",
            "firecrawl",
            "Extract rendered page Markdown through Firecrawl's limited anonymous access.",
            object_schema(
                {"url": about("Complete http or https address.", text())}, ["url"]
            ),
        ),
    ]
