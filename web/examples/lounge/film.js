// Example: a real living room (Poly Haven interior HDRI projected around him; soft window light, no sun).
// He presents an idea, folds his arms, then shrugs with a smile.
export const film = {
  title: "Big idea",
  fps: 24, width: 1280, height: 720,
  script: "So here is my plan. Coffee first. Then, maybe, we change the world.",
};

export async function build(E) {
  const { sets, POSES, W } = E;
  await sets.interior();
  const guy = await E.character({ loc: [0, 0, 0], top: [0.55, 0.3, 0.6], pants: [0.3, 0.32, 0.38] });
  const A = guy.anim;

  A.pose(0, { ...POSES.STAND });
  A.face(0, { smile: 0.4, brow: 6, eyes: 1, gaze: [0, 0] });
  A.pose(W("plan") - 0.3, { ...POSES.PRESENT, chest: [-4, 0, 0], head: [-4, 0, 0] });
  A.face(W("plan") - 0.3, { smile: 0.8, brow: 12, eyes: 1.1 });
  A.blink(W("coffee") - 0.2);
  A.pose(W("coffee"), { ...POSES.FOLD, head: [0, -8, 10] });
  A.face(W("coffee"), { smile: 0.6, brow: 4, brow_tilt: -8, eyes: 0.85, gaze: [8, 0] });
  A.pose(W("maybe"), { ...POSES.SHRUG });
  A.face(W("maybe"), { grin: 0.8, brow: 14, brow_tilt: 6, eyes: 1, gaze: [0, 0] });
  A.blink(W("world") + 0.3);
  A.breathe(0, E.END);

  E.shot(0, [1.6, -3.4, 1.15], [0, 0, 0.8], 30, 4);
  E.shot(W("coffee") - 0.05, [1.3, -3.0, 1.1], [0, 0, 0.8], 32, 4);
  E.shot(W("coffee"), [-0.5, -1.7, 1.0], [0, 0, 0.95], 50, 2.8);        // cut: closer, from his left
  E.shot(E.END, [-0.45, -1.6, 1.0], [0, 0, 0.95], 54, 2.8);
}
