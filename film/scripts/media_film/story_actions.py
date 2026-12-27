import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from media_film.encoding import (
    COLOR_ARGUMENTS,
    join_picture_and_score,
    run_ffmpeg,
    write_leveled_score,
)

BLENDER_PACKAGE = Path(__file__).resolve().parents[2] / "blender.nix"


def read_film(project):
    return json.loads((project / "film.json").read_text())


def find_blender():
    chosen = os.environ.get("MEDIA_FILM_BLENDER") or shutil.which("blender")
    if chosen:
        return chosen
    print("fetching Blender once through Nix", file=sys.stderr)
    built = subprocess.run(
        [
            "nix",
            "build",
            "--impure",
            "--no-link",
            "--print-out-paths",
            "--file",
            str(BLENDER_PACKAGE),
        ],
        stdout=subprocess.PIPE,
        text=True,
        check=False,
    )
    if built.returncode:
        raise RuntimeError("Blender could not be fetched; set MEDIA_FILM_BLENDER")
    return f"{built.stdout.split()[0]}/bin/blender"


def picture_path(project, scene, frame):
    return project / "frames" / f"{scene}_{frame:04d}.png"


def draw_scene(blender, project, rate, shot, options):
    scene, start, end = shot
    begun = time.monotonic()
    log = project / "frames" / f"{scene}.log"
    command = [blender, "-b", "-P", str(project / "scenes" / f"{scene}.py"), "--"]
    command += ["--out", str(project / "frames" / f"{scene}_"), "--rate", str(rate)]
    command += ["--start", str(start), "--end", str(end - 1)]
    command += ["--samples", str(options.samples), "--percent", str(options.percent)]
    if options.resume:
        command.append("--resume")
    else:
        for frame in range(start, end):
            picture_path(project, scene, frame).unlink(missing_ok=True)
    with log.open("w") as output:
        subprocess.run(command, stdout=output, stderr=subprocess.STDOUT, check=False)
    missing = [
        frame
        for frame in range(start, end)
        if not picture_path(project, scene, frame).exists()
    ]
    if missing:
        ending = "".join(log.read_text(errors="replace").splitlines(True)[-12:])
        raise RuntimeError(f"{scene} misses {len(missing)} pictures\n{ending}")
    return {
        "scene": scene,
        "pictures": end - start,
        "seconds": round(time.monotonic() - begun, 1),
    }


def draw_story(options):
    film, project = read_film(options.project), options.project.resolve()
    shots = [
        shot for shot in film["shots"] if not options.scene or shot[0] in options.scene
    ]
    unknown = set(options.scene or []) - {shot[0] for shot in shots}
    if unknown:
        raise RuntimeError(f"film.json has no shot named {', '.join(sorted(unknown))}")
    if options.frames:
        shots = [
            [scene, max(start, options.frames[0]), min(end, options.frames[1])]
            for scene, start, end in shots
        ]
    (project / "frames").mkdir(exist_ok=True)
    blender = find_blender()
    for shot in shots:
        print(json.dumps(draw_scene(blender, project, film["rate"], shot, options)))
        sys.stdout.flush()


def story_pictures(project, film):
    pictures = [
        picture_path(project, scene, frame)
        for scene, start, end in film["shots"]
        for frame in range(start, end)
    ]
    missing = [picture.name for picture in pictures if not picture.exists()]
    if missing:
        raise RuntimeError(f"{len(missing)} pictures are not drawn: {missing[0]}")
    return pictures


def write_picture_list(path, pictures, rate):
    lines = [f"file '{picture}'\nduration {1 / rate:.8f}\n" for picture in pictures]
    path.write_text("".join(lines))


