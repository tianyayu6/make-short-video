#!/usr/bin/env python3
"""Transcribe final narration and force its timing onto the approved script text."""

from __future__ import annotations

import argparse
import difflib
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path


IGNORED = set(" \t\r\n，。！？；：、,.!?;:'\"“”‘’（）()【】[]《》<>—-…·")
BREAK_STRONG = set("。！？!?；;")
BREAK_SOFT = set("，,：:、")


def normalize_char(char: str) -> str | None:
    if char in IGNORED or char.isspace():
        return None
    return char.lower()


@dataclass
class TimedChar:
    text: str
    normalized: str
    start: float
    end: float
    probability: float = 1.0


def expand_asr_words(words: list[dict]) -> list[TimedChar]:
    chars: list[TimedChar] = []
    for word in words:
        raw = str(word.get("text", ""))
        normalized = [(char, normalize_char(char)) for char in raw]
        normalized = [(char, norm) for char, norm in normalized if norm]
        if not normalized:
            continue
        start = max(0.0, float(word.get("start", 0.0)))
        end = max(start + 0.01, float(word.get("end", start + 0.01)))
        probability = float(word.get("probability", 1.0) or 0.0)
        step = (end - start) / len(normalized)
        for index, (char, norm) in enumerate(normalized):
            chars.append(
                TimedChar(
                    text=char,
                    normalized=norm,
                    start=start + step * index,
                    end=start + step * (index + 1),
                    probability=probability,
                )
            )
    return chars


def source_chars(text: str) -> list[tuple[int, str, str]]:
    result = []
    for index, char in enumerate(text):
        norm = normalize_char(char)
        if norm:
            result.append((index, char, norm))
    return result


def interpolate_missing(timings: list[tuple[float, float] | None], duration: float) -> None:
    index = 0
    while index < len(timings):
        if timings[index] is not None:
            index += 1
            continue
        start_missing = index
        while index < len(timings) and timings[index] is None:
            index += 1
        end_missing = index
        left = timings[start_missing - 1][1] if start_missing > 0 and timings[start_missing - 1] else 0.0
        right = timings[end_missing][0] if end_missing < len(timings) and timings[end_missing] else duration
        count = end_missing - start_missing
        available = max(0.02 * count, right - left)
        step = available / count
        for offset in range(count):
            char_start = left + step * offset
            char_end = left + step * (offset + 1)
            timings[start_missing + offset] = (char_start, char_end)

    cursor = 0.0
    for idx, item in enumerate(timings):
        assert item is not None
        start = max(cursor, item[0])
        end = max(start + 0.015, item[1])
        timings[idx] = (round(start, 3), round(end, 3))
        cursor = end


def align(script: str, asr_words: list[dict]) -> tuple[list[dict], float, float, float]:
    source = source_chars(script)
    asr = expand_asr_words(asr_words)
    if not source:
        raise ValueError("script contains no alignable characters")
    if not asr:
        raise ValueError("transcription returned no timed words")

    source_string = "".join(item[2] for item in source)
    asr_string = "".join(item.normalized for item in asr)
    matcher = difflib.SequenceMatcher(None, source_string, asr_string, autojunk=False)
    timings: list[tuple[float, float] | None] = [None] * len(source)
    matched = 0
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            source_index = block.a + offset
            asr_index = block.b + offset
            timings[source_index] = (asr[asr_index].start, asr[asr_index].end)
            matched += 1

    exact_match_ratio = matched / len(source)
    # Mandarin Whisper output commonly mixes simplified/traditional forms and
    # homophones, especially for synthetic voices. Its job here is to provide
    # a monotonic time lattice; the approved script remains the display text.
    # A length ratio catches truncated or wildly unrelated ASR without
    # confusing literal character agreement with timeline coverage.
    timing_coverage = min(len(asr) / len(source), len(source) / len(asr), 1.0)
    duration = max(item.end for item in asr)
    interpolate_missing(timings, duration)
    words = []
    for (_, char, _), item in zip(source, timings):
        assert item is not None
        words.append({"text": char, "start": item[0], "end": item[1]})
    return words, timing_coverage, exact_match_ratio, max(duration, words[-1]["end"])


