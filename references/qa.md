# Quality gates

Do not deliver on command success alone. Pass every hard gate and inspect the rendered contact sheet.

## Automated gates

1. Run `validate_project.py` before generating HTML.
2. Run HyperFrames `lint` and `check --at-transitions`; `check` is the current consolidated replacement for the deprecated `validate` and `inspect` commands in the pinned runtime.
3. Render a draft before a final.
4. Run `qa_video.py` on every render.

Hard requirements:

- duration >3 and <59 seconds;
- 1080x1920 unless explicitly overridden;
- 30 fps unless explicitly overridden;
- H.264 video and AAC audio in the final MP4;
- at least one audio stream;
- integrated loudness between -18 and -14 LUFS when measurable;
- true peak at or below -0.5 dBTP when measurable;
- all caption groups contained in the duration, non-overlapping, and killed at their end;
- no missing scene image or blank media path;
- no HyperFrames overflow or contrast error.

Warnings require review but do not automatically block when the project explicitly overrides the default specification.

## Contact-sheet review

Open the contact sheet with `view_image`. Check:

- the first second communicates the hook;
- the book title/author are readable and do not cover a face;
- every scene has a visible subject and intentional crop;
- recurring people, era, wardrobe, and palette remain consistent;
- captions sit on quiet image areas and fit in two lines;
- images contain no accidental letters, watermark, logo, QR code, or UI;
- no scene resembles a full presentation slide;
- the middle does not become static;
- the final frame closes cleanly without stale captions.

Fix at most one automatic QA cycle. If the second draft still fails, stop and report the exact remaining issue instead of silently lowering the standard.

## Versioning

Use the first unused integer:

```text
renders/draft-v1.mp4
renders/draft-v2.mp4
renders/final-v1.mp4
qa/report-draft-v1.json
qa/contact-draft-v1.jpg
```

Never delete or overwrite earlier versions.
