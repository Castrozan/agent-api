import argparse
import sys
from pathlib import Path

from media_film.film_actions import (
    check_film,
    create_project,
    draw_sheet,
    draw_stills,
    render_film,
    render_score,
    replace_score,
)
from media_film.guide import STYLES, show_guide
from media_film.stage_browser import StageError
from media_film.story_actions import (
    cut_story,
    draw_story,
    look_at_story,
    record_voice,
    score_story,
)


def frame_range(text):
    first, last = text.split(":")
    return int(first), int(last)


def seconds_list(text):
    return [float(part) for part in text.split(",")]


def add_drawing_options(parser, scale, samples):
    parser.add_argument("project", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scale", type=float, default=scale)
    parser.add_argument(
        "--samples", type=int, default=samples, help="sub-frames averaged per frame"
    )


def add_range_options(parser):
    parser.add_argument("--start", type=float, default=0, help="seconds")
    parser.add_argument("--end", type=float, help="seconds")


def add_story_commands(commands):
    draw = commands.add_parser("draw", help="story: draw scenes with Blender")
    draw.add_argument("project", type=Path)
    draw.add_argument("--scene", action="append", help="repeat for several")
    draw.add_argument("--frames", type=frame_range, help="40:56 within each scene")
    draw.add_argument("--samples", type=int, default=16)
    draw.add_argument("--percent", type=int, default=75, help="of 1920x1080")
    draw.add_argument("--resume", action="store_true", help="keep drawn pictures")
    draw.set_defaults(action=draw_story)

    look = commands.add_parser("look", help="story: put drawn pictures in one image")
    look.add_argument("project", type=Path)
    look.add_argument("--out", type=Path, required=True)
    look.add_argument("--scene", action="append")
    look.add_argument("--every", type=int, default=12, help="frames between pictures")
    look.add_argument("--columns", type=int, default=4)
    look.set_defaults(action=look_at_story)

    speak = commands.add_parser("speak", help="story: record film.json lines locally")
    speak.add_argument("project", type=Path)
    speak.add_argument("--language", choices=["en-us", "pt-br"], default="en-us")
    speak.set_defaults(action=record_voice)

    mix = commands.add_parser("mix", help="story: write only the sound to WAV")
    mix.add_argument("project", type=Path)
    mix.add_argument("--out", type=Path, required=True)
    mix.set_defaults(action=score_story)

    cut = commands.add_parser("cut", help="story: join pictures and sound into a film")
    cut.add_argument("project", type=Path)
    cut.add_argument("--out", type=Path, required=True)
    cut.set_defaults(action=cut_story)


def parse_arguments():
    parser = argparse.ArgumentParser(
        prog="media-film",
        description="Render a film written as code, picture and sound, on the GPU.",
    )
    commands = parser.add_subparsers(required=True)

    guide = commands.add_parser("guide", help="how to make a great film in one style")
    guide.add_argument("style", nargs="?", choices=STYLES)
    guide.add_argument("--json", action="store_true")
    guide.set_defaults(action=show_guide)

    new = commands.add_parser("new", help="copy a starter film into a new directory")
    new.add_argument("project", type=Path)
    new.add_argument("--style", choices=STYLES, required=True)
    new.set_defaults(action=create_project)

    still = commands.add_parser("still", help="motion: draw full-quality frames as PNG")
    add_drawing_options(still, scale=1, samples=None)
    still.add_argument("--at", type=seconds_list, required=True, help="1.5,4,9.2")
    still.set_defaults(action=draw_stills)

    sheet = commands.add_parser("sheet", help="motion: draw many frames into one image")
    add_drawing_options(sheet, scale=0.35, samples=4)
    add_range_options(sheet)
    sheet.add_argument("--count", type=int, default=24)
    sheet.add_argument("--columns", type=int, default=8)
    sheet.add_argument("--cell", type=int, default=230, help="pixels per frame")
    sheet.add_argument(
        "--cuts", action="store_true", help="one row of frames around each cut"
    )
    sheet.set_defaults(action=draw_sheet)

    score = commands.add_parser("score", help="motion: render only the sound to WAV")
    score.add_argument("project", type=Path)
    score.add_argument("--out", type=Path, required=True)
    score.set_defaults(action=render_score)

    render = commands.add_parser("render", help="motion: render the film with its sound")
    add_drawing_options(render, scale=1, samples=None)
    add_range_options(render)
    render.add_argument("--silent", action="store_true", help="picture only")
    render.set_defaults(action=render_film)

    rescore = commands.add_parser(
        "rescore", help="replace a complete film's sound without drawing it again"
    )
    rescore.add_argument("project", type=Path)
    rescore.add_argument("--film", type=Path, required=True)
    rescore.set_defaults(action=replace_score)

    check = commands.add_parser("check", help="measure a complete rendered film")
    check.add_argument("film", type=Path)
    check.set_defaults(action=check_film)
    add_story_commands(commands)
    return parser.parse_args()


def main():
    options = parse_arguments()
    try:
        return options.action(options) or 0
    except (StageError, RuntimeError, OSError) as error:
        print(f"media-film: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
