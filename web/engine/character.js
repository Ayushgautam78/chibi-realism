// The chibi character, ported from scripts/character.py: same proportions, joints, pose conventions and face API.
// About 1.2 m tall, head radius 0.15 m, feet at the root, facing -Y.  Character's left is +X.
// Every joint rotates in its parent's frame by (rx, ry, rz) degrees, applied X then Y then Z (Blender's XYZ order).
import * as THREE from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { DEG, Track, random, easeTrap, clamp } from "./core.js";
import * as M from "./materials.js";
import * as PH from "./polyhaven.js";

const HR = 0.15, HEAD_R = 0.031, K = HR / HEAD_R, RE = 0.024, EYE_UP = 9, EYE_OUT = 21, BROW_UP = 20;
const MOUTH_N = 18, MOUTH_V0 = -0.0105, EYE_CONVERGE = 11;
const V = (x, y, z) => new THREE.Vector3(x, y, z);

// ------------------------------------------------------------------ geometry helpers
function joint(name, parent, loc = [0, 0, 0]) {
  const o = new THREE.Object3D(); o.name = name; o.rotation.order = "ZYX"; o.position.set(...loc);
  if (parent) parent.add(o);
  return o;
}
function mesh(geo, mat, parent, { loc, shadow = true } = {}) {
  const m = new THREE.Mesh(geo, mat); m.castShadow = shadow; m.receiveShadow = true;
  if (loc) m.position.set(...loc);
  parent.add(m); return m;
}
const zUp = (g) => g.rotateX(Math.PI / 2);   // three's spheres/capsules are Y-up; Blender's are Z-up
function ellipsoid(size, seg = 32) { return zUp(new THREE.SphereGeometry(1, seg, Math.max(8, seg / 2))).scale(...size); }
function capsule(length, r, down = true) {
  return zUp(new THREE.CapsuleGeometry(r, length, 6, 20)).translate(0, 0, down ? -length / 2 : length / 2);
}
function torus(major, minor, scale = [1, 1, 1]) { return new THREE.TorusGeometry(major, minor, 12, 40).scale(...scale); }
function hemisphere(r, upper = true) {
  return zUp(new THREE.SphereGeometry(r, 40, 20, 0, Math.PI * 2, upper ? 0 : Math.PI / 2, Math.PI / 2));
}

/** smooth closed body from rings (z, rx, ry, yOffset): rings are interpolated (Catmull-Rom) and capped with domes */
function loft(rings, seg = 40, sub = 6) {
  const pick = (i) => rings[clamp(i, 0, rings.length - 1)];
  const cr = (a, b, c, d, u) => 0.5 * (2 * b + (-a + c) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (-a + 3 * b - 3 * c + d) * u * u * u);
  let R = [];
  for (let i = 0; i < rings.length - 1; i++)
    for (let s = 0; s < sub; s++) {
      const u = s / sub, r = [0, 1, 2, 3].map((k) => cr(pick(i - 1)[k], pick(i)[k], pick(i + 1)[k], pick(i + 2)[k], u));
      R.push(r);
    }
  R.push(rings[rings.length - 1]);
  const dome = (r, dir) => [0.5, 0.8, 0.95].map((k) => [r[0] + dir * 0.018 * k, r[1] * Math.sqrt(1 - k * k), r[2] * Math.sqrt(1 - k * k), r[3]]);
  R = [...dome(R[0], -1).reverse(), ...R, ...dome(R[R.length - 1], 1)];
  const pos = [], idx = [];
  for (const [z, rx, ry, yo] of R)
    for (let i = 0; i <= seg; i++) { const a = 2 * Math.PI * i / seg; pos.push(rx * Math.cos(a), yo + ry * Math.sin(a), z); }
  const W = seg + 1;
  for (let j = 0; j < R.length - 1; j++)
    for (let i = 0; i < seg; i++) { const a = j * W + i, b = a + 1, c = a + W, d = c + 1; idx.push(a, b, d, a, d, c); }
  for (const [j, flip] of [[0, true], [R.length - 1, false]]) {                 // close the poles
    const c = pos.length / 3, r = R[j]; pos.push(0, r[3], r[0] + (flip ? -0.004 : 0.004));
    for (let i = 0; i < seg; i++) { const a = j * W + i; flip ? idx.push(c, a + 1, a) : idx.push(c, a, a + 1); }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx);
  g.computeVertexNormals(); return g;
}

