import io
import re

from agent_api.contract import CapabilityError

PAGE_FURNITURE = (
    "//script|//style|//nav|//svg|//template|//noscript|//header|//footer|//button"
    '|//annotation|//*[@hidden]|//*[@aria-hidden="true"]'
)
MAIN_AREAS = ('//main|//*[@role="main"]', "//article", "//body")
LEAST_SHARE_OF_MAIN_WORDS = 0.8
LINK_TARGET = re.compile(r"\]\([^)]*\)")
LINK_WITHOUT_TEXT = re.compile(r"(?<!!)\[\s*\]\([^)]*\)")
XML_DECLARATION = re.compile(r"^\s*<\?xml[^>]*\?>")


def count_words(markdown):
    return len(re.findall(r"\w+", LINK_TARGET.sub(" ", markdown).replace("_", " ")))


def main_area_to_markdown(content, url):
    from html2text import HTML2Text
    from lxml import etree, html
    from trafilatura.utils import decode_file

    try:
        page = html.fromstring(XML_DECLARATION.sub("", decode_file(content)))
    except (etree.LxmlError, ValueError):
        return ""
    for element in page.xpath(PAGE_FURNITURE):
        if element.getparent() is not None:
            element.drop_tree()
    areas = next((found for path in MAIN_AREAS if (found := page.xpath(path))), [page])
    main_area = max(areas, key=lambda area: len(area.text_content()))
    converter = HTML2Text(baseurl=url)
    converter.body_width = 0
    converter.ignore_images = True
    markdown = converter.handle(html.tostring(main_area, encoding="unicode"))
    return LINK_WITHOUT_TEXT.sub("", markdown).strip()


def extract_article(content, url=None, **options):
    from trafilatura import extract

    return (
        extract(
            content,
            url=url,
            output_format="markdown",
            include_links=True,
            include_tables=True,
            include_comments=False,
            **options,
        )
        or ""
    )


def html_to_markdown(content, url):
    article = extract_article(content, url)
    main_area = main_area_to_markdown(content, url)
    if count_words(article) < LEAST_SHARE_OF_MAIN_WORDS * count_words(main_area):
        return main_area
    return article


def feed_entry_to_markdown(entry):
    body = entry.content[0].value if entry.get("content") else entry.get("summary")
    title = entry.get("title", "Untitled")
    link = entry.get("link")
    parts = [
        f"## [{title}]({link})" if link else f"## {title}",
        entry.get("updated") or entry.get("published"),
        body
        and extract_article(
            f"<html><body><article>{body}</article></body></html>", favor_recall=True
        ),
    ]
    return "\n\n".join(part for part in parts if part)


def feed_to_markdown(content):
    import feedparser

    feed = feedparser.parse(io.BytesIO(content))
    if not feed.version:
        raise CapabilityError("unsupported_content_type")
    title = feed.feed.get("title")
    entries = [feed_entry_to_markdown(entry) for entry in feed.entries]
    return "\n\n".join([f"# {title}", *entries] if title else entries)
