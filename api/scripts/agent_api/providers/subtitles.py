import re

from agent_api.contract import CapabilityError

MARKUP = re.compile(r"<[^>]+>")


def matching_track(tracks, language):
    if language in tracks:
        return language
    return next((name for name in sorted(tracks) if name.startswith(language + "-")), None)


def choose_track(info, language):
    for source, automatic in (("subtitles", False), ("automatic_captions", True)):
        track = matching_track(info.get(source) or {}, language)
        if track is not None:
            return track, automatic
    raise CapabilityError("subtitles_unavailable")


def spoken_text(captions):
    lines = []
    for block in re.split(r"\n\s*\n", captions.replace("\r\n", "\n")):
        rows = block.split("\n")
        timing = next((index for index, row in enumerate(rows) if "-->" in row), None)
        if timing is None:
            continue
        for row in rows[timing + 1 :]:
            line = MARKUP.sub("", row).strip()
            if line and (not lines or lines[-1] != line):
                lines.append(line)
    return "\n".join(lines)
