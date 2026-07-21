#!/usr/bin/env python3
"""Probe a rendered video, audit core delivery specs, and create a contact sheet."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, text=True, capture_output=True, encoding="utf-8", errors="replace")


def parse_rate(raw: str) -> float:
    try:
        return float(Fraction(raw))
    except (ValueError, ZeroDivisionError):
        return 0.0


def loudness(ffmpeg: str, video: Path) -> dict | None:
    process = run(
        [
            ffmpeg,
            "-hide_banner",
            "-nostats",
            "-i",
            str(video),
            "-af",
            "loudnorm=I=-16:TP=-1:LRA=8:print_format=json",
            "-f",
            "null",
            os.devnull,
        ]
    )
    matches = re.findall(r'\{\s*"input_i".*?\}', process.stderr, flags=re.DOTALL)
    if not matches:
        return None
    try:
        data = json.loads(matches[-1])
        return {
            "integrated_lufs": float(data["input_i"]),
            "true_peak_dbtp": float(data["input_tp"]),
            "loudness_range": float(data["input_lra"]),
        }
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--contact-sheet", type=Path, required=True)
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--max-duration", type=float, default=59.0)
    parser.add_argument("--final", action="store_true")
    parser.add_argument(
        "--times",
        help="Comma-separated representative timestamps; use scene midpoints plus an ending frame",
    )
    args = parser.parse_args()

    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    if not ffprobe or not ffmpeg:
        print("ffmpeg/ffprobe not found", file=sys.stderr)
        return 2
    video = args.video.resolve()
    if not video.is_file():
        print(f"video not found: {video}", file=sys.stderr)
        return 2

    probe = run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(video),
        ]
    )
    if probe.returncode != 0:
        print(probe.stderr, file=sys.stderr)
        return 2
    data = json.loads(probe.stdout)
    streams = data.get("streams") or []
    video_streams = [stream for stream in streams if stream.get("codec_type") == "video"]
    audio_streams = [stream for stream in streams if stream.get("codec_type") == "audio"]
    errors: list[str] = []
    warnings: list[str] = []
    if not video_streams:
        errors.append("no video stream")
        primary_video = {}
    else:
        primary_video = video_streams[0]
    if not audio_streams:
        errors.append("no audio stream")
        primary_audio = {}
    else:
        primary_audio = audio_streams[0]

    width = int(primary_video.get("width") or 0)
    height = int(primary_video.get("height") or 0)
    fps = parse_rate(primary_video.get("avg_frame_rate") or primary_video.get("r_frame_rate") or "0")
    duration = float((data.get("format") or {}).get("duration") or primary_video.get("duration") or 0.0)
    if (width, height) != (args.width, args.height):
        errors.append(f"resolution is {width}x{height}, expected {args.width}x{args.height}")
    if abs(fps - args.fps) > 0.15:
        errors.append(f"frame rate is {fps:.3f}, expected {args.fps:.3f}")
    if not 3.0 < duration < args.max_duration:
        errors.append(f"duration {duration:.3f}s is outside 3-{args.max_duration}s")
    if args.final and primary_video.get("codec_name") != "h264":
        errors.append(f"final video codec is {primary_video.get('codec_name')}, expected h264")
    if args.final and primary_audio.get("codec_name") != "aac":
        errors.append(f"final audio codec is {primary_audio.get('codec_name')}, expected aac")

    audio_measure = loudness(ffmpeg, video) if audio_streams else None
    if audio_measure:
        if not -18.0 <= audio_measure["integrated_lufs"] <= -14.0:
            errors.append(f"integrated loudness is {audio_measure['integrated_lufs']:.2f} LUFS")
        if audio_measure["true_peak_dbtp"] > -0.5:
            errors.append(f"true peak is {audio_measure['true_peak_dbtp']:.2f} dBTP")
    else:
        warnings.append("loudness could not be measured")

    args.contact_sheet.parent.mkdir(parents=True, exist_ok=True)
    if args.times:
        try:
            requested_times = [float(item.strip()) for item in args.times.split(",") if item.strip()]
        except ValueError:
            requested_times = []
            errors.append("representative contact-sheet timestamps are invalid")
        requested_times = sorted({min(max(0.0, item), max(0.0, duration - 0.001)) for item in requested_times})
        frame_numbers = sorted({int(round(item * max(fps, 1.0))) for item in requested_times})
        if frame_numbers:
            expression = "+".join(f"eq(n\\,{frame})" for frame in frame_numbers)
            sampling = f"select={expression}"
        else:
            sampling = f"fps={max(0.01, 9.0 / max(duration, 1.0)):.6f}"
    else:
        requested_times = []
        sampling = f"fps={max(0.01, 9.0 / max(duration, 1.0)):.6f}"
    vf = (
        f"{sampling},scale=270:480:force_original_aspect_ratio=decrease,"
        "pad=270:480:(ow-iw)/2:(oh-ih)/2:color=0x171411,tile=3x3"
    )
    sheet = run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(video),
            "-vf",
            vf,
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(args.contact_sheet),
        ]
    )
    if sheet.returncode != 0 or not args.contact_sheet.is_file():
        errors.append("contact sheet generation failed")
        warnings.append(sheet.stderr.strip())

    report = {
        "ok": not errors,
        "video": str(video),
        "errors": errors,
        "warnings": warnings,
        "media": {
            "duration": round(duration, 3),
            "width": width,
            "height": height,
            "fps": round(fps, 3),
            "video_codec": primary_video.get("codec_name"),
            "audio_codec": primary_audio.get("codec_name"),
            "audio_channels": primary_audio.get("channels"),
        },
        "loudness": audio_measure,
        "contact_sheet": str(args.contact_sheet.resolve()),
        "contact_sheet_times": requested_times,
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