def look_at_story(options):
    film, project = read_film(options.project), options.project.resolve()
    drawn = [
        picture_path(project, scene, frame)
        for scene, start, end in film["shots"]
        for frame in range(start, end, options.every)
        if picture_path(project, scene, frame).exists()
        and (not options.scene or scene in options.scene)
    ]
    if not drawn:
        raise RuntimeError("No pictures are drawn yet")
    rows = -(-len(drawn) // options.columns)
    with tempfile.TemporaryDirectory(prefix="media-film-") as directory:
        listing = Path(directory) / "pictures.txt"
        write_picture_list(listing, drawn, film["rate"])
        run_ffmpeg(
            *("-y", "-f", "concat", "-safe", "0", "-i", str(listing)),
            *("-vf", f"scale=480:-2,tile={options.columns}x{rows}"),
            *("-frames:v", "1", "-q:v", "3", str(options.out)),
        )
    print(json.dumps({"sheet": str(options.out), "pictures": len(drawn)}))


def record_voice(options):
    film, project = read_film(options.project), options.project.resolve()
    (project / "voice").mkdir(exist_ok=True)
    for index, line in enumerate(film["lines"]):
        command = [os.environ["MEDIA_FILM_SPEECH"], "generate"]
        command += ["--provider", "kokoro", "--voice", film["voice"]]
        command += ["--language", options.language, "--text", line["text"]]
        spoken = subprocess.run(command, capture_output=True, text=True, check=False)
        if spoken.returncode:
            raise RuntimeError(spoken.stderr[-800:] or spoken.stdout[-800:])
        recorded = [
            Path(part)
            for part in spoken.stdout.split('"')
            if part.endswith(".wav") and Path(part).is_absolute()
        ]
        shutil.copy(recorded[0], project / "voice" / f"{index:02d}.wav")
        print(json.dumps({"line": index, "text": line["text"]}))


def make_story_score(project, destination):
    subprocess.run(
        [sys.executable, "-B", str(project / "score.py"), str(destination)], check=True
    )


def story_plan(film):
    rate, passed, cuts, starts = film["rate"], 0, [], {}
    for scene, start, end in film["shots"]:
        starts[scene] = passed - start
        cuts.append(passed / rate)
        passed += end - start
    hits = [(starts[scene] + frame) / rate for scene, frame in film.get("hits", [])]
    return {
        "width": 1920,
        "height": 1080,
        "fps": rate,
        "totalFrames": passed,
        "duration": passed / rate,
        "cuts": cuts[1:],
        "hits": hits,
        "loop": False,
    }


def score_story(options):
    project = options.project.resolve()
    with tempfile.TemporaryDirectory(prefix="media-film-") as directory:
        score = Path(directory) / "score.f32"
        make_story_score(project, score)
        write_leveled_score(score, options.out)
    print(json.dumps({"score": str(options.out.resolve())}))


def cut_story(options):
    film, project = read_film(options.project), options.project.resolve()
    pictures, plan = story_pictures(project, film), story_plan(film)
    looks = ["scale=1920:1080:flags=lanczos:out_color_matrix=bt709:out_range=tv"]
    looks += [film["finish"]] if film.get("finish") else []
    with tempfile.TemporaryDirectory(prefix="media-film-") as directory:
        score = Path(directory) / "score.f32"
        listing, picture = (
            Path(directory) / "pictures.txt",
            Path(directory) / "picture.mp4",
        )
        make_story_score(project, score)
        write_picture_list(listing, pictures, film["rate"])
        run_ffmpeg(
            *("-y", "-r", str(film["rate"]), "-f", "concat", "-safe", "0"),
            *("-i", str(listing), "-vf", ",".join([*looks, "format=yuv420p"])),
            *("-r", str(film["rate"]), "-c:v", "libx264", "-preset", "veryfast"),
            *("-crf", "17", *COLOR_ARGUMENTS, str(picture)),
        )
        join_picture_and_score(picture, score, options.out, 0, plan["duration"])
    options.out.with_suffix(".json").write_text(json.dumps(plan, indent=2))
    print(json.dumps({"film": str(options.out.resolve()), "seconds": plan["duration"]}))
