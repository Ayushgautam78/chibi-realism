// Example: match day.  The stadium is a Poly Haven HDRI projected onto the ground; a real football at his feet.
// He bounces on his toes, throws both arms up, and grins at a low hero camera.
export const film = {
  title: "Match day",
  fps: 24, width: 1280, height: 720,
  script: "Ninety minutes. One ball. And a whole stadium holding its breath.",
};

export async function build(E) {
  const { sets, POSES, W } = E;
  await sets.stadium();
  const guy = await E.character({ loc: [0, 0, 0], top: [0.78, 0.05, 0.04], pants: [0.9, 0.9, 0.95] });
  const A = guy.anim;

  A.pose(0, { ...POSES.STAND, head: [6, 0, 0] });
  A.face(0, { smile: 0.2, brow: -4, brow_tilt: -6, eyes: 0.9, gaze: [0, -14] });        // focused on the ball
  for (let t = 0.2; t < W("whole") - 0.3; t += 0.5) { A.pose(t, { bob: 0 }); A.pose(t + 0.25, { bob: 0.025 }); }   // bouncing on his toes
  A.pose(W("ball") - 0.1, { head: [10, 0, 0] });
  A.blink(W("ball") + 0.2);
  A.pose(W("whole") - 0.25, { ...POSES.STAND, chest: [6, 0, 0], head: [8, 0, 0] });            // anticipation: a small crouch
  A.face(W("whole") - 0.25, { smile: 0.3, brow: 6, eyes: 1.05, gaze: [0, 0] });
  A.pose(W("whole"), { ...POSES.CHEER, chest: [-8, 0, 0], bob: 0.03 });
  A.face(W("whole"), { grin: 1, brow: 16, eyes: 1.2, gaze: [0, 6] });
  A.pose(W("holding") + 0.2, { el_L: [-35, 0, 35], el_R: [-35, 0, -35] });
  A.pose(W("breath"), { ...POSES.CHEER, bob: 0.0 });
  A.blink(W("breath") + 0.3);

  E.shot(0, [2.6, -4.4, 0.9], [0, 0, 0.55], 30, 4);                     // wide: him, the ball, the empty stands
  E.shot(W("whole") - 0.35, [2.2, -3.8, 0.85], [0, 0, 0.6], 32, 4);
  E.shot(W("whole") - 0.3, [0.5, -1.9, 0.35], [0, 0, 1.0], 26, 2.8);     // cut: low hero angle as he cheers
  E.shot(E.END, [0.35, -1.7, 0.4], [0, 0, 1.05], 26, 2.8);
}
