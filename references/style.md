# Default cinematic book style

Use this style when the user provides no visual reference or chooses an approximate default.

## Visual identity

- Register: cinematic editorial storytelling, reflective rather than promotional.
- Palette: charcoal brown `#171411`, warm paper `#F1E7D5`, muted rust `#A55D3B`, fog gray `#A89F94`, deep olive `#414437`.
- Typography: `KaiTi` for short titles and `Microsoft YaHei` for captions and metadata. Use one expressive voice and one neutral voice.
- Motion: restrained push-ins, pull-outs, lateral pans, shallow parallax, and blur crossfades. Avoid bounce, neon UI, card grids, and template-like slide reveals.
- Texture: subtle grain and vignette. Never use full-screen blue-purple gradients.

## Portrait safe zones at 1080x1920

- Outer safety margin: 72 px on left and right.
- Header band: y=150-430. Place column label, book title, and author here. Do not place faces, hands, or key objects behind it.
- Caption band: y=760-1160. Keep this area visually quiet: wall, sky, mist, water, table, or other low-detail texture.
- Bottom exclusion: last 300 px must not carry essential text or meaning.
- Put faces, hands, actions, and key objects in the lower middle or side areas without crossing the caption band.

## Text rules

- Put complete sentences only in captions.
- Keep at most three scene keywords and five total text elements visible.
- Use 52-66 px captions with a maximum width of 900 px and two lines.
- Use 70-100 px title text. Fit long titles instead of forcing manual line breaks.
- Give every text element an entrance. Keep the header persistent after its entrance.
- Show one caption group at a time and hard-hide it at its end timestamp.

## Scene rhythm

- Use 6-8 scenes over 45-55 seconds.
- Keep each scene at least 2.5 seconds.
- Maintain continuous image motion; no still frame may remain perceptually static for more than 3 seconds.
- Use blur crossfade for 60-70% of transitions and one restrained push or light-leak accent at the emotional turn.
- Do not animate individual elements out before a scene transition. The transition performs the visual handoff.
- Fade to black only in the final 0.6-0.9 seconds.

## Script-to-image prompt contract

Use the following structure for every scene:

```text
Use case: illustration-story or photorealistic-natural
Asset type: 9:16 short-video scene
Primary request: <one concrete narrative moment>
Scene/backdrop: <place and period>
Subject: <person/object and visible action>
Style/medium: cinematic editorial realism, warm dark low-saturation palette
Composition/framing: native 9:16 portrait; reserve calm negative space in the header and caption bands
Lighting/mood: <specific light and emotion>
Consistency: match the accepted style anchor, recurring characters, era, wardrobe, and palette
Constraints: no text, no letters, no numbers, no logos, no watermark, no QR code, no UI; keep faces and key actions outside caption space
```

Describe visible facts, not abstract slogans. Let motion and composition explain the idea; do not ask the image model to render diagrams containing text.

## Audio character

- Use continuous Mandarin female narration at speed 0.95-1.05.
- Post-process subtly: remove rumble, control harshness, apply light compression, and normalize. Do not use obvious pitch shifting.
- Keep BGM roughly 18-24 dB below narration and duck it during speech.
- Use no more than three accent sound effects. Each must mark a structural beat; omit any effect without a clear purpose.
