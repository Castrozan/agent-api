import importlib.util
import os
import unicodedata

import numpy as np

WIDE, NARROW = "mwMWQ@", "iljtfrI1"
MARKS = {
    "\u0303": [[(-0.5, 0.1), (-0.2, 0.35), (0.15, 0.1), (0.5, 0.3)]],
    "\u0301": [[(-0.15, 0.0), (0.25, 0.5)]],
    "\u0300": [[(-0.25, 0.5), (0.15, 0.0)]],
    "\u0302": [[(-0.4, 0.0), (0.0, 0.4), (0.4, 0.05)]],
    "\u0308": [[(-0.3, 0.2), (-0.25, 0.1)], [(0.25, 0.25), (0.3, 0.12)]],
    "\u0327": [[(0.05, 0.0), (0.2, -0.2), (-0.15, -0.35)]],
}


class HandwritingError(Exception):
    pass


def load_pen():
    spec = importlib.util.spec_from_file_location("pen", os.environ["MEDIA_HANDWRITING_PEN"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, module.Pen(os.environ["MEDIA_HANDWRITING_WEIGHTS"])


def split_marks(word):
    letters, marks = "", []
    for character in unicodedata.normalize("NFD", word):
        if character in MARKS and letters:
            marks.append((len(letters) - 1, character))
        elif character == "$":
            marks.append((len(letters), character))
            letters += "S"
        elif " " < character <= "~":
            letters += character
        else:
            raise HandwritingError(f"The pen cannot write {character!r}: use Latin letters, digits and ASCII signs.")
    return letters, marks


def letter_span(letters, index):
    sizes = [1.5 if c in WIDE else 0.6 if c in NARROW else 1.0 for c in letters]
    return sum(sizes[:index]) / sum(sizes), sum(sizes[: index + 1]) / sum(sizes)


def mark_strokes(strokes, letters, mark, random):
    index, character = mark
    ink = np.concatenate(strokes)
    left, width = ink[:, 0].min(), np.ptp(ink[:, 0])
    start, end = (left + width * edge for edge in letter_span(letters, index))
    near = ink[(ink[:, 0] >= start) & (ink[:, 0] <= end)]
    near = near if len(near) else ink
    top, bottom, centre, size = near[:, 1].min(), near[:, 1].max(), (start + end) / 2, end - start
    if character == "$":
        reach = (bottom - top) * 0.22
        middle = (near[:, 0].min() + near[:, 0].max()) / 2
        return [
            np.array([(middle + size * 0.06, top - reach), (middle + size * 0.03, top + reach * 0.4)]),
            np.array([(middle, bottom - reach * 0.4), (middle - size * 0.04, bottom + reach)]),
        ]
    base = bottom if character == "\u0327" else top - size * 0.18
    placed = []
    for shape in MARKS[character]:
        points = np.array(shape) + random.normal(0, 0.04, (len(shape), 2))
        placed.append(np.array([centre, base]) + points * [size, -size * 0.75])
    return placed


def has_price(text):
    return any(character.isdigit() for character in text)


def between_prices(strokes, tall, random):
    ink = np.concatenate(strokes)
    size = 0.5 * np.ptp(tall[:, 1]) / max(np.ptp(ink[:, 1]), 1e-6)
    size = min(size, 0.7)
    middle = (tall[:, 1].min() + tall[:, 1].max()) / 2
    small = [(stroke - ink.mean(0)) * size + [0, middle] for stroke in strokes]
    ink = np.concatenate(small)
    left, right = ink[:, 0].min(), ink[:, 0].max()
    bottom, high = ink[:, 1].max(), np.ptp(ink[:, 1])
    reach = np.linspace(left - 0.05 * (right - left), right + 0.12 * (right - left), 4)
    under = np.stack([reach, bottom + high * np.array([0.34, 0.31, 0.27, 0.25])], 1)
    return [*small, under + random.normal(0, 0.02 * high, (4, 2))]


def write_line(module, pen, text, writer, seed, random, price_card=False):
    parts = [split_marks(word) for word in text.split()]
    written = pen.write(" ".join(letters for letters, _ in parts), writer, temperature=0.3, seed=seed)
    if len(written) != len(parts) or not all(len(points) for points in written):
        raise HandwritingError(f"The pen did not finish {text!r}: try another seed.")
    words = text.split()
    tall = None
    if price_card and has_price(text):
        tall = np.concatenate([
            points[:, :2].astype(float) for points, word in zip(written, words) if has_price(word)
        ])
    placed, x = [], 0.0
    for points, (letters, marks), word in zip(written, parts, words):
        strokes = [points[a:b, :2].astype(float) for a, b in module.strokes(points)]
        for mark in marks:
            strokes += mark_strokes(strokes, letters, mark, random)
        if tall is not None and not has_price(word):
            strokes = between_prices(strokes, tall, random)
        ink = np.concatenate(strokes)
        placed += [stroke + [x - ink[:, 0].min(), 0] for stroke in strokes]
        x += np.ptp(ink[:, 0]) + (0.06 if price_card else 0.13)
    return placed
