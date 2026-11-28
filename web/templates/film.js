// Starter film for the web (three.js) engine.  Copy it into a project folder as film.js and edit.
// Open it in the studio: python <skill>/web/serve.py <project>  ->  http://localhost:8765/?film=/project/film.js
//
// Times are in seconds.  With narration, cue every action on a word: W("word") is when that word is spoken.
// Without voice/words.json the timing is estimated from `script`, so the film already plays and captions.
export const film = {
  title: "My short",
  fps: 24, width: 1280, height: 720,          // 1920x1080 for full HD, 1080x1920 for vertical
  script: "Write the narration here. Every sentence gives him something to do.",
  words: "voice/words.json",                  // optional: from scripts/tts.py
  voice: "voice/voice.mp3",                   // optional
  sfx: "sfx/",                                // optional folder of <name>.mp3
  beds: [],                                   // [["park_ambience", -30]]  looped under everything
  cues: (W) => [],                            // [["steps_grass", W("walk"), 0, 2, -12]]  one-shots
};

export async function build(E) {
  const { sets, POSES, wave, W } = E;

  // 1. the world: a photo place (park, stadium, street, interior) or a built one (hillStation, forest, room)
  await sets.park();                          // any Poly Haven HDRI works: sets.photo("hdri_id", { height: 1.7 })

  // 2. the cast (colours tint real knit and denim)
  const guy = await E.character({ loc: [0, 0, 0], heading: 0, top: [1.0, 0.52, 0.1], pants: [0.55, 0.7, 1.0] });
  const A = guy.anim;

  // 3. the performance
  A.pose(0, { ...POSES.STAND });
  A.face(0, { smile: 0.6, brow: 6, eyes: 1, gaze: [0, 0] });
  wave(A, 0.8, 5);
  A.pose(2.2, { ...POSES.PRESENT });
  A.face(2.2, { grin: 0.9, brow: 10 });
  A.blink(2.6);
  A.breathe(0, E.END);

  // 4. cameras: (time, position, look-at, lens mm, f-stop).  Two keys under 0.1 s apart = a hard cut.
  E.shot(0, [0.8, -2.6, 1.2], [0, 0, 0.85], 35, 4);
  E.shot(E.END, [0.6, -2.2, 1.1], [0, 0, 0.9], 40, 4);
}