/** tube along a smooth curve through pts, radius tapering through radii (one per point), capped */
export function tube(pts, radii, { samples = 10, radial = 6 } = {}) {
  const curve = new THREE.CatmullRomCurve3(pts, false, "centripetal");
  const frames = curve.computeFrenetFrames(samples, false);
  const pos = [], idx = [];
  const rAt = (u) => { const x = u * (radii.length - 1), i = Math.min(Math.floor(x), radii.length - 2); return radii[i] + (radii[i + 1] - radii[i]) * (x - i); };
  for (let s = 0; s <= samples; s++) {
    const u = s / samples, p = curve.getPointAt(u), r = rAt(u), N = frames.normals[s], B = frames.binormals[s];
    for (let k = 0; k < radial; k++) {
      const a = 2 * Math.PI * k / radial, c = Math.cos(a) * r, sn = Math.sin(a) * r;
      pos.push(p.x + N.x * c + B.x * sn, p.y + N.y * c + B.y * sn, p.z + N.z * c + B.z * sn);
    }
  }
  for (let s = 0; s < samples; s++)
    for (let k = 0; k < radial; k++) {
      const a = s * radial + k, b = s * radial + (k + 1) % radial, c = a + radial, d = b + radial; idx.push(a, c, b, b, c, d);
    }
  for (const [s, end] of [[0, curve.getPointAt(0)], [samples, curve.getPointAt(1)]]) {
    const c = pos.length / 3; pos.push(end.x, end.y, end.z);
    for (let k = 0; k < radial; k++) { const a = s * radial + k, b = s * radial + (k + 1) % radial; s ? idx.push(c, a, b) : idx.push(c, b, a); }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx);
  g.computeVertexNormals(); return g;
}

// ------------------------------------------------------------------ face pieces (built in stickman units under a face scaled by K)
const onHead = (u, v, out = 0) => { const R = HEAD_R + out; return V(u, -Math.sqrt(Math.max(R * R - u * u - v * v, 1e-9)), v); };
const SHAPES = {   // mouth width, upper(t), lower(t), t in [-1, 1]
  basis: [0.0072, (t) => 0.0006 - 0.0016 * (1 - t * t), (t) => -0.0006 - 0.0016 * (1 - t * t)],
  smile: [0.0105, (t) => 0.0008 + 0.0042 * t * t - 0.0042, (t) => -0.0008 + 0.0042 * t * t - 0.0050],
  open: [0.0080, (t) => 0.0020 * Math.sqrt(1 - t * t), (t) => -0.0075 * Math.sqrt(1 - t * t)],
  oh: [0.0045, (t) => 0.0040 * Math.sqrt(1 - t * t), (t) => -0.0055 * Math.sqrt(1 - t * t)],
  frown: [0.0090, (t) => 0.0006 - 0.0035 * t * t + 0.0010, (t) => -0.0006 - 0.0035 * t * t + 0.0010],
  grin: [0.0118, (t) => 0.0010 + 0.0030 * t * t - 0.0030, (t) => 0.0010 + 0.0030 * t * t - 0.0030 - 0.0085 * (1 - t * t) ** 0.7],
};
export const MOUTH_SHAPES = ["smile", "open", "oh", "frown", "grin"];
function mouthShape(kind) {
  const [w, up, lo] = SHAPES[kind];
  return [...Array(MOUTH_N)].map((_, i) => { const t = -1 + 2 * i / (MOUTH_N - 1); return [t * w, up(t), lo(t)]; });
}
function mouthLayer(fn, out) {
  const verts = (kind) => mouthShape(kind).flatMap(([u, a, b]) => { const [top, bot] = fn(a, b); return [onHead(u, MOUTH_V0 + top, out), onHead(u, MOUTH_V0 + bot, out)]; });
  const flat = (vs) => new THREE.Float32BufferAttribute(vs.flatMap((p) => [p.x, p.y, p.z]), 3);
  const g = new THREE.BufferGeometry(); g.setAttribute("position", flat(verts("basis")));
  const idx = []; for (let i = 0; i < MOUTH_N - 1; i++) { const a = 2 * i; idx.push(a, a + 1, a + 3, a, a + 3, a + 2); }
  g.setIndex(idx); g.computeVertexNormals();
  g.morphAttributes.position = MOUTH_SHAPES.map((k) => flat(verts(k)));
  return g;
}
function browGeo() {
  const w = 0.0064, y = -HEAD_R - 0.0004;
  const pts = [-w, -w / 3, w / 3, w].map((x) => V(x, y + 0.0004 * (x / w) ** 2, 0.0015 * (1 - (x / w) ** 2)));
  return tube(pts, [1.15, 1.2, 0.95, 0.45].map((r) => r * 0.00105), { samples: 12, radial: 8 });
}

