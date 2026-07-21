#!/usr/bin/env python3
"""Fast local tests for alignment, manifest validation, BGM, and HTML generation."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path


PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def run(command: list[str]) -> None:
    process = subprocess.run(command, text=True, capture_output=True, encoding="utf-8", errors="replace")
    if process.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(command)}\n{process.stdout}\n{process.stderr}")


def main() -> int:
    scripts = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="make-short-video-test-") as raw:
        project = Path(raw)
        for relative in ("audio", "captions", "assets/images", "qa", "renders"):
            (project / relative).mkdir(parents=True, exist_ok=True)
        script = "你好，世界。今天讲一本书，也讲一个人如何走过漫长的时间。"
        (project / "script.txt").write_text(script, encoding="utf-8")
        asr = []
        visible = [char for char in script if char not in "，。！？；：、,.!?;:'\"“”‘’（）()【】[]《》<>—-…· \t\r\n"]
        step = 5.7 / len(visible)
        for index, char in enumerate(visible):
            asr.append({"text": char, "start": index * step, "end": (index + 1) * step, "probability": 0.99})
        asr_path = project / "asr.json"
        asr_path.write_text(json.dumps(asr, ensure_ascii=False), encoding="utf-8")
        (project / "audio/narration.wav").write_bytes(b"RIFF")
        (project / "audio/master.wav").write_bytes(b"RIFF")
        (project / "assets/images/scene-01.png").write_bytes(PNG_1X1)
        (project / "assets/images/scene-02.png").write_bytes(PNG_1X1)

        run(
            [
                sys.executable,
                str(scripts / "align_transcript.py"),
                "--audio",
                str(project / "audio/narration.wav"),
                "--script",
                str(project / "script.txt"),
                "--out-dir",
                str(project / "captions"),
                "--asr-json",
                str(asr_path),
            ]
        )
        run(
            [
                sys.executable,
                str(scripts / "generate_bgm.py"),
                "--duration",
                "6",
                "--mood",
                "warm",
                "--seed",
                "self-test",
                "--output",
                str(project / "audio/bgm.wav"),
            ]
        )
        manifest = {
            "version": 1,
            "meta": {"mode": "book", "title": "测试书", "author": "测试作者"},
            "spec": {"width": 1080, "height": 1920, "fps": 30, "duration": 6.0},
            "design": {
                "palette": {
                    "background": "#171411",
                    "foreground": "#F1E7D5",
                    "accent": "#A55D3B",
                    "muted": "#A89F94",
                },
                "title_font": "KaiTi",
                "caption_font": "Microsoft YaHei",
            },
            "audio": {
                "narration": "audio/narration.wav",
                "bgm": "audio/bgm.wav",
                "master": "audio/master.wav",
                "voice": "zh_CN-xiao_ya-medium",
                "bgm_enabled": True,
            },
            "captions": "captions/captions.json",
            "scenes": [
                {
                    "id": "scene-01",
                    "start": 0.0,
                    "end": 3.0,
                    "image": "assets/images/scene-01.png",
                    "anchor": "你好",
                    "keywords": ["时间"],
                    "motion": "push-in",
                },
                {
                    "id": "scene-02",
                    "start": 3.0,
                    "end": 6.0,
                    "image": "assets/images/scene-02.png",
                    "anchor": "一本书",
                    "keywords": ["走过"],
                    "motion": "pull-out",
                },
            ],
        }
        (project / "project.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        run([sys.executable, str(scripts / "validate_project.py"), str(project)])
        gsap = project / "gsap.min.js"
        gsap.write_text("window.gsap = window.gsap || {};", encoding="utf-8")
        run([sys.executable, str(scripts / "build_composition.py"), str(project), "--gsap", str(gsap)])
        index = (project / "index.html").read_text(encoding="utf-8")
        for required in ("data-composition-id=\"main-video\"", "window.__timelines", "caption-000", "scene-01"):
            if required not in index:
                raise RuntimeError(f"generated HTML is missing {required}")
    print(json.dumps({"ok": True, "tests": ["alignment", "bgm", "manifest", "composition"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
