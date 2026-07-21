# Reusable component library

Use this catalog when choosing an existing component. Update it only when the user explicitly asks to update the skill from an approved run.

| Component | Use | Avoid |
|---|---|---|
| cinematic-book-default | Reflective book or idea storytelling with warm dark imagery | Bright product launches or children's content |
| blur-crossfade | Related narrative beats and calm continuity | High-energy promo pacing |
| editorial-push | One major topic shift or emotional turn | Every transition |
| slow-push-in | Emotional intimacy, discovery, emphasis | Already tight portraits |
| slow-pull-out | Isolation, consequence, conclusion | Small unreadable subjects |
| lateral-pan | Travel, passage of time, relationship between subjects | Flat centered compositions with no side detail |
| warm-ambient | Reflective, humane, literary subjects | Tense technical explainers |
| dark-ambient | Loss, suspense, moral tension | Cheerful lifestyle content |
| hopeful-ambient | Recovery, possibility, gentle CTA | Tragic ending without release |
| piper-xiao-ya | Natural local Mandarin female narration with context-aware polyphone handling | Highly theatrical character acting or unrestricted commercial use without checking the model license |
| restrained-cinematic-bed | Low-presence, rhythm-free ambience under reflective narration | Promos that need a beat, hook melody, or dance rhythm |

## Stable lessons

- Build around final narration timing, never estimated sentence order.
- Generate continuous narration once; do not concatenate sentence-level TTS.
- Use original script text to correct ASR while retaining ASR timing.
- Put full sentences only in captions; let images and motion carry meaning.
- Inspect actual frames after automated checks.
- Preserve earlier renders and source assets.
- Prefer Piper `zh_CN-xiao_ya-medium` over the legacy Kokoro Chinese chain for default Mandarin narration; require at least 0.90 exact text match after final processing.
- Keep narration processing light. Do not use heavy compression to disguise an unnatural voice.
- Keep the default music bed rhythm-free and melody-free, around -32 dBFS RMS before mixing, with gentle voice ducking.