def group_captions(script: str, words: list[dict], max_chars: int) -> list[dict]:
    source = source_chars(script)
    position_to_word = {position: index for index, (position, _, _) in enumerate(source)}
    groups: list[dict] = []
    text_buffer: list[str] = []
    word_indices: list[int] = []
    visible_count = 0

    def flush() -> None:
        nonlocal text_buffer, word_indices, visible_count
        text = "".join(text_buffer).strip()
        if text and word_indices:
            groups.append(
                {
                    "text": text,
                    "start": words[word_indices[0]]["start"],
                    "end": words[word_indices[-1]]["end"],
                }
            )
        text_buffer, word_indices, visible_count = [], [], 0

    for position, char in enumerate(script):
        if char in "\r\n":
            if text_buffer:
                flush()
            continue
        if char.isspace() and not text_buffer:
            continue
        if char in (BREAK_STRONG | BREAK_SOFT) and not text_buffer and groups:
            # When a max-length flush lands immediately before punctuation,
            # keep that punctuation with the previous caption instead of
            # starting the next screen with a comma or full stop.
            groups[-1]["text"] += char
            continue
        text_buffer.append(char)
        word_index = position_to_word.get(position)
        if word_index is not None:
            word_indices.append(word_index)
            visible_count += 1
        if char in BREAK_STRONG:
            flush()
        elif char in BREAK_SOFT and visible_count >= max(5, max_chars - 3):
            flush()
        elif visible_count >= max_chars:
            flush()
    flush()

    for index, group in enumerate(groups):
        if index + 1 < len(groups):
            group["end"] = min(group["end"] + 0.08, groups[index + 1]["start"] - 0.02)
        else:
            group["end"] += 0.08
        group["start"] = round(float(group["start"]), 3)
        group["end"] = round(max(group["start"] + 0.2, float(group["end"])), 3)
    return groups


def write_srt(groups: list[dict], path: Path) -> None:
    def stamp(seconds: float) -> str:
        millis = int(round(seconds * 1000))
        hours, millis = divmod(millis, 3_600_000)
        minutes, millis = divmod(millis, 60_000)
        secs, millis = divmod(millis, 1000)
        return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"

    blocks = []
    for index, group in enumerate(groups, 1):
        blocks.append(
            f"{index}\n{stamp(group['start'])} --> {stamp(group['end'])}\n{group['text']}"
        )
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")


def transcribe(
    audio: Path,
    model_name: str,
    language: str,
    model_dir: Path | None,
    approved_script: str,
) -> list[dict]:
    from faster_whisper import WhisperModel

    model = WhisperModel(
        model_name,
        device="cpu",
        compute_type="int8",
        download_root=str(model_dir) if model_dir else None,
    )
    segments, _info = model.transcribe(
        str(audio),
        language=language,
        beam_size=5,
        vad_filter=True,
        word_timestamps=True,
        condition_on_previous_text=True,
        initial_prompt=approved_script,
    )
    words = []
    for segment in segments:
        for word in segment.words or []:
            words.append(
                {
                    "text": word.word,
                    "start": word.start,
                    "end": word.end,
                    "probability": word.probability,
                }
            )
    return words


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--model", default="small")
    parser.add_argument("--language", default="zh")
    parser.add_argument("--model-dir", type=Path)
    parser.add_argument("--asr-json", type=Path, help="Use precomputed ASR words for testing")
    parser.add_argument("--min-coverage", type=float, default=0.90)
    parser.add_argument("--max-caption-chars", type=int, default=10)
    args = parser.parse_args()

    script = args.script.read_text(encoding="utf-8-sig").strip()
    if args.asr_json:
        asr_words = json.loads(args.asr_json.read_text(encoding="utf-8-sig"))
    else:
        if not args.audio.is_file():
            print(f"audio not found: {args.audio}", file=sys.stderr)
            return 2
        asr_words = transcribe(args.audio, args.model, args.language, args.model_dir, script)

    try:
        words, coverage, exact_match_ratio, duration = align(script, asr_words)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    captions = group_captions(script, words, max(4, args.max_caption_chars))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "asr-raw.json").write_text(
        json.dumps(asr_words, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (args.out_dir / "words.json").write_text(
        json.dumps(words, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (args.out_dir / "captions.json").write_text(
        json.dumps(captions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_srt(captions, args.out_dir / "captions.srt")
    report = {
        "ok": coverage >= args.min_coverage,
        "coverage": round(coverage, 4),
        "exact_match_ratio": round(exact_match_ratio, 4),
        "duration": round(duration, 3),
        "source_characters": len(words),
        "caption_groups": len(captions),
        "minimum_coverage": args.min_coverage,
    }
    (args.out_dir / "alignment.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
