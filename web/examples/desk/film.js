// Example: the built 3D desk room in daylight.  He types a message; the laptop screen is a canvas drawn every
// frame (simple light UI, readable at a glance), then he sits back and smiles at us.
export const film = {
  title: "Message sent",
  fps: 24, width: 1280, height: 720,
  script: "One short message. Typed, checked, and sent. Now we wait.",
};

export async function build(E) {
  const { sets, sit, W } = E;
  const { screen } = await sets.room({ day: true });
  const { SEAT_Y } = sets.ROOM;
  const guy = await E.character({ loc: [0, SEAT_Y, 0.2], top: [0.25, 0.55, 0.45], pants: [0.45, 0.5, 0.65] });
  const A = guy.anim;
  const TYPE = { chest: [8, 0, 0], head: [14, 0, 0], sh_L: [-58, -6, 0], sh_R: [-58, 6, 0], el_L: [-42, 0, 0], el_R: [-42, 0, 0] };
  const tSend = W("sent"), tWait = W("wait");

  sit(A, 0, TYPE);
  A.face(0, { smile: 0.2, brow: -2, eyes: 0.9, gaze: [0, -12] });
  for (let t = 0.1, i = 0; t < tSend - 0.2; t += 0.11, i++) {
    const s = i % 2 ? 1 : -1; A.pose(t, { el_L: [-42 - 8 * s, 0, 0], el_R: [-42 + 8 * s, 0, 0] });
  }
  A.pose(tSend - 0.15, { el_R: [-60, 0, 0] }); A.pose(tSend, { el_R: [-36, 0, 0] });          // presses Enter
  A.face(tSend, { smile: 0.6, brow: 8, eyes: 1, gaze: [0, -10] });
  sit(A, tWait - 0.1, { chest: [-10, 0, 0], head: [-6, 0, 0], sh_L: [-30, -8, 0], sh_R: [-30, 8, 0], el_L: [-50, 0, 0], el_R: [-50, 0, 0] });
  A.face(tWait, { grin: 0.8, brow: 10, eyes: 1, gaze: [0, 0] });
  A.blink(tWait + 0.4);

  // the screen: a light chat UI; the message types out, then shows as sent
  const msg = "Hey! Are you free for coffee later?";
  E.onFrame((t) => {
    const g = screen.ctx, k = Math.max(0, Math.min(1, (t - 0.1) / (tSend - 0.4)));
    g.fillStyle = "#f4f4f2"; g.fillRect(0, 0, 1440, 900);
    g.fillStyle = "#ffffff"; g.fillRect(0, 0, 1440, 90); g.fillStyle = "#1d1d1f"; g.font = "600 44px system-ui"; g.fillText("Chat", 60, 60);
    g.fillStyle = "#e6e6e3"; g.fillRect(60, 740, 1320, 110);
    g.fillStyle = "#1d1d1f"; g.font = "40px system-ui";
    if (t < tSend) g.fillText(msg.slice(0, Math.round(msg.length * k)) + (Math.floor(t * 3) % 2 ? "|" : ""), 90, 808);
    else {
      g.fillStyle = "#2f7cf6"; g.beginPath(); g.roundRect(700, 560, 680, 110, 36); g.fill();
      g.fillStyle = "#fff"; g.fillText(msg, 735, 628);
      g.fillStyle = "#8a8a8e"; g.font = "30px system-ui"; g.fillText("Sent", 1300, 710);
    }
    screen.update();
  });

  E.shot(0, [0.55, -1.25, 1.25], [0, SEAT_Y - 0.1, 0.95], 35, 4);
  E.shot(tSend - 0.05, [0.5, -1.2, 1.22], [0, SEAT_Y - 0.1, 0.95], 37, 4);
  E.shot(tSend, [-0.25, 0.95, 1.12], [0.0, 0.1, 0.92], 30, 4);            // cut: over his shoulder onto the screen
  E.shot(tWait - 0.05, [-0.22, 0.92, 1.12], [0.0, 0.1, 0.92], 30, 4);
  E.shot(tWait, [0.25, -0.75, 1.05], [0, SEAT_Y, 1.08], 45, 2.8);        // cut: close on his face
  E.shot(E.END, [0.24, -0.7, 1.05], [0, SEAT_Y, 1.08], 48, 2.8);
}
