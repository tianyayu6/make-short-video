#!/usr/bin/env python3
"""Generate a deterministic, restrained cinematic ambience bed locally."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import soundfile as sf


MOODS = {
    "warm": {
        "chords": (
            (38, 45, 50, 53, 57, 64),
            (34, 41, 46, 50, 53, 57),
            (41, 48, 53, 57, 60, 64),
            (36, 43, 48, 52, 55, 62),
        ),
        "air": 0.0030,
        "brightness": 1.0,
    },
    "dark": {
        "chords": (
            (36, 43, 48, 51, 55, 62),
            (32, 39, 44, 48, 51, 55),
            (34, 41, 46, 50, 53, 58),
            (31, 38, 43, 46, 50, 55),
        ),
        "air": 0.0036,
        "brightness": 0.72,
    },
    "hopeful": {
        "chords": (
            (41, 48, 53, 57, 60, 64),
            (36, 43, 48, 52, 55, 60),
            (38, 45, 50, 53, 57, 62),
            (34, 41, 46, 50, 53, 57),
        ),
        "air": 0.0026,
        "brightness": 1.15,
    },
}


def midi_frequency(note: float) -> float:
    return 440.0 * (2.0 ** ((note - 69.0) / 12.0))


def slow_noise(rng: np.random.Generator, length: int, sample_rate: int, hz: float) -> np.ndarray:
    points = max(8, int(length / sample_rate * hz) + 2)
    anchors = rng.normal(0.0, 1.0, points).astype(np.float32)
    x = np.linspace(0.0, points - 1.0, length, dtype=np.float32)
    return np.interp(x, np.arange(points, dtype=np.float32), anchors).astype(np.float32)


def raised_cosine(local_time: np.ndarray, duration: float, edge: float = 2.8) -> np.ndarray:
    attack = np.clip(local_time / edge, 0.0, 1.0)
    release = np.clip((duration - local_time) / edge, 0.0, 1.0)
    return np.sin(np.minimum(attack, release) * math.pi * 0.5) ** 2


def generate(duration: float, mood: str, seed_text: str, sample_rate: int) -> np.ndarray:
    config = MOODS[mood]
    seed = int.from_bytes(hashlib.sha256(seed_text.encode("utf-8")).digest()[:8], "little")
    rng = np.random.default_rng(seed)
    length = int(round(duration * sample_rate))
    stereo = np.zeros((length, 2), dtype=np.float32)
    chords = config["chords"]
    chord_duration = duration / len(chords)

    for chord_index, chord in enumerate(chords):
        start_time = chord_index * chord_duration
        end_time = min(duration, (chord_index + 1) * chord_duration + 2.4)
        start = int(start_time * sample_rate)
        end = min(length, int(end_time * sample_rate))
        local = np.arange(end - start, dtype=np.float32) / sample_rate
        env = raised_cosine(local, end_time - start_time).astype(np.float32)
        breath = 0.90 + 0.10 * slow_noise(rng, end - start, sample_rate, 0.18)

        for voice_index, note in enumerate(chord):
            frequency = midi_frequency(note)
            detune = 1.0 + rng.uniform(-0.0012, 0.0012)
            phase = rng.uniform(0.0, 2.0 * math.pi)
            tone = (
                np.sin(2.0 * math.pi * frequency * detune * local + phase)
                + (0.10 * config["brightness"])
                * np.sin(2.0 * math.pi * frequency * 2.0 * local + phase * 0.63)
                + (0.035 * config["brightness"])
                * np.sin(2.0 * math.pi * frequency * 3.0 * local + phase * 1.37)
            ).astype(np.float32)
            level = 0.014 if voice_index < 4 else 0.008
            pan = -0.64 + voice_index * (1.28 / max(1, len(chord) - 1))
            left = math.sqrt((1.0 - pan) * 0.5)
            right = math.sqrt((1.0 + pan) * 0.5)
            shaped = tone * env * breath * level
            stereo[start:end, 0] += shaped * left
            stereo[start:end, 1] += shaped * right

    air_fast = slow_noise(rng, length, sample_rate, 45.0)
    air_slow = slow_noise(rng, length, sample_rate, 0.40)
    air = (air_fast * (config["air"] + 0.0012 * air_slow)).astype(np.float32)
    stereo[:, 0] += air
    stereo[:, 1] += np.roll(air, int(0.019 * sample_rate)) * 0.92

    for marker in np.linspace(chord_duration, duration - chord_duration, len(chords) - 1):
        start = max(0, int((marker - 1.1) * sample_rate))
        end = min(length, start + int(2.2 * sample_rate))
        x = np.linspace(0.0, 1.0, end - start, dtype=np.float32)
        envelope = np.sin(math.pi * x) ** 2
        texture = slow_noise(rng, end - start, sample_rate, 22.0)
        stereo[start:end, 0] += texture * envelope * 0.0045
        stereo[start:end, 1] += texture[::-1] * envelope * 0.0040

    dry = stereo.copy()
    for delay_seconds, gain, swap in ((0.31, 0.17, True), (0.47, 0.12, False), (0.73, 0.08, True)):
        shift = int(delay_seconds * sample_rate)
        source = dry[:-shift, ::-1] if swap else dry[:-shift]
        stereo[shift:] += source * gain

    fade_in = min(length, int(2.0 * sample_rate))
    fade_out = min(length, int(3.0 * sample_rate))
    stereo[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)[:, None]
    stereo[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)[:, None]

    rms = float(np.sqrt(np.mean(stereo**2)))
    target_rms = 10.0 ** (-32.0 / 20.0)
    if rms > 1e-9:
        stereo *= target_rms / rms
    peak = float(np.max(np.abs(stereo)))
    if peak > 0.48:
        stereo *= 0.48 / peak
    return stereo.astype(np.float32)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration", type=float, required=True)
    parser.add_argument("--mood", choices=sorted(MOODS), default="warm")
    parser.add_argument("--seed", default="make-short-video")
    parser.add_argument("--sample-rate", type=int, default=48000)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 3.0 < args.duration < 59.0:
        parser.error("duration must be greater than 3 and less than 59 seconds")
    audio = generate(args.duration, args.mood, args.seed, args.sample_rate)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sf.write(args.output, audio, args.sample_rate, subtype="PCM_24")
    print(
        json.dumps(
            {
                "output": str(args.output.resolve()),
                "duration": args.duration,
                "mood": args.mood,
                "sample_rate": args.sample_rate,
                "channels": 2,
                "target_rms_dbfs": -32.0,
                "rhythm": "none",
                "melody": "none",
                "deterministic_seed": args.seed,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