// ------------------------------------------------------------------ hair
function inRegion(n, margin = 0) {
  const ang = Math.atan2(n.x, -n.y);
  const fringe = n.y < 0.2 ? 0.035 * Math.sin(ang * 5) : 0;
  const th = (n.y < 0 ? 0.5 * -n.y : -0.5 * n.y) + 0.1 + fringe;
  return n.z > th + margin;
}
function hairGeo(R) {
  // cap: the hair region of a slightly larger sphere
  const s = zUp(new THREE.SphereGeometry(R * 1.02, 64, 32)).toNonIndexed();
  const p = s.attributes.position, keep = [];
  for (let i = 0; i < p.count; i += 3) {
    const ok = [0, 1, 2].every((k) => inRegion(V(p.getX(i + k), p.getY(i + k), p.getZ(i + k)).normalize(), 0.04));
    if (ok) for (let k = 0; k < 3; k++) keep.push(p.getX(i + k), p.getY(i + k), p.getZ(i + k));
  }
  const cap = new THREE.BufferGeometry(); cap.setAttribute("position", new THREE.Float32BufferAttribute(keep, 3));
  const nrm = keep.slice(); for (let i = 0; i < nrm.length; i += 3) { const l = Math.hypot(nrm[i], nrm[i + 1], nrm[i + 2]); nrm[i] /= l; nrm[i + 1] /= l; nrm[i + 2] /= l; }
  cap.setAttribute("normal", new THREE.Float32BufferAttribute(nrm, 3));   // exact sphere normals: smooth
  // ~260 tapered strand clumps combed forward/down from a golden-angle spread of roots, plus a cowlick
  const parts = [cap], golden = Math.PI * (3 - Math.sqrt(5)), N = 3000, rnd = random(7);
  for (let i = 0; i < N; i++) {
    const z = 1 - 2 * (i + 0.5) / N, rr = Math.sqrt(1 - z * z), th = golden * i;
    let n = V(rr * Math.cos(th), rr * Math.sin(th), z);
    if (!inRegion(n, 0.06)) continue;
    const front = n.y < -0.25;
    const L = front ? rnd.range(0.05, 0.075) : rnd.range(0.07, 0.1);
    const comb = front ? V(0.9, 0.1, -0.3) : V(rnd.range(-0.1, 0.1), 0.35, -1.0);
    const pts = [n.clone().multiplyScalar(R)];
    for (const rad of [1.05, 1.07, 1.05]) {
      const t = comb.clone().sub(n.clone().multiplyScalar(comb.dot(n)));
      if (t.length() < 1e-4) t.set(0, -1, 0);
      n = n.clone().add(t.normalize().multiplyScalar((L / 3) / R)).normalize();
      pts.push(n.clone().multiplyScalar(R * rad));
    }
    parts.push(tube(pts, [1.0, 0.95, 0.65, 0.12].map((w) => w * 0.0072), { samples: 8, radial: 6 }));
  }
  parts.push(tube([V(0, -0.02, R + 0.005), V(0.01, -0.035, R + 0.06), V(0.035, 0, R + 0.08)], [0.009, 0.0063, 0.0014], { samples: 12, radial: 8 }));
  return mergeGeometries(parts.map((g) => {
    if (g.index) g = g.toNonIndexed();                          // merge needs all parts alike; keeps the smooth normals
    g.deleteAttribute("uv"); return g;
  }));
}

