import wave
from pathlib import Path

import numpy as np

HZ = 48000


def read(path):
    with wave.open(str(path)) as sound:
        return np.frombuffer(sound.readframes(sound.getnframes()), "<i2").astype(float) / 32767


def events(sound, quiet=0.06, gap=0.09, shortest=0.05, longest=1.6):
    window = int(0.01 * HZ)
    count = len(sound) // window
    if not count:
        return []
    energy = np.sqrt((sound[: count * window].reshape(count, window) ** 2).mean(1))
    loud = energy > quiet * energy.max()
    found, first, last = [], None, None
    for index in np.flatnonzero(loud):
        if first is None:
            first = index
        elif index - last > gap / 0.01 or index - first > longest / 0.01:
            found.append((first, last))
            first = index
        last = index
    if first is not None:
        found.append((first, last))
    pieces = []
    for first, last in found:
        piece = sound[max(0, first - 1) * window : (last + 3) * window].copy()
        if len(piece) < shortest * HZ:
            continue
        edge = min(len(piece) // 4, int(0.02 * HZ))
        piece[:edge // 4] *= np.linspace(0, 1, edge // 4)
        piece[-edge:] *= np.linspace(1, 0, edge)
        pieces.append(piece / np.abs(piece).max())
    return pieces


def bank(folder):
    made = {}
    for path in sorted(Path(folder).glob("*/*.wav")):
        made.setdefault(path.parent.name, []).extend(events(read(path)))
    return made


def pitched(piece, rate):
    return np.interp(np.arange(0, len(piece) - 1, rate), np.arange(len(piece)), piece)
