#!/usr/bin/env python3
"""Build a deterministic HyperFrames composition from project.json."""

from __future__ import annotations

import argparse
import html
import json
import shutil
from pathlib import Path


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def json_for_script(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def scene_markup(scene: dict) -> str:
    scene_id = html.escape(scene["id"], quote=True)
    image = html.escape(scene["image"].replace("\\", "/"), quote=True)
    keywords = "".join(
        f'<span class="keyword" data-layout-allow-occlusion>{html.escape(str(word))}</span>'
        for word in (scene.get("keywords") or [])
    )
    return f"""
      <section id="{scene_id}" class="scene" data-layout-allow-overflow>
        <div class="image-frame"><img src="{image}" alt="" crossorigin="anonymous" /></div>
        <div class="scene-shade" data-layout-ignore></div>
        <div class="keyword-stack">{keywords}</div>
      </section>"""


def caption_markup(captions: list[dict]) -> str:
    return "".join(
        f'<div id="caption-{index:03}" class="caption"><span>{html.escape(str(item["text"]))}</span></div>'
        for index, item in enumerate(captions)
    )


def build(project_dir: Path, gsap_source: Path) -> Path:
    project = load_json(project_dir / "project.json")
    captions_path = project_dir / project["captions"]
    captions = load_json(captions_path)
    vendor_dir = project_dir / "vendor"
    vendor_dir.mkdir(parents=True, exist_ok=True)
    if not gsap_source.is_file():
        raise FileNotFoundError(f"GSAP runtime not found: {gsap_source}")
    shutil.copy2(gsap_source, vendor_dir / "gsap.min.js")

    spec = project["spec"]
    meta = project.get("meta") or {}
    design = project.get("design") or {}
    palette = design.get("palette") or {}
    width, height = int(spec["width"]), int(spec["height"])
    duration = float(spec["duration"])
    title = html.escape(str(meta.get("title") or "短视频"))
    author = html.escape(str(meta.get("author") or ""))
    author_markup = f'<div class="author">{author}</div>' if author else ""
    scene_html = "\n".join(scene_markup(scene) for scene in project["scenes"])
    captions_html = caption_markup(captions)
    project_json = json_for_script({"scenes": project["scenes"], "duration": duration})
    captions_json = json_for_script(captions)
    background = palette.get("background", "#171411")
    foreground = palette.get("foreground", "#F1E7D5")
    accent = palette.get("accent", "#A55D3B")
    muted = palette.get("muted", "#A89F94")
    title_font = design.get("title_font", "KaiTi")
    caption_font = design.get("caption_font", "Microsoft YaHei")

    template = r'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>__TITLE__</title>
  <script src="vendor/gsap.min.js"></script>
  <style>
    @font-face { font-family: "KaiTi"; src: local("KaiTi"), local("楷体"); }
    @font-face { font-family: "Microsoft YaHei"; src: local("Microsoft YaHei"), local("微软雅黑"); }
    :root { color-scheme: dark; }
    * { box-sizing: border-box; }
    html, body {
      margin: 0; width: __WIDTH__px; height: __HEIGHT__px; overflow: hidden;
      background-color: __BACKGROUND__; color: __FOREGROUND__;
    }
    #main-video {
      position: relative; width: 100%; height: 100%; overflow: hidden;
      background-color: __BACKGROUND__; font-family: "__CAPTION_FONT__", sans-serif;
    }
    .scene {
      position: absolute; inset: 0; width: 100%; height: 100%; overflow: hidden;
      opacity: 0; background-color: __BACKGROUND__;
    }
    .image-frame { position: absolute; inset: -5%; overflow: hidden; }
    .image-frame img { width: 100%; height: 100%; object-fit: cover; display: block; }
    .scene-shade {
      position: absolute; inset: 0;
      background: linear-gradient(180deg, rgba(23,20,17,.72) 0%, rgba(23,20,17,.10) 30%, rgba(23,20,17,.08) 62%, rgba(23,20,17,.65) 100%);
    }
    #grain {
      position: absolute; inset: -24px; z-index: 30; pointer-events: none; opacity: .20;
      background-image:
        radial-gradient(circle, rgba(241,231,213,.16) 0 1px, rgba(241,231,213,0) 1.4px),
        radial-gradient(circle, rgba(23,20,17,.20) 0 1px, rgba(23,20,17,0) 1.4px);
      background-position: 0 0, 2px 2px; background-size: 4px 4px, 5px 5px;
      mix-blend-mode: soft-light;
    }
    #header {
      position: absolute; z-index: 40; top: 150px; left: 72px; right: 72px; min-height: 280px;
      display: flex; flex-direction: column; align-items: center; justify-content: flex-start;
      padding: 28px 34px 30px; border-radius: 24px; background-color: rgba(23,20,17,.74);
      text-align: center; text-shadow: 0 3px 20px rgba(0,0,0,.70); box-shadow: 0 12px 44px rgba(0,0,0,.18);
    }
    .column-label {
      color: __ACCENT__; font-size: 30px; font-weight: 700; letter-spacing: .24em; margin-bottom: 18px;
    }
    .book-title {
      max-width: 930px; color: __FOREGROUND__; font-family: "__TITLE_FONT__", serif;
      font-size: clamp(70px, 8.2vw, 100px); font-weight: 700; line-height: 1.08; letter-spacing: .04em;
    }
    .author { margin-top: 14px; color: __MUTED__; font-size: 34px; font-weight: 500; letter-spacing: .10em; }
    .keyword-stack {
      position: absolute; z-index: 8; left: 80px; right: 80px; bottom: 410px;
      display: flex; justify-content: center; align-items: center; gap: 18px; flex-wrap: wrap;
    }
    .keyword {
      display: inline-flex; align-items: center; min-height: 58px; padding: 10px 24px;
      color: __FOREGROUND__; background-color: rgba(23,20,17,.58); border: 1px solid rgba(241,231,213,.28);
      border-radius: 999px; font-size: 34px; font-weight: 700; letter-spacing: .05em;
      box-shadow: 0 8px 30px rgba(0,0,0,.22);
    }
    #captions {
      position: absolute; z-index: 50; left: 72px; right: 72px; top: 760px; height: 400px;
      display: flex; align-items: center; justify-content: center; pointer-events: none;
    }
    .caption {
      position: absolute; width: 100%; height: 100%; display: flex; align-items: center; justify-content: center;
      visibility: hidden; opacity: 0; text-align: center;
    }
    .caption span {
      display: inline-block; max-width: 900px; padding: 14px 26px 18px;
      color: __FOREGROUND__; background-color: rgba(23,20,17,.62); border-radius: 18px;
      font-family: "__CAPTION_FONT__", sans-serif; font-size: 60px; font-weight: 700; line-height: 1.34;
      letter-spacing: .015em; text-shadow: 0 2px 12px rgba(0,0,0,.45);
      box-shadow: 0 10px 32px rgba(0,0,0,.20);
    }
  </style>