// ------------------------------------------------------------------ build
/**
 * Build one character.  Colours tint real fabric textures: top = hoodie (mustard by default), pants = denim,
 * hair, skin.  Returns {root, J, anim}.  Add `root` to the scene (Stage.character() does that for you).
 */
export async function build({ name = "guy", loc = [0, 0, 0], heading = 0, top = [1.0, 0.52, 0.1], pants = [0.55, 0.7, 1.0],
  hair = [0.045, 0.024, 0.014], skin = M.SKIN, iris = [0.28, 0.15, 0.06], texRes = "1k" } = {}) {
  const [jersey, denimT] = await Promise.all([PH.texture("cotton_jersey", texRes), PH.texture("denim_fabric_05", texRes)]);
  const skinM = M.skin(skin), faceM = M.skin(skin, { blush: true, headR: HR });
  const hood = M.triplanar(jersey, { tint: top, scale: 7 });
  const rib = M.triplanar(jersey, { tint: top.map((c) => c * 0.88), scale: 14 });
  const denim = M.triplanar(denimT, { tint: pants, scale: 5 });
  const hairM = M.hair(hair);
  const shoe = M.flat([0.92, 0.92, 0.9], 0.55, { bump: 0.1, bumpScale: 600 }), sole = M.flat([0.75, 0.1, 0.1], 0.5);
  const lace = M.flat([0.95, 0.95, 0.93], 0.7, { bump: 0.2, bumpScale: 2000 }), aglet = M.flat([0.8, 0.8, 0.82], 0.25, { metal: 1 });
  const J = {};
  const root = J.root = joint(name); root.position.set(...loc); root.rotation.z = heading * DEG;
  const thigh = 0.23, shin = 0.22, leg = thigh + shin + 0.06;
  J.hips = joint("hips", root, [0, 0, leg]); J.hips.userData.z0 = leg;
  mesh(loft([[-0.09, 0.115, 0.085, 0], [-0.02, 0.13, 0.095, 0], [0.06, 0.13, 0.095, 0]]), denim, J.hips);
  J.chest = joint("chest", J.hips);
  const topZ = 0.36;
  mesh(loft([[0.02, 0.137, 0.1, 0], [0.12, 0.15, 0.108, 0], [0.25, 0.155, 0.108, 0], [0.32, 0.14, 0.1, 0], [topZ, 0.085, 0.07, 0.005]]), hood, J.chest);
  mesh(torus(0.135, 0.018, [1, 0.75, 1]), rib, J.chest, { loc: [0, 0, 0.02] });
  mesh(torus(0.085, 0.034, [1.15, 1, 0.8]), hood, J.chest, { loc: [0, 0.02, topZ - 0.01] });
  for (const sx of [1, -1]) {
    const s = mesh(capsule(0.085, 0.0045), lace, J.chest, { loc: [sx * 0.032, -0.102, topZ - 0.035] });
    mesh(capsule(0.014, 0.005), aglet, s, { loc: [0, 0, -0.085] });
  }
  J.neck = joint("neck", J.chest, [0, 0, topZ - 0.01]);
  J.head = joint("head", J.neck);
  mesh(capsule(0.05, 0.042, false), skinM, J.head);
  const hc = V(0, 0, 0.03 + HR * 0.93);
  const head = mesh(ellipsoid([HR, HR, HR], 96), faceM, J.head, { loc: hc.toArray() });
  mesh(hairGeo(HR), hairM, head);
  for (const sx of [1, -1]) mesh(ellipsoid([0.022, 0.03, 0.042], 24), skinM, head, { loc: [sx * HR * 0.97, 0.01, -0.012] });
  // eyes: eyeball (gaze rotates it in its socket) + upper/lower skin lids
  const eyeM = M.eye(RE, iris);
  // lids: skin with a dark lash line along the rim (reads like real eyelids at any size)
  const lidM = M.patch(new THREE.MeshPhysicalMaterial({ color: new THREE.Color().setRGB(...skin), roughness: 0.4, sheen: 0.6, sheenRoughness: 0.45,
    sheenColor: new THREE.Color().setRGB(0.9, 0.32, 0.2), side: THREE.DoubleSide }), {
    key: "lid",
    color: "float rim = smoothstep(0.0, 0.0032, abs(vObjPos.z)); diffuseColor.rgb = mix(vec3(0.035, 0.02, 0.015), diffuseColor.rgb, mix(0.0, 1.0, rim));",
  });
  for (const [side, sx] of [["L", 1], ["R", -1]]) {
    const d = V(Math.sin(sx * EYE_OUT * DEG) * Math.cos(EYE_UP * DEG), -Math.cos(EYE_OUT * DEG) * Math.cos(EYE_UP * DEG), Math.sin(EYE_UP * DEG));
    const sock = joint("socket_" + side, J.head, hc.clone().add(d.clone().multiplyScalar(HR - 0.55 * RE)).toArray());
    // socket frame: -Y along d (outward), Z as close to up as possible (Blender to_track_quat('-Y', 'Z'))
    const Y = d.clone().negate(), Z = V(0, 0, 1).sub(Y.clone().multiplyScalar(Y.z)).normalize(), X = new THREE.Vector3().crossVectors(Y, Z);
    sock.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(X, Y, Z));
    const eyeJ = joint("eye_" + side, sock);
    mesh(ellipsoid([RE, RE, RE], 48), eyeM, eyeJ);
    const lid = joint("lid_" + side, sock); lid.rotation.x = lidAngle(1) * DEG;
    mesh(hemisphere(RE * 1.07), lidM, lid);
    const low = joint("lidlo_" + side, sock); low.rotation.x = 62 * DEG;
    mesh(hemisphere(RE * 1.06, false), lidM, low);
    J["eye_" + side] = eyeJ; J["lid_" + side] = lid;
  }
  const face = joint("face", J.head, hc.toArray()); face.scale.setScalar(K);
  const browG = browGeo(), browM = hairM;
  for (const [side, sx] of [["L", 1], ["R", -1]]) {
    const bp = joint("brow_" + side, face); bp.rotation.set(-BROW_UP * DEG, 0, sx * 22 * DEG);
    const b = mesh(browG, browM, bp, { shadow: false });
    if (sx < 0) b.scale.x = -1;                                   // mirror so the thick end is always on the inside
    J["brow_" + side] = bp;
  }
  mesh(ellipsoid([0.0034, 0.0026, 0.0028], 24), faceM, face, { loc: onHead(0, -0.0045, -0.0014).toArray() });
  const layer = (fn, out, mat) => { const m = mesh(mouthLayer(fn, out), mat, face, { shadow: false }); m.morphTargetInfluences = [0, 0, 0, 0, 0]; return m; };
  const decal = (col, rough, o, order) => M.flat(col, rough, { ...o, polygonOffset: -order, side: THREE.DoubleSide });
  J.mouthLayers = [
    layer((a, b) => [a + 0.00075, b - 0.00075], 0.0002, decal([0.78, 0.40, 0.38], 0.35, { sheen: 0.4, sheenColor: [0.9, 0.3, 0.25] }, 1)),
    layer((a, b) => [a, b], 0.00034, decal([0.16, 0.025, 0.03], 0.6, {}, 2)),
    layer((a, b) => [b + clamp((a - b - 0.002) * 0.35, 0, 0.003), b + 0.00012], 0.0004, decal([0.72, 0.26, 0.28], 0.35, {}, 3)),
    layer((a, b) => [a - 0.0001, a - 0.0001 - clamp((a - b - 0.0008) * 0.5, 0, 0.0026)], 0.00046, decal([0.93, 0.91, 0.86], 0.25, { coat: 0.4 }, 4)),
  ];
  // arms: knit sleeves, ribbed cuffs, four-finger hands
  const upper = 0.18, fore = 0.16;
  for (const [side, sx] of [["L", 1], ["R", -1]]) {
    const sh = joint("sh_" + side, J.chest, [sx * 0.15, 0, topZ - 0.06]);
    mesh(capsule(upper, 0.045), hood, sh);
    const el = joint("el_" + side, sh, [0, 0, -upper]);
    mesh(capsule(fore - 0.012, 0.041), hood, el);
    mesh(torus(0.034, 0.012), rib, el, { loc: [0, 0, -fore + 0.006] });
    mesh(capsule(0.03, 0.022), skinM, el, { loc: [0, 0, -fore + 0.01] });
    mesh(ellipsoid([0.04, 0.022, 0.044], 32), skinM, el, { loc: [0, 0, -fore - 0.04] });
    [-0.024, 0, 0.024].forEach((fx, i) => {
      const fb = joint("finger" + i + side, el, [fx * sx, -0.002, -fore - 0.074]);
      fb.rotation.set((-22 - 6 * i) * DEG, -sx * fx * 300 * DEG, 0);
      mesh(capsule(0.042 - 0.004 * Math.abs(i - 1), 0.0115), skinM, fb);
    });
    const tb = joint("thumb" + side, el, [-sx * 0.03, -0.014, -fore - 0.03]); tb.rotation.set(-35 * DEG, sx * 40 * DEG, 0);
    mesh(capsule(0.036, 0.012), skinM, tb);
    J["sh_" + side] = sh; J["el_" + side] = el;
  }
  for (const [side, sx] of [["L", 1], ["R", -1]]) {
    const hp = joint("hip_" + side, J.hips, [sx * 0.068, 0, -0.03]);
    mesh(capsule(thigh, 0.058), denim, hp);
    const kn = joint("kn_" + side, hp, [0, 0, -thigh]);
    mesh(capsule(shin, 0.052), denim, kn);
    mesh(ellipsoid([0.058, 0.105, 0.05], 32), shoe, kn, { loc: [0, -0.04, -shin - 0.035] });
    mesh(ellipsoid([0.06, 0.107, 0.018], 32), sole, kn, { loc: [0, -0.04, -shin - 0.07] });
    J["hip_" + side] = hp; J["kn_" + side] = kn;
  }
  J.sh_L.rotation.y = -8 * DEG; J.sh_R.rotation.y = 8 * DEG;
  const anim = new Anim(J, { loc, heading });
  return { root, J, anim };
}

