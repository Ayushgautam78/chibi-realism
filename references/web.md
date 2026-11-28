# The web engine (three.js): no Blender needed

The same chibi character and the same kind of photoreal worlds, rendered by three.js in any modern browser:
a desktop or laptop, an Android phone or tablet (Chrome), or a cloud agent with a headless Chrome.  Export needs
WebCodecs (Chrome, Edge, Android Chrome); where the browser cannot encode audio, the MP4 is silent.  Use it when Blender
is not available (phones, tablets, cloud agents, Chromebooks) or when speed matters: a final-quality frame takes
about 0.7 s (photo worlds) to 4.5 s (dense 3D sets) on a laptop with integrated graphics, so a 30 s video exports
in minutes, not hours.

Blender (the rest of this skill) still gives the very best light (ray-traced GI).  The web engine gets close with
image-based light from real HDRIs, a measured sun, soft shadows, ambient occlusion, real depth of field, motion blur
and AgX colour, and its "photo worlds" are often *more* real than built sets.

## Files

```
web/index.html + studio.js   the studio: play, scrub, look-check stills, export MP4 (also on phones)
web/serve.py                 local server: studio + your project folder; saves stills/exports into <project>/out/
web/engine/                  core.js (tracks, noise) materials.js polyhaven.js character.js stage.js sets.js
                             timing.js output.js (sound mix + MP4 export)
web/templates/film.js        starter film
web/examples/<name>/film.js  park, stadium, street, lounge, hill-station, desk
```

No install: three.js and the MP4 muxer load from the jsDelivr CDN, and all assets stream from Poly Haven's CDN.

## Run it

```bash
python <skill>/web/serve.py <project_dir>            # then open http://localhost:8765/?film=/project/film.js
```

- Without a server (or on a phone): host the `web/` folder anywhere static (GitHub Pages works) and open
  `.../web/?film=<url of film.js>`, or open the studio and tap **Open film files** to pick film.js (plus
  words.json, voice.mp3 and sound files if you have them).
- URL options: `&q=preview|draft|final|mobile` (quality), `&t=3.2` (start time),
  `&stills=1.5,4,7.2&save=out/stills` (render those times at quality q and save them through serve.py).

## The film module

```js
export const film = { title, fps: 24, width: 1280, height: 720, script: "narration...",
  words: "voice/words.json", voice: "voice/voice.mp3", sfx: "sfx/", beds: [["room_tone", -31]],
  cues: (W) => [["steps", W("walks"), 0, 2.4, -12]] };          // same cue format as cues.py
export async function build(E) { ... }
```

`E` gives you: `sets`, `character(opts)`, `shot(t, pos, look, lens, fstop)`, `W(word)`, `END`, `POSES`,
`wave(A, t)`, `sit(A, t, extra)`, `onFrame(fn(t))`, `stage`, `THREE`, `PH` (Poly Haven loaders), `M` (materials).
The film module must not import anything: everything comes through `E`, so it also runs from a picked file.

Timing: with `voice/words.json` (made by `scripts/tts.py`) every word has its real time; without it, times are
estimated from `script` at 2.6 words/s, so a film plays and captions before any narration exists.

## The character

Identical API to Blender (`references/character.md`): Z up, facing -Y, character's left is +X, joints rotate
`[rx, ry, rz]` degrees in the parent's frame.

```js
const guy = await E.character({ loc: [0, 0, 0], heading: 0, top: [1, 0.52, 0.1], pants: [0.55, 0.7, 1],
                                hair: [0.045, 0.024, 0.014], skin: [0.86, 0.62, 0.48], iris: [0.28, 0.15, 0.06] });
const A = guy.anim;
A.pose(t, { sh_R: [-25, 165, 0], loc: [x, y, z], heading: 180, bob: 0.01 });
A.face(t, { smile, open, oh, frown, grin, brow, brow_tilt, eyes, gaze: [x, y] });
A.blink(t);  const tEnd = A.walk(t0, [x0, y0, 0], [x1, y1, 0]);  A.breathe(0, E.END);
```

Poses: `POSES.STAND REST FOLD SHRUG PRESENT WAVE_UP POINT_FWD POINT_UP_LEFT CHEER HOLD_FRONT`.

Keys behave like Blender's: smooth (auto-clamped), and **a channel's first key holds back to time 0**.  So every
move needs a start key: to turn at 3 s from facing away, key `heading: 180` at 0 (or at 2.5) *and* `heading: 0` at 3.

## Worlds

