"""Makes the five sounds of CROSSROADS in page/sounds/, out of nothing but sine waves and quiet noise. So they are ours.

Run it again after a change: python build/sounds.py
Glass, paper, wood: soft at both ends, never louder than half of the full scale.
"""
from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

RATE = 44100
PLACE = Path(__file__).resolve().parents[1] / "page" / "sounds"
Sound = list[float]


def silence(seconds: float) -> Sound:
    return [0.0] * int(RATE * seconds)


def add(ground: Sound, part: Sound, at: float, loud: float = 1.0) -> None:
    begin = int(RATE * at)
    for i, value in enumerate(part[:max(0, len(ground) - begin)]):
        ground[begin + i] += value * loud


def body(seconds: float, tones: list[tuple[float, float, float]], rise: float = 0.004, fall: float = 0.0) -> Sound:
    """Something that was touched: tones with their height, loudness and the time in which they fade. `fall` lets the height sink at the beginning."""
    made = silence(seconds)
    for height, loud, fade in tones:
        turn = 0.0
        for i in range(len(made)):
            t = i / RATE
            turn += 2 * math.pi * height * (1 + fall * math.exp(-t / 0.02)) / RATE
            made[i] += loud * math.sin(turn) * math.exp(-t / fade) * min(1.0, t / rise)
    return made


def rustle(seconds: float, soft: float, seed: int, swell: float) -> Sound:
    """Paper: noise with its sharp part taken away, that swells and sinks a few times."""
    dice, made, low, lower = random.Random(seed), silence(seconds), 0.0, 0.0
    for i in range(len(made)):
        t = i / len(made)
        low += soft * (dice.uniform(-1, 1) - low)
        lower += 0.04 * (low - lower)
        made[i] = (low - lower) * math.sin(math.pi * t) ** 2 * (0.6 + 0.4 * math.sin(2 * math.pi * swell * t))
    return made


def glass(height: float) -> Sound:
    """A drop on glass. The upper tones of a glass are no multiples of the lowest one."""
    return body(0.5, [(height, 0.6, 0.13), (height * 2.32, 0.16, 0.06), (height * 4.25, 0.04, 0.025)], 0.005, 0.03)


def wood(height: float) -> Sound:
    return body(0.25, [(height, 0.8, 0.045), (height * 1.58, 0.3, 0.025), (height * 2.9, 0.08, 0.01)], 0.003, 0.15)


def message() -> Sound:
    made = silence(0.5)
    add(made, glass(880), 0)
    return made


def question() -> Sound:
    made = silence(0.75)
    add(made, glass(784), 0)
    add(made, glass(1046.5), 0.19, 0.9)
    return made


def notice() -> Sound:
    made = silence(0.62)
    add(made, rustle(0.34, 0.3, 3, 3), 0, 1.0)
    add(made, wood(210), 0.31, 0.55)
    add(made, rustle(0.16, 0.25, 5, 1), 0.36, 0.3)
    return made


def done() -> Sound:
    made = silence(0.9)
    add(made, rustle(0.2, 0.1, 7, 1), 0, 0.5)
    add(made, body(0.5, [(98, 0.8, 0.12), (147, 0.25, 0.08)], 0.012, 0.25), 0.1)
    for height, late in ((1174.7, 0.24), (1568, 0.3)):
        add(made, body(0.6, [(height, 0.13, 0.16), (height * 2.32, 0.02, 0.06)], 0.02), late)
    return made


def lost() -> Sound:
    made = silence(0.5)
    add(made, wood(170), 0)
    add(made, wood(150), 0.2, 0.85)
    return made


LOUD = {"message": 0.30, "question": 0.30, "notice": 0.34, "done": 0.38, "lost": 0.36}


def write(name: str, sound: Sound) -> None:
    most, last = max(abs(v) for v in sound), int(RATE * 0.03)
    ready = [v / most * LOUD[name] * min(1.0, (len(sound) - 1 - i) / last) for i, v in enumerate(sound)]
    PLACE.mkdir(parents=True, exist_ok=True)
    with wave.open(str(PLACE / f"{name}.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(b"".join(struct.pack("<h", round(v * 32767)) for v in ready))


if __name__ == "__main__":
    for make in (message, question, notice, done, lost):
        write(make.__name__, make())
