# Sound

## Narration

`python tts.py [voice_id] [speed]` reads `## Script` from SCRIPT.md.  Default voice Liam (light, friendly);
speed 1.1-1.2 suits shorts.  ~2.6 words/s at 1.18.  Output: `voice/voice.mp3`, `voice/words.json`.
Regenerating changes every timing, so do it before animating, not after.

## Foley

`python sfx.py` makes the built-in library (desk, body, footsteps, outdoor ambience beds, UI).  New sounds:
`python sfx.py name "description" seconds`.  Prompts that come out crisp: name the source, the action, the mic
("close Foley", "close-up recording"), and add "clean, no music".  Keep one-shots short (0.4-1.5 s).
Costs ElevenLabs credits: ask before generating a batch.

## cues.py

```python
from timing import W
BEDS = [("mountain_wind", -30)]                           # looped under everything: (sfx, peak dB)
CUES = [                                                  # (sfx, start s, clip-in s, length s, peak dB)
    ("steps_stone", W("walks"), 0.2, 2.4, -12),
    ("cloth", W("look") - 0.05, 0, 0.7, -14),
    ("chime", W("ready"), 0, 0.9, -10),
]
```

Levels that worked (peak dB, before the final -14 LUFS loudness pass): narration -2, key presses -4 to -8,
typing -6, desk pats -6, creaks -9, cloth rustles -13/-14, chimes -9 to -16, ambience beds -30/-31, cut whooshes -27.
Every visible action gets a sound, timed to the frame it happens on (the same `W()`/event times the animation uses).

## Subtitles

`assemble.py` burns phrase captions (2-5 words, split at punctuation) from `words.json` in clean white with a soft
outline, good for muted autoplay on X/Instagram.  `--no-subs` turns them off.  Brand and product names come out
exactly as written in SCRIPT.md, so spell them right there.
