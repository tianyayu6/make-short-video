# Production workflow

## 1. Parse the brief

For book mode, first perform a read-only title/author/ISBN identity preflight. If multiple plausible works match or reliable identity facts are insufficient, ask one concise question before creating the project directory or `brief.json`. Continue with this section only after the work is resolved.

Write `brief.json` with:

- `mode`: `book` or `general`
- `request`: the original user sentence
- `title`, `author`, `platform`, `audience`
- `duration_target`, `voice`, `bgm`, `captions`, `cta`
- `style_overrides` and `output_root`

Defaults are 50 seconds, Chinese, 9:16, general adult short-video viewers, Piper `zh_CN-xiao_ya-medium`, restrained BGM on, captions on, and no hard-sell CTA. Explicit user instructions override defaults.

## 2. Research

For a book, confirm title and author first. If more than one plausible work matches, ask one question before research. Use at least two independent reliable sources for factual plot or publication claims when practical. A publisher or author source can stand alone for basic metadata.

Write `sources.md` as a claim ledger:

```markdown
# Sources

## Confirmed identity
- Title:
- Author:

## Claims used
- Claim: ...
  Source: https://...
  Support: concise paraphrase
```

Do not quote protected book text. Paraphrase themes and events.

## 3. Select an angle

Generate three genuinely different angles. Save their hook, target viewer, emotional promise, factual support, visual concept, and 1-5 scores to `angles.json`. Score these dimensions:

- immediate hook;
- factual confidence;
- visual potential;
- natural spoken Chinese;
- fit with the user's request.

Choose the highest total. Break ties using factual confidence, then naturalness.

## 4. Write the narration

Use 180-220 Chinese characters for 45-55 seconds. Start with a concrete tension, image, or question. Build one coherent thought and close without a forced sale.

Before saving `script.txt`, reject:

- invented quotes or unverifiable superlatives;
- catalog/contents summaries;
- repeated “不是……而是……” constructions;
- empty motivational conclusions;
- dense lists and excessive parallel clauses;
- claims not present in `sources.md` or user context.

## 5. Create the storyboard

Create 6-8 beats for the default duration, or 4-6 beats when the requested video is under 35 seconds. This duration-specific rule takes precedence over the default. Each beat contains:

```json
{
  "id": "scene-01",
  "purpose": "what changes for the viewer",
  "anchor": "exact phrase from script.txt",
  "image_prompt": "native 9:16 visual prompt",
  "keywords": ["one", "two"],
  "motion": "push-in|pull-out|pan-left|pan-right"
}
```

The first anchor must match the opening text. Every later anchor must occur once and appear in narration order. Do not assign timestamps until the final narration is aligned.

Generate and inspect one raster image per beat with Codex built-in `image_gen`. Copy accepted files into `assets/images/scene-NN.png`. Use the first accepted image as a style reference for subsequent images. Never use the CLI image generator or an API key.

## 6. Create final narration and captions

Run the whole `script.txt` through the local voice once. Post-process the result before alignment; alignment must use the same `narration.wav` that will enter the final mix.

Normally run `prepare_audio.ps1`; it performs TTS, post-processing, alignment, BGM generation, and the final local mix. For alignment-only recovery, run:

```powershell
<runtime-python> <skill>/scripts/align_transcript.py `
  --audio audio/narration.wav `
  --script script.txt `
  --out-dir captions `
  --model small `
  --language zh
```

Use `captions/words.json` and `captions/captions.json`. If coverage or exact text match is below 0.90, correct pronunciation or regenerate audio. Do not hand-invent timing.

## 7. Schedule scenes

Locate each storyboard anchor in the aligned source characters. Set its scene start to the anchor's first character timestamp. Set each scene end to the next scene start; set the final end to the narration duration. Require at least 2.5 seconds per scene. Merge weak/short beats rather than forcing rapid cuts.

Create `project.json` using [project-schema.md](project-schema.md).

## 8. Build audio master

Generate BGM locally with the selected mood and exact narration duration. Default to a rhythm-free, melody-free ambience bed at roughly -32 dBFS RMS; mix it below narration with gentle FFmpeg side-chain compression. Target integrated loudness near -16 LUFS and true peak below -1 dBTP. If BGM is disabled, use the already-normalized narration as `audio/master.wav` without a second loudness pass.

## 9. Draft, inspect, final

Run `render_project.ps1 -Mode draft`. Inspect the contact sheet, not only command success. Fix layout, unsafe crops, visual discontinuity, unreadable text, stale captions, or blank media once. Re-run draft, then run `-Mode final`.

Keep `draft-vN.mp4` and `final-vN.mp4`; choose the first unused version number. Do not overwrite.

## Resume rules

- If research fails, keep `brief.json` and `sources.md`.
- If image generation fails, keep all accepted prior images and `storyboard.json`.
- If TTS or alignment fails, keep `script.txt` and audio diagnostics.
- If rendering fails, keep the entire HyperFrames project and QA logs.
- Resume from the first missing or failed checkpoint; do not repeat completed expensive steps.
