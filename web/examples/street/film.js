// Example: a wide sunny city street (Poly Haven HDRI projected onto the ground).
// He walks toward us down the road, stops, and points back the way he came.
export const film = {
  title: "My street",
  fps: 24, width: 1280, height: 720,
  script: "Every city has one street you keep coming back to. Mine is right down there.",
};

export async function build(E) {
  const { sets, POSES, W } = E;
  await sets.street();
  const guy = await E.character({ loc: [0.3, 2.4, 0], heading: 180, top: [0.32, 0.5, 0.22], pants: [0.45, 0.5, 0.7] });
  const A = guy.anim;

  A.face(0, { smile: 0.4, brow: 4, eyes: 1, gaze: [-8, 0] });
  const tw = A.walk(0.2, [0.3, 2.4, 0], [0.0, -0.2, 0], { step: 0.42, stride: 0.26, bob: 0.02 });
  A.pose(tw + 0.2, { heading: 0 });
  A.face(tw + 0.2, { smile: 0.8, brow: 8, eyes: 1, gaze: [0, 0] });
  A.blink(tw + 0.6);
  A.pose(W("mine") - 0.2, { heading: -25 });                                                         // half-turns to the road behind him
  A.pose(W("mine"), { sh_L: [-100, -45, 0], el_L: [-5, 0, 0], head: [0, 6, 20], chest: [0, 0, 10] });   // points back down the street
  A.face(W("mine"), { smile: 0.7, brow: 12, eyes: 1.05, gaze: [14, 0] });
  A.pose(W("there"), { head: [0, 4, 4] });
  A.face(W("there"), { grin: 0.9, brow: 10, eyes: 1, gaze: [0, 0] });
  A.breathe(0, E.END);

  E.shot(0, [0.9, -3.6, 1.3], [0.2, 1.4, 0.75], 30, 5.6);
  E.shot(tw, [0.7, -3.0, 1.2], [0.1, 0.0, 0.8], 34, 5.6);
  E.shot(tw + 0.05, [1.7, -1.7, 1.0], [-0.1, 0.2, 0.9], 36, 2.8);       // cut: three-quarter medium, the road behind him
  E.shot(E.END, [1.6, -1.6, 0.98], [-0.15, 0.2, 0.9], 40, 2.8);
}
