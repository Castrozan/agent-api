import argparse
import json
import sys
from pathlib import Path

import numpy as np
from media_handwriting.surface import write_on
from media_handwriting.words import HandwritingError, has_price, load_pen, write_line
from PIL import Image, UnidentifiedImageError


def build_parser():
    parser = argparse.ArgumentParser(description="Write words by hand on a surface in a picture.")
    parser.add_argument("--request-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def handwrite(request, output):
    module, pen = load_pen()
    if request["writer"] not in pen.writers:
        raise HandwritingError(f"No writer is called {request['writer']}: try {', '.join(pen.writers[1:13])}.")
    random = np.random.default_rng(request["seed"])
    with Image.open(request["path"]) as source:
        picture = np.asarray(source.convert("RGB"), float)
    price_card = request.get("layout") == "price-card"
    lines = [
        write_line(module, pen, text, request["writer"], request["seed"] + number, random, price_card)
        for number, text in enumerate(request["lines"])
    ]
    colour = request.get("colour")
    colour = [int(colour[i : i + 2], 16) for i in (1, 3, 5)] if colour else None
    prices = [has_price(text) for text in request["lines"]] if price_card else None
    result = write_on(picture, request["corners"], lines, request["material"], colour, random, prices)
    Image.fromarray(result).save(output, "PNG")
    return {"status": "succeeded", "writer": request["writer"], "seed": request["seed"]}


def main():
    arguments = build_parser().parse_args()
    try:
        request = json.loads(arguments.request_file.read_text(encoding="utf-8"))
        print(json.dumps(handwrite(request, arguments.output)))
        return 0
    except HandwritingError as error:
        print(error, file=sys.stderr)
    except UnidentifiedImageError:
        print("The file is not a picture.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
