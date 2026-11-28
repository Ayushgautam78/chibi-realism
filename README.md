<div align="center">

# chibi-realism

**Cartoon character. Photoreal world. Built entirely by your AI agent, in Blender or right in the browser.**

An agent skill that turns a one-line idea into a finished, narrated short video: an expressive chibi character
acting inside a photoreal 3D world, with voice-over, sound effects and subtitles.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Blender 4.2+](https://img.shields.io/badge/Blender-4.2%2B-orange.svg)](https://www.blender.org/download/)
[![three.js r187](https://img.shields.io/badge/three.js-r187-black.svg)](https://threejs.org)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/downloads/)
[![Assets: CC0](https://img.shields.io/badge/Assets-Poly%20Haven%20CC0-green.svg)](https://polyhaven.com)

![The character waving in the night room](docs/wave.jpg)

</div>

<p align="center">
  <img src="docs/room.jpg" width="49%" alt="Night room set">
  <img src="docs/closeup.jpg" width="49%" alt="Facial close-up">
  <img src="docs/screen.jpg" width="49%" alt="Animated laptop screen">
  <img src="docs/finale.jpg" width="49%" alt="Closing shot">
</p>

<p align="center"><sub>Blender engine: frames from the included example, a 30-second explainer rendered on a laptop with integrated graphics.</sub></p>

<p align="center">
  <img src="docs/web/stadium_wide.jpg" width="49%" alt="Stadium">
  <img src="docs/web/park_closeup.jpg" width="49%" alt="Garden close-up">
  <img src="docs/web/hill_valley.jpg" width="49%" alt="Alpine hill station">
  <img src="docs/web/lounge_wide.jpg" width="49%" alt="Living room">
  <img src="docs/web/street_point.jpg" width="49%" alt="City street">
  <img src="docs/web/desk_screen.jpg" width="49%" alt="Desk room with a live laptop screen">
</p>

<p align="center"><sub>Web engine (three.js, no Blender): stills from the included examples, 0.7 to 4.5 seconds per frame on the same laptop.</sub></p>

## Contents

- [Features](#features)
- [Quick start](#quick-start)
- [Two engines](#two-engines)
- [Setup](#setup)
- [How a video gets made](#how-a-video-gets-made)
- [Sets](#sets)
- [Repository layout](#repository-layout)
- [Performance](#performance)
- [Troubleshooting](#troubleshooting)
- [Credits and license](#credits-and-license)

## Features

**A character that acts**
- Chibi proportions: a round head about a third of the body height, a small clothed body, four-finger hands
- Rendered like a premium vinyl collectible: wet eyeballs with iris and pupil, blinking skin eyelids,
  strand-clump hair, skin with pores and subsurface glow, lips, teeth and tongue
- Real knit and denim fabric textures, with customisable outfit, hair and skin colours
- Walks, sits, types, waves, points, shrugs and nods, with brows, lids, gaze and mouth shapes that change on cue

**A world that looks real**
- Poly Haven HDRI skies, photo-scanned models and PBR textures
- Photo worlds: the character stands inside any Poly Haven HDRI (parks, stadiums, streets, living rooms), lit by it,
  with a sun measured from the photo so the shadows agree
- Built sets: a desk room, a mountain hill station above a valley, a town street and a forest clearing
- Building blocks for anything else: terrain, scattered trees and rocks, houses, railings, paths, valley mist
- Real lighting, depth of field and motion blur

**A complete pipeline**
- ElevenLabs narration with a timestamp for every word, so actions, cuts and sounds land exactly on the words
- A library of clean Foley sound effects, mixed to -14 LUFS for social platforms
- Burned-in subtitles for muted autoplay
- A resumable renderer that survives crashes and reboots and stays gentle on laptops
- Preview gates: low-res stills, then a short moving test clip, before any long render

## Quick start

Paste the repository link into your AI agent (Claude Code, or any agent that can run shell commands) and
describe the video you want:

```text
Use the skill at https://github.com/Ayushgautam78/chibi-realism to make a 30-second video of a
character at a hill station explaining why mountains get cold.
```

To install it as a permanent Claude Code skill instead:

```bash
git clone https://github.com/Ayushgautam78/chibi-realism ~/.claude/skills/chibi-realism
```

Claude Code then picks the skill up on its own whenever you ask for this kind of video.

## Two engines

| | Blender | Web (three.js) |
|---|---|---|
| Needs | Blender 4.2+, Python, ffmpeg | A modern browser. Nothing to install. |
| Runs on | Desktops and laptops | Also phones, tablets, Chromebooks and cloud agents |
| Final frame, 720p, laptop iGPU | 15 to 35 seconds | About 0.7 s (photo worlds) to 4.5 s (dense 3D sets) |
| Light | Ray-traced global illumination | HDRI image light, measured sun, soft shadows, real depth of field and motion blur |

Same character, same animation API, same coordinates. The agent picks the engine; ask for "no Blender" or "three.js"
to choose the web one.

### Try the web engine

```bash
python web/serve.py web/examples
```

Open `http://localhost:8765/?film=/project/stadium/film.js` (or `park`, `street`, `lounge`, `hill-station`, `desk`),
scrub, save stills, and press **Export MP4**. The video is rendered frame by frame at full quality and encoded in
the browser.

On a phone or tablet, host the `web/` folder on any static host (GitHub Pages works) and open
`.../web/?film=examples/stadium/film.js`, or tap **Open film files** and pick a `film.js`. Details for agents are
in [`references/web.md`](references/web.md).

## Setup

Your agent handles these steps for you. They are listed here so you know what it needs.

### 1. Install the requirements

| Requirement | Version | Notes |
|---|---|---|
| [Blender](https://www.blender.org/download/) | 4.2 or newer | Tested on 5.3. Found automatically, or set the `BLENDER` environment variable to its path. |
| [Python](https://www.python.org/downloads/) | 3.10 or newer | With Pillow: `pip install pillow` |
| [ffmpeg](https://ffmpeg.org/download.html) | Any recent build | Must be on your `PATH` |
| [ElevenLabs](https://elevenlabs.io) API key | | For narration and sound effects. Optional if you bring your own audio. |

Assets come from [Poly Haven](https://polyhaven.com): free, CC0, no account needed.

### 2. Create a project folder

Each video lives in its own folder, and every command runs from inside it. Below, `<skill>` is the folder you
cloned this repository into.

```bash
mkdir my-video
cd my-video
```

### 3. Add your API key

Create a file named `.env` in the project folder:

```text
ELEVENLABS_API_KEY=your_key_here
```

Keep this file private and never commit it.

### 4. Download assets and check the install

```bash
python <skill>/scripts/fetch.py preset character
python <skill>/scripts/fetch.py preset hill_station
blender -b --factory-startup -P <skill>/scripts/selftest.py -- hill_station
```

The self-test builds the set and the character, checks that the rig moves, and prints `SELFTEST OK`.
It takes a few seconds and renders nothing.

From here the agent follows [`SKILL.md`](SKILL.md) step by step.

## How a video gets made

| Step | What happens | You see |
|:---:|---|---|
| 1 | The agent writes the narration and a shot list | The script, for approval |
| 2 | It downloads the assets the set needs | |
| 3 | It records the narration with word timestamps | |
| 4 | It writes the film: set, character, performance, cameras | |
| 5 | It renders low-res stills, then a 3 to 5 second moving test clip | Stills and a test clip, for approval |
| 6 | It generates and times the sound effects | |
| 7 | It renders the full video, resumably | Progress and finished frames on request |
| 8 | It mixes narration, Foley and subtitles into the final MP4 | The finished video |

## Sets

| Set | Preset | Description |
|---|---|---|
| Night room | `room` | Desk, armchair, lamp, bookshelves, corkboard, fairy lights, and a laptop whose screen plays an animated UI |
| Hill station | `hill_station` | Flat terrace with a wooden railing, cottages with tin roofs, pines, boulders, a cobbled path, valley mist |
| Town street | `street` | Textured building row, road, pavements, street lamps and props |
| Forest clearing | `forest` | Trees, shrubs, ferns, boulders and a fallen trunk on a forest floor |

Every outdoor set has an evening variant with a low sun, warm light and lit windows. Far mountains and skylines
come from the HDRI photograph, so the distance is always photoreal. See [`references/sets.md`](references/sets.md)
to compose your own locations.

## Repository layout

```text
chibi-realism/
├── SKILL.md                     Workflow the agent follows
├── references/                  Character and acting, sets, cameras and rendering, sound
├── scripts/
│   ├── character.py, rig.py     The chibi character and the animation system
│   ├── room.py, outdoor.py      Indoor and outdoor sets
│   ├── kit.py                   HDRIs, sun, models, PBR materials, lights
│   ├── fetch.py                 Poly Haven downloader with presets, search and size check
│   ├── tts.py, sfx.py           ElevenLabs narration and Foley
│   ├── stills.py                Low-res look checks and contact sheet
│   ├── render_film.py           Resumable, laptop-friendly renderer
│   ├── assemble.py              Frames, voice, Foley and subtitles into an MP4
│   └── selftest.py              Install check, no rendering
├── web/                         The three.js engine
│   ├── index.html, studio.js    Studio: play, stills, MP4 export (phones too)
│   ├── serve.py                 Local server that saves stills and videos into the project
│   ├── engine/                  Character, sets, lighting, sound mix, MP4 encoder
│   ├── templates/film.js        Starter film
│   └── examples/                park, stadium, street, lounge, hill-station, desk
├── templates/film_outdoor.py    Starter film for outdoor scenes (Blender)
└── examples/claude-code-short/  Complete example: indoor set, seated acting, animated laptop screen
```

## Performance

Measured on a laptop with integrated graphics at 720p:

| Task | Blender | Web engine |
|---|---|---|
| Final frame | About 15 to 35 seconds | About 0.7 s (photo worlds) to 4.5 s (hill station) |
| 30-second video, final quality | About 4 to 5 hours (20 fps) | About 8 to 55 minutes (24 fps) |
| 3 to 5 second test clip | About 30 minutes | Under a minute at draft quality |
| Preview stills | A few minutes | Seconds |

The Blender renderer keeps every finished frame, so after a stop, a reboot or a crash you simply run it again.

## Troubleshooting

| Problem | Fix |
|---|---|
| Blender not found | Set `BLENDER` to the full path of the Blender executable |
| Blender crashes during a render | Run only one Blender at a time. Two at once crash small GPUs. |
| Out of memory outdoors | Use the sapling models in the presets, keep textures at 2k, and check sizes first with `fetch.py size model <id>` |
| Video will not encode | Use even frame sizes. `assemble.py` already rounds them for you. |
| No narration or sound | Check `ELEVENLABS_API_KEY` in the project's `.env`, or supply `voice/voice.mp3` and `sfx/*.mp3` yourself |

## Credits and license

- Code is released under the [MIT License](LICENSE).
- 3D models, textures and HDRIs are downloaded at run time from [Poly Haven](https://polyhaven.com) under CC0.
- Narration and sound effects are generated with your own ElevenLabs account, under its terms.
