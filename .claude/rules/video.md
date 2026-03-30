# Video Production Rules

## Format
- Default: 9:16 vertical (1080x1920) for TikTok/YouTube Shorts/Reels
- Frame rate: 30fps
- Codec: H.264 video (CRF 18), AAC audio (320K bitrate)
- Pixel format: yuv420p (for VLC/mpv compatibility)
- Max duration: 60 seconds
- Remotion version: 4.0.441 (all @remotion/* packages must match)

## Scene Templates (8 types)
1. `TITLE_CARD` — Bold headline + gradient background
2. `MAP_HIGHLIGHT` — Country/region zoom with pulse animation
3. `DATA_CHART` — Animated bar/line/pie chart
4. `TIMELINE` — Horizontal scrolling event timeline
5. `COMPARISON` — Side-by-side stats or entities
6. `QUOTE_CARD` — Styled attribution quote
7. `KINETIC_TEXT` — Word-by-word text animation (default fallback)
8. `PHOTO_MONTAGE` — Ken Burns effect on photos

## Audio Layers
1. Voiceover (primary) — TTS from script
2. Background music (low volume, ducked under voice)
3. Transition SFX (subtle whooshes between scenes)

## Script Beat Structure
| Seconds | Beat | Words |
|---------|------|-------|
| 0-5 | Hook | ~15 |
| 5-15 | Context | ~30 |
| 15-40 | Explanation | ~70 |
| 40-55 | Implication | ~25 |
| 55-60 | CTA | ~10 |
Total: ~150 words at ~2.7 words/sec TTS pace
