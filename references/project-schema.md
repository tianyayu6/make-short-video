# Project manifest schema

Create UTF-8 `project.json`. Paths are relative to the project directory and use forward slashes.

```json
{
  "version": 1,
  "meta": {
    "mode": "book",
    "title": "活着",
    "author": "余华",
    "platform": "vertical-short-video",
    "audience": "Chinese adult readers"
  },
  "spec": {
    "width": 1080,
    "height": 1920,
    "fps": 30,
    "duration": 50.0
  },
  "design": {
    "palette": {
      "background": "#171411",
      "foreground": "#F1E7D5",
      "accent": "#E7B38F",
      "muted": "#D4C8B6"
    },
    "title_font": "KaiTi",
    "caption_font": "Microsoft YaHei",
    "transition": "blur-crossfade"
  },
  "audio": {
    "narration": "audio/narration.wav",
    "bgm": "audio/bgm.wav",
    "master": "audio/master.wav",
    "voice": "zh_CN-xiao_ya-medium",
    "bgm_enabled": true
  },
  "captions": "captions/captions.json",
  "scenes": [
    {
      "id": "scene-01",
      "start": 0.0,
      "end": 6.8,
      "image": "assets/images/scene-01.png",
      "anchor": "exact words from script",
      "keywords": ["活着"],
      "motion": "push-in"
    }
  ]
}
```

## Validation rules

- `version` must equal `1`.
- Width and height must be positive; default production requires 1080x1920.
- FPS must be 24, 30, or 60.
- Duration must be greater than 3 and less than 59.
- Scene IDs must be unique and match `scene-NN`.
- Scenes must be sorted, contiguous within 0.08 seconds, non-overlapping, and cover from 0 to duration.
- Every scene must last at least 2.5 seconds.
- Every image and required audio/caption path must exist.
- `keywords` may contain at most three entries; each entry must be 12 Chinese characters or fewer.
- Captions must be sorted, non-overlapping, inside the project duration, and contain no empty group.
- `audio.master` is the only audio used by the composition.
- When the user disables BGM, set `audio.bgm_enabled` to `false` and `audio.bgm` to `null`; `audio.master` still points to the normalized narration master.

The validation script reports all violations in one pass and exits non-zero on any hard error.