export const lidAngle = (openness) => 90 - 140 * openness;   // upper-lid rotation (deg): 1 normal, ~0.08 shut, 1.3 wide

// ------------------------------------------------------------------ animation
const JOINTS = ["hips", "chest", "neck", "head", "sh_L", "el_L", "sh_R", "el_R", "hip_L", "kn_L", "hip_R", "kn_R",
  "eye_L", "eye_R", "brow_L", "brow_R"];

/**
 * Keyframes for one character, in film seconds.  Same API as the Blender version:
 *   A.pose(t, {joint: [rx, ry, rz], loc: [x, y, z], heading: deg, bob: metres})
 *   A.face(t, {smile, open, oh, frown, grin, brow, brow_tilt, eyes, gaze: [x, y]})
 *   A.blink(t);  const tEnd = A.walk(t0, [x0, y0, z], [x1, y1, z], {step, stride, bob})
 */
export class Anim {
  constructor(J, { loc = [0, 0, 0], heading = 0 } = {}) {
    this.J = J; this.tr = new Map(); this.cur = new Map();
    for (const j of JOINTS) ["x", "y", "z"].forEach((a) => this._ch(`${j}.${a}`, J[j].rotation[a] / DEG));
    ["x", "y", "z"].forEach((a, i) => this._ch("loc." + a, loc[i]));
    this._ch("heading", heading); this._ch("bob", 0);
    MOUTH_SHAPES.forEach((k) => this._ch("m." + k, 0));
    this._ch("lid", lidAngle(1));
  }
  _ch(name, rest) { this.tr.set(name, new Track(rest)); this.cur.set(name, rest); }
  _key(t, name, v) { if (v !== undefined) this.cur.set(name, v); this.tr.get(name).key(t, this.cur.get(name)); }
  pose(t, P) {
    for (const [j, d] of Object.entries(P)) {
      if (j === "loc") ["x", "y", "z"].forEach((a, i) => this._key(t, "loc." + a, d[i]));
      else if (j === "heading") this._key(t, "heading", d);
      else if (j === "bob") this._key(t, "bob", d);
      else if (this.tr.has(j + ".x")) ["x", "y", "z"].forEach((a, i) => this._key(t, `${j}.${a}`, d[i]));
      else throw new Error(`unknown joint "${j}"`);
    }
    return this;
  }
  face(t, { smile, open, oh, frown, grin, brow, brow_tilt, eyes, gaze } = {}) {
    const mouth = { smile, open, oh, frown, grin };
    if (Object.values(mouth).some((v) => v !== undefined)) MOUTH_SHAPES.forEach((k) => this._key(t, "m." + k, mouth[k] || 0));
    for (const [side, sx] of [["L", 1], ["R", -1]]) {
      if (brow !== undefined || brow_tilt !== undefined) {
        if (brow !== undefined) this.cur.set(`brow_${side}.x`, -BROW_UP - brow);
        if (brow_tilt !== undefined) this.cur.set(`brow_${side}.y`, -sx * brow_tilt);
        ["x", "y", "z"].forEach((a) => this._key(t, `brow_${side}.${a}`));
      }
      if (gaze) [-gaze[1], 0, gaze[0]].forEach((v, i) => this._key(t, `eye_${side}.${"xyz"[i]}`, v));
    }
    if (eyes !== undefined) this._key(t, "lid", lidAngle(eyes));
    return this;
  }
  blink(t) { const e = this.cur.get("lid"); this._key(t - 0.06, "lid", e); this._key(t, "lid", lidAngle(0.08)); this._key(t + 0.07, "lid", e); return this; }
  walk(t0, p0, p1, { step = 0.42, stride = 0.26, arms = true, bob = 0.02 } = {}) {
    const a = V(...p0), d = V(...p1).sub(a), dist = d.length();
    const heading = Math.atan2(d.x, -d.y) / DEG, n = Math.max(2, Math.round(dist / stride)), q = 8;
    this.pose(t0, { loc: p0, heading });
    for (let i = 0; i <= n * q; i++) {
      const k = i / q, t = t0 + k * step, s = easeTrap(k / n, 1 / n), ph = Math.PI * k, sw = Math.sin(ph);
      const amp = Math.min(1, k * 1.5, (n - k) * 1.5), p = a.clone().add(d.clone().multiplyScalar(s));
      const P = { loc: p.toArray(), hip_L: [-26 * sw * amp, 0, 0], hip_R: [26 * sw * amp, 0, 0],
        kn_L: [Math.max(0, Math.sin(ph + 1.2)) * 42 * amp + 4, 0, 0], kn_R: [Math.max(0, Math.sin(ph + 1.2 + Math.PI)) * 42 * amp + 4, 0, 0],
        bob: (Math.abs(Math.cos(ph)) - 0.43) * bob * amp, hips: [-4 * amp, 0, 4 * sw * amp], chest: [-3 * amp, 0, -6 * sw * amp] };
      if (arms) Object.assign(P, { sh_L: [24 * sw * amp, -8, 0], sh_R: [-24 * sw * amp, 8, 0],
        el_L: [-18 - 10 * Math.max(0, -sw) * amp, 0, 0], el_R: [-18 - 10 * Math.max(0, sw) * amp, 0, 0] });
      this.pose(t, P);
    }
    return t0 + n * step;
  }
  /** breathing: a small hip rise every `period` seconds from t0 to t1 */
  breathe(t0, t1, { period = 0.9, amount = 0.006 } = {}) {
    for (let t = t0; t < t1; t += period) { this.pose(t, { bob: 0 }); this.pose(t + period / 2, { bob: amount }); }
    return this;
  }
  apply(t) {
    const J = this.J, v = (n) => this.tr.get(n).value(t);
    for (const j of JOINTS) J[j].rotation.set(v(j + ".x") * DEG, v(j + ".y") * DEG, v(j + ".z") * DEG);
    J.eye_L.rotation.z -= EYE_CONVERGE * DEG; J.eye_R.rotation.z += EYE_CONVERGE * DEG;   // sockets splay out; eyes look ahead
    J.root.position.set(v("loc.x"), v("loc.y"), v("loc.z"));
    J.root.rotation.z = v("heading") * DEG;
    J.hips.position.z = J.hips.userData.z0 + v("bob");
    const inf = MOUTH_SHAPES.map((k) => v("m." + k));
    for (const m of J.mouthLayers) m.morphTargetInfluences = inf;
    J.lid_L.rotation.x = J.lid_R.rotation.x = v("lid") * DEG;
  }
}

