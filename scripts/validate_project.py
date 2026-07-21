#!/usr/bin/env python3
"""Validate a make-short-video project manifest and caption timeline."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


SCENE_ID = re.compile(r"^scene-\d{2}$")


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise ValueError(f"missing file: {path}") from None
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {path}: {exc}") from None


def resolve(project_dir: Path, raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else project_dir / path


def validate(project_dir: Path) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    manifest_path = project_dir / "project.json"
    try:
        data = load_json(manifest_path)
    except ValueError as exc:
        return {"ok": False, "errors": [str(exc)], "warnings": []}

    if data.get("version") != 1:
        errors.append("version must equal 1")

    spec = data.get("spec") or {}
    width = spec.get("width")
    height = spec.get("height")
    fps = spec.get("fps")
    duration = spec.get("duration")
    if not isinstance(width, int) or width <= 0:
        errors.append("spec.width must be a positive integer")
    if not isinstance(height, int) or height <= 0:
        errors.append("spec.height must be a positive integer")
    if fps not in (24, 30, 60):
        errors.append("spec.fps must be 24, 30, or 60")
    if not isinstance(duration, (int, float)) or not 3 < float(duration) < 59:
        errors.append("spec.duration must be greater than 3 and less than 59")
        duration = 0.0
    else:
        duration = float(duration)

    if (width, height) != (1080, 1920):
        warnings.append("non-default resolution; confirm the user explicitly requested it")
    if fps != 30:
        warnings.append("non-default frame rate; confirm the user explicitly requested it")

    audio = data.get("audio") or {}
    for key in ("narration", "master"):
        raw = audio.get(key)
        if not raw:
            errors.append(f"audio.{key} is required")
        elif not resolve(project_dir, raw).is_file():
            errors.append(f"audio.{key} does not exist: {raw}")
    if audio.get("bgm_enabled"):
        raw = audio.get("bgm")
        if not raw or not resolve(project_dir, raw).is_file():
            errors.append("audio.bgm_enabled is true but audio.bgm is missing")

    caption_ref = data.get("captions")
    captions = []
    if not caption_ref:
        errors.append("captions path is required")
    else:
        try:
            captions = load_json(resolve(project_dir, caption_ref))
        except ValueError as exc:
            errors.append(str(exc))
    if captions and not isinstance(captions, list):
        errors.append("captions JSON must be an array")
        captions = []

    last_end = -1.0
    for idx, item in enumerate(captions):
        if not isinstance(item, dict):
            errors.append(f"caption {idx} must be an object")
            continue
        text = str(item.get("text", "")).strip()
        start = item.get("start")
        end = item.get("end")
        if not text:
            errors.append(f"caption {idx} is empty")
        if not isinstance(start, (int, float)) or not isinstance(end, (int, float)):
            errors.append(f"caption {idx} requires numeric start/end")
            continue
        start, end = float(start), float(end)
        if start < 0 or end <= start or end > duration + 0.08:
            errors.append(f"caption {idx} timing is outside the project duration")
        if start < last_end - 0.015:
            errors.append(f"caption {idx} overlaps the previous caption")
        last_end = max(last_end, end)

    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        errors.append("scenes must be a non-empty array")
        scenes = []
    seen_ids: set[str] = set()
    previous_end = 0.0
    for idx, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            errors.append(f"scene {idx} must be an object")
            continue
        scene_id = scene.get("id")
        if not isinstance(scene_id, str) or not SCENE_ID.match(scene_id):
            errors.append(f"scene {idx} has invalid id")
        elif scene_id in seen_ids:
            errors.append(f"duplicate scene id: {scene_id}")
        else:
            seen_ids.add(scene_id)
        start, end = scene.get("start"), scene.get("end")
        if not isinstance(start, (int, float)) or not isinstance(end, (int, float)):
            errors.append(f"{scene_id or idx} requires numeric start/end")
            continue
        start, end = float(start), float(end)
        if abs(start - previous_end) > 0.08:
            errors.append(f"{scene_id or idx} is not contiguous with the previous scene")
        if end <= start or end - start < 2.5:
            errors.append(f"{scene_id or idx} must last at least 2.5 seconds")
        if end > duration + 0.08:
            errors.append(f"{scene_id or idx} exceeds the project duration")
        previous_end = end
        image = scene.get("image")
        if not image or not resolve(project_dir, image).is_file():
            errors.append(f"{scene_id or idx} image does not exist: {image}")
        keywords = scene.get("keywords") or []
        if not isinstance(keywords, list) or len(keywords) > 3:
            errors.append(f"{scene_id or idx} keywords must contain at most three entries")
        else:
            for word in keywords:
                if not isinstance(word, str) or len(word.strip()) > 12:
                    errors.append(f"{scene_id or idx} contains an invalid keyword")
        if scene.get("motion") not in ("push-in", "pull-out", "pan-left", "pan-right"):
            errors.append(f"{scene_id or idx} has unsupported motion")
    if scenes and abs(previous_end - duration) > 0.08:
        errors.append("scenes do not cover the complete project duration")

    return {
        "ok": not errors,
        "project": str(project_dir),
        "errors": errors,
        "warnings": warnings,
        "summary": {
            "duration": duration,
            "scenes": len(scenes),
            "captions": len(captions),
            "resolution": f"{width}x{height}",
            "fps": fps,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project_dir", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    project_dir = args.project_dir.resolve()
    result = validate(project_dir)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    print(rendered)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + "\n", encoding="utf-8")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
