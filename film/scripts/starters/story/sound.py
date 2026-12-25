import json
import math
import wave
from pathlib import Path

import foley
import numpy as np

PROJECT = Path(__file__).resolve().parent
FILM = json.loads((PROJECT / "film.json").read_text())
RATE, SHOTS = FILM["rate"], FILM["shots"]
TOTAL = sum(end - start for _, start, end in SHOTS)
HZ = 48000
noise = np.random.default_rng(7)
length = int((TOTAL / RATE + 1.0) * HZ)
buses = {name: np.zeros((length, 2)) for name in ("music", "effects", "room", "voice")}
recordings = foley.bank(PROJECT / "foley")


def second(scene, frame):
    passed = 0
    for name, start, end in SHOTS:
        if name == scene:
            return (passed + frame - start) / RATE
        passed += end - start
    raise KeyError(scene)


def clock(duration):
    return np.arange(round(duration * HZ)) / HZ


def pitch(note):
    return 440.0 * 2 ** ((note - 69) / 12)


def put(bus, at, sound, level=1.0, side=0.0, room=0.0):
    first = int(at * HZ)
    if first < 0 or first >= length:
        return
    sound = sound[: length - first]
    placed = np.stack([sound * math.cos((side + 1) * math.pi / 4), sound * math.sin((side + 1) * math.pi / 4)], 1) * level
    buses[bus][first : first + len(sound)] += placed
    if room:
        buses["room"][first : first + len(sound)] += placed * room


def band(sound, low, high):
    spectrum = np.fft.rfft(sound)
    tones = np.fft.rfftfreq(len(sound), 1 / HZ)
    shape = 1 / (1 + (low / np.maximum(tones, 1e-3)) ** 4) / (1 + (tones / high) ** 4)
    return np.fft.irfft(spectrum * shape, len(sound))


def hiss(duration, low, high):
    made = band(noise.standard_normal(round(duration * HZ)), low, high)
    return made / (np.abs(made).max() + 1e-9)


def fade(sound, attack=0.004, release=0.02):
    count, out = int(attack * HZ), int(release * HZ)
    sound = sound.copy()
    sound[:count] *= np.linspace(0, 1, count)
    sound[-out:] *= np.linspace(1, 0, out)
    return sound


def bass(note, duration=0.46):
    t, f = clock(duration + 0.12), pitch(note)
    body = sum(np.sin(2 * math.pi * f * k * t) * math.exp(-0.5 * k) * np.exp(-t * (2.2 + 1.6 * k)) for k in range(1, 8))
    thumb = hiss(len(t) / HZ, 300, 1800) * np.exp(-t * 90) * 0.18
    return fade(body * 1.5 + thumb, 0.003, 0.08)


def vibe(note, duration=1.6):
    t, f = clock(duration), pitch(note)
    tone = np.sin(2 * math.pi * f * t) * np.exp(-t * 2.0) + 0.28 * np.sin(2 * math.pi * f * 4 * t) * np.exp(-t * 7) + 0.09 * np.sin(2 * math.pi * f * 10 * t) * np.exp(-t * 22)
    return fade(tone * (1 + 0.22 * np.sin(2 * math.pi * 5.4 * t)), 0.002, 0.1)


def brass(note, duration=0.3):
    t, f = clock(duration + 0.1), pitch(note)
    swell = np.minimum(1, t / 0.035) * np.exp(-t * 1.5)
    wobble = 0.004 * np.sin(2 * math.pi * 5.6 * t) * np.minimum(1, t / 0.3)
    phase = 2 * math.pi * f * (t + wobble / 6)
    tone = sum(np.sin(phase * k) / k ** 1.05 * np.minimum(1, t / (0.012 * k)) * np.exp(-t * 0.35 * k) for k in range(1, 13) if f * k < 9000)
    return fade(band(tone * swell, 120, 3400), 0.006, 0.09) * 0.7


def ride(accent=1.0):
    t = clock(0.5)
    metal = sum(np.sin(2 * math.pi * f * t + f) for f in (3127, 4211, 5333, 6151, 7517, 8923)) / 6
    return (metal * np.exp(-t * 13) * 0.4 + hiss(0.5, 5200, 13000) * np.exp(-t * 24)) * accent


def brush():
    t = clock(0.2)
    return hiss(0.2, 1500, 7500) * np.exp(-t * 22) * np.minimum(1, t / 0.006)


def drum(top=120, low=46, duration=0.6, decay=7):
    t = clock(duration)
    fall = low + (top - low) * np.exp(-t * 26)
    return fade(np.sin(2 * math.pi * np.cumsum(fall) / HZ) * np.exp(-t * decay), 0.002, 0.05)


def metal(base, duration=0.8, decay=6, ratios=(1, 2.76, 5.4, 8.93)):
    t = clock(duration)
    return fade(sum(np.sin(2 * math.pi * base * r * t) * np.exp(-t * decay * (1 + i * 0.7)) / (1 + i) for i, r in enumerate(ratios)), 0.001, 0.05)


def click(low=1400, high=7000, decay=160):
    t = clock(0.05)
    return hiss(0.05, low, high) * np.exp(-t * decay)