</head>
<body>
  <div id="main-video" data-composition-id="main-video" data-width="__WIDTH__" data-height="__HEIGHT__" data-start="0" data-duration="__DURATION__">
__SCENES__
    <div id="grain" data-layout-ignore></div>
    <header id="header">
      <div class="column-label">一 分 钟 读 一 本 书</div>
      <div class="book-title">__TITLE__</div>
      __AUTHOR__
    </header>
    <div id="captions">__CAPTIONS__</div>
    <script>
      window.__timelines = window.__timelines || {};
      var PROJECT = __PROJECT_JSON__;
      var CAPTIONS = __CAPTIONS_JSON__;
      var tl = gsap.timeline({ paused: true });
      tl.set(".scene", { opacity: 0 }, 0);
      tl.from("#header", { y: -42, opacity: 0, duration: .72, ease: "power3.out" }, .18);
      tl.fromTo("#grain", { x: -8, y: -6 }, { x: 8, y: 6, duration: PROJECT.duration, ease: "none" }, 0);

      PROJECT.scenes.forEach(function(scene, index) {
        var selector = "#" + scene.id;
        var imageSelector = selector + " img";
        var start = Number(scene.start);
        var end = Number(scene.end);
        var length = Math.max(.5, end - start);
        if (index === 0) {
          tl.fromTo(selector, { opacity: 0, filter: "blur(14px)" }, { opacity: 1, filter: "blur(0px)", duration: .62, ease: "sine.inOut" }, .08);
        } else {
          var previous = "#" + PROJECT.scenes[index - 1].id;
          tl.to(previous, { opacity: 0, filter: "blur(12px)", duration: .55, ease: "sine.inOut" }, start);
          tl.fromTo(selector, { opacity: 0, filter: "blur(14px)" }, { opacity: 1, filter: "blur(0px)", duration: .58, ease: "sine.inOut" }, start);
        }

        var fromVars = { scale: 1.07, xPercent: 0, yPercent: 0 };
        var toVars = { scale: 1.14, xPercent: 0, yPercent: 0, duration: length, ease: "none" };
        if (scene.motion === "pull-out") { fromVars.scale = 1.16; toVars.scale = 1.07; }
        if (scene.motion === "pan-left") { fromVars.xPercent = 2.5; toVars.xPercent = -2.5; }
        if (scene.motion === "pan-right") { fromVars.xPercent = -2.5; toVars.xPercent = 2.5; }
        tl.fromTo(imageSelector, fromVars, toVars, start);

        if ((scene.keywords || []).length > 0) {
          var keywordSelector = selector + " .keyword";
          tl.from(keywordSelector, { y: 28, opacity: 0, scale: .94, duration: .48, stagger: .13, ease: "power2.out" }, start + .42);
        }
      });

      CAPTIONS.forEach(function(group, index) {
        var selector = "#caption-" + String(index).padStart(3, "0");
        var start = Number(group.start);
        var end = Number(group.end);
        tl.set(selector, { opacity: 0, visibility: "hidden" }, 0);
        tl.set(selector, { visibility: "visible" }, start);
        tl.fromTo(selector, { opacity: 0, y: 18, scale: .98 }, { opacity: 1, y: 0, scale: 1, duration: .18, ease: "power2.out" }, start);
        tl.to(selector, { opacity: 0, scale: .98, duration: .12, ease: "power2.in" }, Math.max(start + .2, end - .12));
        tl.set(selector, { opacity: 0, visibility: "hidden" }, end);
      });

      tl.to("#header, #captions, .scene", { opacity: 0, duration: .72, ease: "power1.inOut" }, Math.max(0, PROJECT.duration - .72));
      window.__timelines["main-video"] = tl;
    </script>
  </div>
</body>
</html>
'''
    replacements = {
        "__TITLE__": title,
        "__AUTHOR__": author_markup,
        "__WIDTH__": str(width),
        "__HEIGHT__": str(height),
        "__DURATION__": f"{duration:.3f}",
        "__BACKGROUND__": background,
        "__FOREGROUND__": foreground,
        "__ACCENT__": accent,
        "__MUTED__": muted,
        "__TITLE_FONT__": str(title_font).replace('"', ""),
        "__CAPTION_FONT__": str(caption_font).replace('"', ""),
        "__SCENES__": scene_html,
        "__CAPTIONS__": captions_html,
        "__PROJECT_JSON__": project_json,
        "__CAPTIONS_JSON__": captions_json,
    }
    for key, value in replacements.items():
        template = template.replace(key, value)
    output = project_dir / "index.html"
    output.write_text(template, encoding="utf-8")
    return output


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project_dir", type=Path)
    parser.add_argument("--gsap", type=Path, required=True)
    args = parser.parse_args()
    output = build(args.project_dir.resolve(), args.gsap.resolve())
    print(json.dumps({"index": str(output), "ok": True}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
