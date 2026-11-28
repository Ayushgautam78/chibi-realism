// Example: a sunny garden.  The garden is a Poly Haven HDRI projected onto the ground; a real bench stands
// beside him.  He strolls in, spots us, waves, points at the sky and shrugs.
// Photo worlds look right near the spot the photo was taken from (the origin): keep the character within about
// 1.5 m of it and the camera within about 3 m, and look outward.
export const film = {
  title: "A walk in the park",
  fps: 24, width: 1280, height: 720,
  script: "Some days, the best idea is a short walk. Fresh air, warm sun, and nowhere to be.",
};

export async function build(E) {
  const { sets, POSES, wave, W } = E;
  await sets.park();
  const start = [-1.9, -1.4, 0], stop = [-0.5, -0.5, 0];                // on the lawn (see the ground map)
  const guy = await E.character({ loc: start, top: [0.15, 0.42, 0.85], pants: [0.35, 0.35, 0.4] });
  const A = guy.anim;

  A.face(0, { smile: 0.5, brow: 4, eyes: 1, gaze: [10, 0] });
  const tw = A.walk(0.2, start, stop, { step: 0.42, stride: 0.26, bob: 0.02 });
  A.pose(tw + 0.15, { heading: 0, head: [0, 0, 8] });
  A.face(tw + 0.1, { oh: 0.5, brow: 14, eyes: 1.2, gaze: [0, 2] });
  A.blink(tw + 0.5);
  A.face(tw + 0.8, { grin: 1, brow: 9, eyes: 1, gaze: [0, 0] });
  const tWave = wave(A, tw + 0.8, 5);
  A.pose(tWave + 0.2, { ...POSES.STAND, head: [0, 0, 0] });
  A.pose(W("warm"), { sh_R: [-135, 70, 0], el_R: [-10, 0, 0], head: [-14, 0, -12] });   // points up and out at the sun
  A.face(W("warm"), { smile: 0.9, brow: 8, eyes: 0.95, gaze: [-10, 10] });
  A.pose(W("nowhere"), { ...POSES.SHRUG });
  A.face(W("nowhere"), { smile: 0.7, brow: 12, brow_tilt: 6, eyes: 1, gaze: [0, 0] });
  A.blink(W("nowhere") + 0.6);
  A.breathe(0, E.END);

  // the camera looks from the pools side (+X) toward the hedges and trees (-X, +Y)
  E.shot(0, [1.2, -2.6, 1.3], [-1.4, -0.9, 0.7], 24, 5.6);               // wide-angle from close by: garden all around
  E.shot(tw, [1.1, -2.4, 1.25], [-0.6, -0.5, 0.8], 28, 5.6);
  E.shot(tw + 0.05, [0.7, -1.9, 1.05], [-0.5, -0.5, 0.85], 40, 2.8);      // cut: medium on the wave
  E.shot(W("warm") - 0.05, [0.65, -1.8, 1.0], [-0.5, -0.5, 0.88], 42, 2.8);
  E.shot(W("warm"), [0.25, -1.75, 1.0], [-0.5, -0.5, 1.0], 42, 2.4);       // cut: close
  E.shot(E.END, [0.22, -1.65, 1.0], [-0.5, -0.5, 1.0], 45, 2.4);
}