### Photo worlds (best realism, lightest on phones)

A Poly Haven HDRI is projected onto the ground around the origin, lights the scene, and its sun is measured from
the photo (direction, strength, colour) so shadows agree with the picture.  Exposure is set automatically and
protects the sunlit character.

```js
await sets.park();       // symmetrical_garden: lawn, hedges, trees
await sets.stadium();    // stadium_01: pitch and stands, a real football at his feet
await sets.street();     // wide_street_01: a broad sunny city road
await sets.interior();   // lythwood_lounge: a warm living room (also comfy_cafe, cabin, reading_room...)
await sets.photo("any_hdri_id", { height: 1.7, rot: 0, sun: 1, exposure: 0.3 });
```

Rules that make photo worlds work (learned the hard way):
- **Stay near the tripod spot.**  The photo is only correct from where it was taken (the origin).  Keep the
  character within about 1.5 m of it and cameras within about 3 m, looking outward.  Far cameras show the projected
  photo "painted" on the ground and the character seems to float.
- **Pick HDRIs with open, flat ground around the camera** (lawns, pitches, plazas, wide roads, room floors).
  Narrow alleys and cluttered spots break: close walls and furniture get flattened onto the floor.
- **Check the floor plan before staging**: `chibi.groundMap(6)` (or `saveGroundMap()`) renders a top view with a
  1 m grid, +X right and +Y up.  Put the character on clear ground, not where a hedge or sofa is painted.
- Prefer midday or overcast HDRIs for cheerful scenes; golden-hour ones are dark around a bright sun.
- Browse ids: `await E.PH.search("hdris", "park")`; contact-sheet a few with the character in them before choosing.

### Built worlds (3D)

```js
await sets.hillStation();   // terrace + railing above a valley; real alpine sky; cottages, pines, haze
await sets.forest();        // clearing in firs and pines, ferns, boulders (plainest set: for a lush forest,
                            // a photo world such as sets.photo("forest_slope") usually looks more real)
const { screen } = await sets.room({ day: true });   // the desk room; screen.ctx is a canvas, call screen.update()
```

Building blocks: `terrain({amp, rise, valley})`, `groundHeight(x, y)`, `scatter(id, n, [x0, x1, y0, y1], {height,
avoid})`, `model(id, {loc, rot, height, keep})`, `house()`, `railing()`, `path()`, `stage.haze()`,
`stage.light("point"|"spot"|"area", {loc, energy, color, size, target})` (watts, like Blender).
- `scatter` uses one variant per copy when a Poly Haven file holds several side by side (saplings, rock sets).
- `model(..., { keep: ["inflated"] })` keeps only matching meshes (the football file has two balls).
- A few Poly Haven models have no glTF (only .blend): `model()` skips them with a console warning.
- Check sizes before using big models on phones: `await E.PH.modelSizeMB("island_tree_02")`.  Use saplings sized
  with `height` instead of full trees (100-200 MB).

## Look checks and export

| quality | samples | use |
|---|---|---|
| preview | 1 | playback and scrubbing |
| draft | 4 | test clips (about 0.2-1.2 s per frame on integrated graphics) |
| final | 16 | the real export and stills (about 0.7-4.5 s per frame) |
| mobile | 6 | phones and tablets |

Samples are averaged sub-frames with jittered lens, shutter and sun: real depth of field, motion blur, soft
shadows and anti-aliasing.

1. Stills: `await chibi.saveStills([1.2, W("wave") + 0.3], "out/stills", "final")` (needs serve.py), or the
   **Save still** button.  Look at framing, poses, faces and exposure.  Fix, repeat.
2. Test clip: export at `draft` and send it to the user before the final export.
3. Final: **Export MP4** at `final`.  The MP4 (H.264, with AAC or Opus sound normalised to about -14 LUFS) lands in
   `<project>/out/` with serve.py, or downloads in the browser.  Captions are burned in from the narration.

Agent automation: open the studio in a browser you control and use `window.chibi`: `ready` (a promise),
`still(t, q)`, `saveStills(times, dir, q)`, `groundMap(range)`, `saveGroundMap(path)`, `exportMP4()` (the tab title
turns to `EXPORT DONE <path>`).  A background or hidden tab still exports, just more slowly.

## Known limits

- No ray-traced bounce light: interiors get their bounce from the HDRI (photo worlds) or from area lights.
- Ambient occlusion is off on photo worlds (the photo's floor-to-wall bend would draw a dark band).
- Very old phones without WebCodecs cannot export (they can still preview).
