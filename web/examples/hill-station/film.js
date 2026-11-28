// Example: a mountain hill station built in 3D (terrain, cottages, pines, railing, haze) under a real alpine sky.
// He looks out over the valley at the railing, turns back to us and smiles.
export const film = {
  title: "Up in the hills",
  fps: 24, width: 1280, height: 720,
  script: "Up here, the air is colder, the view is wider, and the noise just disappears.",
};

export async function build(E) {
  const { sets, POSES, W } = E;
  await sets.hillStation();
  const guy = await E.character({ loc: [0.4, 3.6, 0], heading: 180, top: [0.85, 0.45, 0.12], pants: [0.5, 0.62, 0.9] });
  const A = guy.anim;

  A.pose(0, { ...POSES.STAND, heading: 180, head: [-8, 0, 0] });          // facing the valley (every move needs a start key)
  A.face(0, { oh: 0.4, brow: 12, eyes: 1.15, gaze: [0, 6] });
  A.pose(W("view"), { head: [-6, 0, 22] });                                // looks along the valley
  A.blink(W("view") + 0.4);
  A.pose(W("noise") - 0.75, { heading: 180 });
  A.pose(W("noise") - 0.2, { heading: 0, head: [0, 0, 0] });               // turns back to us
  A.face(W("noise"), { smile: 0.95, brow: 8, eyes: 0.95, gaze: [0, 0] });
  A.pose(W("disappears"), { ...POSES.REST, head: [0, 6, 0] });
  A.blink(W("disappears") + 0.5);
  A.breathe(0, E.END);

  E.shot(0, [-1.1, 0.6, 1.35], [0.9, 14, 1.4], 26, 8);                    // over his shoulder: the valley
  E.shot(W("noise") - 0.3, [-0.95, 0.9, 1.33], [0.9, 14, 1.4], 26, 8);
  E.shot(W("noise") - 0.25, [0.9, 1.3, 1.1], [0.4, 3.6, 1.0], 40, 4);      // cut: facing him, mountains behind
  E.shot(E.END, [0.85, 1.5, 1.08], [0.4, 3.6, 1.02], 44, 4);
}