/** seated base pose (thighs forward, knees bent); sit the root at seat height */
export function sit(A, t, extra = {}) {
  A.pose(t, { hip_L: [-88, 0, -4], hip_R: [-88, 0, 4], kn_L: [86, 0, 0], kn_R: [86, 0, 0], hips: [-4, 0, 0], chest: [0, 0, 0], ...extra });
}

/** ready-made poses (degrees), from references/character.md */
export const POSES = {
  REST: { chest: [0, 0, 0], head: [0, 0, 0], sh_L: [-30, -8, 0], sh_R: [-30, 8, 0], el_L: [-50, 0, 0], el_R: [-50, 0, 0] },
  STAND: { sh_L: [0, -8, 0], sh_R: [0, 8, 0], el_L: [-8, 0, 0], el_R: [-8, 0, 0], chest: [0, 0, 0], head: [0, 0, 0] },
  FOLD: { sh_L: [-50, -5, 0], sh_R: [-50, 5, 0], el_L: [-80, 0, -60], el_R: [-80, 0, 60], chest: [-6, 0, 0] },
  SHRUG: { sh_L: [-20, -62, 0], sh_R: [-20, 62, 0], el_L: [-105, 0, -20], el_R: [-105, 0, 20], head: [0, 14, 0] },
  PRESENT: { sh_L: [-35, -55, 0], sh_R: [-35, 55, 0], el_L: [-60, 0, -35], el_R: [-60, 0, 35] },
  WAVE_UP: { sh_R: [-25, 165, 0], el_R: [-20, 0, -25] },
  POINT_FWD: { sh_R: [-95, 10, 0], el_R: [-5, 0, 0] },
  POINT_UP_LEFT: { sh_L: [-150, -35, 0], el_L: [-10, 0, 0] },
  CHEER: { sh_L: [-20, -150, 0], sh_R: [-20, 150, 0], el_L: [-20, 0, 20], el_R: [-20, 0, -20], head: [-12, 0, 0] },
  HOLD_FRONT: { sh_L: [-55, -10, 0], sh_R: [-55, 10, 0], el_L: [-60, 0, -30], el_R: [-60, 0, 30] },
};

/** wave: raise the right hand and swing the forearm `times` times from t */
export function wave(A, t, times = 5, rate = 0.17) {
  A.pose(t, POSES.WAVE_UP);
  for (let i = 1; i <= times; i++) A.pose(t + i * rate, { el_R: [-20, 0, -25 + (i % 2 ? 40 : 0)] });
  return t + (times + 1) * rate;
}