def whoosh(duration=0.3, low=300, high=2600):
    t = clock(duration) / duration
    return hiss(duration, low, high) * np.sin(math.pi * t ** 1.7) ** 2


def slam(at, weight=1.0, base=190, side=0.0):
    put("effects", at, drum(130, 40, 0.8, 6), 0.75 * weight, side, 0.35)
    put("effects", at, hiss(0.16, 200, 4200) * np.exp(-clock(0.16) * 34), 0.34 * weight, side, 0.4)
    put("effects", at, metal(base, 0.9, 7), 0.16 * weight, side, 0.5)


def pip(at, note=84, level=0.13, side=0.0):
    t = clock(0.11)
    bend = pitch(note) * (1 + 0.5 * np.exp(-t * 60))
    put("effects", at, fade(np.sin(2 * math.pi * np.cumsum(bend) / HZ) * np.exp(-t * 36), 0.002, 0.02), level, side, 0.25)


def boing(at, level=0.2, side=0.0):
    t = clock(0.3)
    bend = 230 + 210 * t / 0.3 + 26 * np.sin(2 * math.pi * 17 * t)
    put("effects", at, fade(np.sin(2 * math.pi * np.cumsum(bend) / HZ) * np.exp(-t * 11), 0.004, 0.05), level, side, 0.2)


def strings(notes, duration, rise=0.0, dark=1800):
    t = clock(duration)
    made = np.zeros(len(t))
    for note in notes:
        for detune in (-0.09, 0.0, 0.08):
            f = pitch(note + detune) * 2 ** (rise * (t / duration) ** 2 / 12)
            phase = 2 * math.pi * np.cumsum(f) / HZ
            made += sum(np.sin(phase * k + detune * 9) / k for k in range(1, 9))
    return band(made, 90, dark) / (len(notes) * 3)


def step_taps(scene, frames, level=0.2, side=0.0):
    for index, frame in enumerate(frames):
        put("effects", second(scene, frame), drum(420 + 60 * (index % 2), 190, 0.07, 45), level, side, 0.1)
        put("effects", second(scene, frame), click(1800, 5200, 210), level * 0.45, side, 0.1)


def recorded(kind, at, level, side=0.0, rate=1.0, longest=None, room=0.12):
    pieces = recordings[kind]
    piece = foley.pitched(pieces[noise.integers(len(pieces))], rate * noise.uniform(0.92, 1.08))
    if longest and len(piece) > longest * HZ:
        piece = fade(piece[: int(longest * HZ)], 0.002, longest * 0.4)
    put("effects", at, piece, level, side, room)


def speak():
    spoken = np.zeros(length)
    for index, line in enumerate(FILM["lines"]):
        with wave.open(str(PROJECT / "voice" / f"{index:02d}.wav")) as sound:
            pace, channels = sound.getframerate(), sound.getnchannels()
            words = np.frombuffer(sound.readframes(sound.getnframes()), "<i2").astype(float)
        words = words.reshape(-1, channels).mean(1) / 32767
        words = np.interp(np.arange(0, len(words) / pace, 1 / HZ), np.arange(len(words)) / pace, words)
        words = band(words, 85, 11000)
        level = np.sqrt((words[np.abs(words) > 0.02] ** 2).mean())
        words = np.tanh(words * 0.17 / level * 1.3) / 1.3
        at = second(line["scene"], line["frame"])
        first = int(at * HZ)
        room_left = spoken[first : first + len(words)]
        room_left += words[: len(room_left)]
        put("voice", at, words, 1.25, 0.0, 0.07)
    reach = int(0.35 * HZ)
    heard = np.cumsum(np.pad((np.abs(spoken) > 0.01).astype(float), (reach, reach)))
    return np.clip((heard[2 * reach :] - heard[: -2 * reach]) / (0.12 * HZ), 0, 1)[:, None]


def reverberate():
    tail = clock(1.7)
    size = 2 ** math.ceil(math.log2(length + len(tail)))
    for channel in range(2):
        answer = band(noise.standard_normal(len(tail)) * np.exp(-tail * 4.4), 180, 5200)
        answer /= np.sqrt((answer**2).sum())
        wet = np.fft.irfft(np.fft.rfft(buses["room"][:, channel], size) * np.fft.rfft(answer, size), size)
        buses["room"][:, channel] = wet[:length]


def finish(path):
    beneath = speak() if FILM["lines"] else np.zeros((length, 1))
    reverberate()
    window = int(0.03 * HZ)
    loud = np.convolve(np.abs(buses["effects"]).max(1), np.ones(window) / window, "same")
    release = np.maximum.reduce([np.roll(loud, step * window) * math.exp(-step / 5) for step in range(12)])
    duck = 1 / (1 + 1.6 * np.clip(release - 0.06, 0, 1))
    mix = buses["music"] * duck[:, None] * (0.8 - 0.5 * beneath)
    mix += buses["effects"] * (1.45 - 0.75 * beneath)
    mix += buses["room"] * 0.55 * (1 - 0.6 * beneath)
    mix += buses["voice"] * 1.5
    mix = np.tanh(mix * 1.15)[: int(TOTAL / RATE * HZ)]
    peak = np.abs(mix).max()
    Path(path).write_bytes((mix * 0.89 / max(peak, 1e-9)).astype("<f4").tobytes())
