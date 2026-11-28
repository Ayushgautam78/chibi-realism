// Sets: real worlds around the character.  Two kinds:
//   photo sets  - the character stands inside a Poly Haven HDRI photo projected onto the ground (park, stadium,
//                 street, lounge...).  Photoreal with almost no geometry: the best choice on phones.
//   built sets  - 3D terrain, scattered real models, textured houses (hill station, forest) and the night room.
// Everything uses Z up, metres, and the action area around the origin.
import * as THREE from "three";
import { DEG, random, noise3, clamp } from "./core.js";
import * as M from "./materials.js";
import * as PH from "./polyhaven.js";

// ------------------------------------------------------------------ building blocks
export function box(size, loc, mat, { parent, rot = [0, 0, 0], shadow = true } = {}) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(...size), mat);
  m.position.set(...loc); m.rotation.order = "ZYX"; m.rotation.set(rot[0] * DEG, rot[1] * DEG, rot[2] * DEG);
  m.castShadow = shadow; m.receiveShadow = true;
  (parent || _stage.scene).add(m); return m;
}
let _stage = null;                         // the stage the set functions add to (set by use())
export function use(stage) { _stage = stage; return api; }

/** bounding box of an object in its parent's space */
const bounds = (o) => { o.updateMatrixWorld(true); return new THREE.Box3().setFromObject(o); };

/**
 * Place a Poly Haven model.  height (m) sizes it to a target height instead of scale.  keep/drop filter mesh
 * names by substring.  The model's base is put on the ground (z from groundHeight unless loc has a z).
 */
export async function model(id, { loc = [0, 0], rot = 0, scale = 1, height, keep, drop, onGround = true, res = "1k", required = false, center = false } = {}) {
  let o;
  try { o = await PH.model(id, res); } catch (e) {               // a missing prop should not sink the whole film
    if (required) throw e;
    console.warn(`skipped model "${id}": ${e.message}`); return null;
  }
  if (keep || drop) {
    const gone = [];
    o.traverse((m) => { if (m.isMesh && ((keep && !keep.some((k) => m.name.includes(k))) || (drop && drop.some((k) => m.name.includes(k))))) gone.push(m); });
    gone.forEach((m) => m.removeFromParent());                // removed, so they don't count in the size either
  }
  const holder = new THREE.Group(); holder.add(o);
  const b = bounds(o), h0 = b.max.z - b.min.z || 1, s = height ? height / h0 : scale, c = b.getCenter(new THREE.Vector3());
  o.position.set(center ? -c.x : 0, center ? -c.y : 0, -b.min.z);   // base on the ground; center=true also centres the footprint on loc
  holder.scale.setScalar(s); holder.rotation.z = rot * DEG;
  const z = loc.length > 2 ? loc[2] : (onGround ? groundHeight(loc[0], loc[1]) : 0);
  holder.position.set(loc[0], loc[1], z);
  _stage.scene.add(holder); return holder;
}

/**
 * Scatter copies of a model on the ground as GPU instances (hundreds are cheap).  area = [x0, x1, y0, y1];
 * avoid = circles [x, y, r] kept clear; height = [lo, hi] metres, or scale = [lo, hi].
 */
export async function scatter(id, count, area, { seed = 0, scale = [0.8, 1.3], height, avoid = [[0, 0, 8]], minGap = 2, keep, zOff = 0, res = "1k", shadows = true } = {}) {
  const src = await PH.model(id, res);
  src.updateMatrixWorld(true);
  // many Poly Haven files hold several variants side by side (three saplings, a set of rocks): use one per copy
  const variants = variantsOf(src).map((v) => {
    const parts = v.meshes.filter((m) => !keep || keep.some((k) => m.name.includes(k)));
    const b = new THREE.Box3(); parts.forEach((m) => b.expandByObject(m));
    const c = b.getCenter(new THREE.Vector3());
    return { parts, h0: b.max.z - b.min.z || 1, centre: new THREE.Matrix4().makeTranslation(-c.x, -c.y, -b.min.z), mats: [] };
  }).filter((v) => v.parts.length);
  const rnd = random(seed + 101), placed = [];
  for (let tries = 0; placed.length < count && tries < count * 40; tries++) {
    const x = rnd.range(area[0], area[1]), y = rnd.range(area[2], area[3]);
    if (avoid.some(([ax, ay, ar]) => Math.hypot(x - ax, y - ay) < ar) || placed.some(([px, py]) => Math.hypot(x - px, y - py) < minGap)) continue;
    placed.push([x, y]);
    const v = variants[Math.floor(rnd() * variants.length)];
    const s = height ? rnd.range(...height) / v.h0 : rnd.range(...scale);
    const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y, groundHeight(x, y) + zOff),
      new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), rnd() * Math.PI * 2), new THREE.Vector3(s, s, s));
    v.mats.push(m.multiply(v.centre));                             // scale and turn about the variant's footprint centre
  }
  for (const v of variants)
    for (const p of v.parts) {
      if (!v.mats.length) continue;
      const im = new THREE.InstancedMesh(p.geometry, p.material, v.mats.length);
      v.mats.forEach((m, i) => im.setMatrixAt(i, m.clone().multiply(p.matrixWorld)));
      im.castShadow = shadows; im.receiveShadow = true; im.frustumCulled = false;
      _stage.scene.add(im);
    }
  return placed;
}

/** top-level pieces of a model whose footprints don't overlap = separate variants; otherwise one variant */
function variantsOf(root) {
  const top = root.children[0]?.children || [];
  const groups = top.map((n) => { const meshes = []; n.traverse((m) => m.isMesh && meshes.push(m)); return { meshes, box: new THREE.Box3().setFromObject(n) }; })
    .filter((g) => g.meshes.length);
  const apart = groups.length > 1 && groups.every((g, i) => groups.every((h, j) => i === j ||
    g.box.max.x < h.box.min.x || h.box.max.x < g.box.min.x || g.box.max.y < h.box.min.y || h.box.max.y < g.box.min.y));
  if (apart) return groups;
  const meshes = []; root.traverse((m) => m.isMesh && meshes.push(m));
  return [{ meshes }];
}

// terrain ---------------------------------------------------------
const T = { amp: 0, flatR: 6, scale: 60, seed: 1, rise: 0, valley: 0 };
/**
 * terrain height at (x, y): a flat pad near the origin, rolling slopes beyond; `rise` lifts the ground toward +Y
 * (a hillside behind the action), `valley` drops it away toward +Y (a viewpoint: the land falls away past the pad).
 */
export function groundHeight(x, y) {
  if (!T.amp && !T.rise && !T.valley) return 0;
  const r = Math.hypot(x, y);
  let w = clamp((r - T.flatR) / (T.flatR * 1.5), 0, 1); w = w * w * (3 - 2 * w);
  const px = x / T.scale + T.seed * 17.3, py = y / T.scale - T.seed * 5.1;
  let n = 0; for (let o = 0; o < 5; o++) n += noise3(px * 2 ** o, py * 2 ** o, 0) / 2 ** o;
  let v = clamp((y - T.flatR * 0.9) / (T.flatR * 9), 0, 1); v = v * v * (3 - 2 * v);
  return w * (T.amp * n + T.rise * Math.max(0, y) / 100 * r / 40) - T.valley * v;
}
/** displaced ground; grass on gentle slopes, rock on steep ones */
export async function terrain({ size = 400, res = 160, amp = 14, flatR = 6, scale = 60, seed = 1, rise = 30, valley = 0, grass = "aerial_grass_rock",
  rock = "cliff_side", texScale = 0.25, grassTint = [0.9, 1, 0.85] } = {}) {
  Object.assign(T, { amp, flatR, scale, seed, rise, valley });
  const g = new THREE.PlaneGeometry(size, size, res, res), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) p.setZ(i, groundHeight(p.getX(i), p.getY(i)));
  g.computeVertexNormals();
  const [gt, rt] = await Promise.all([PH.texture(grass), PH.texture(rock)]);
  const m = new THREE.Mesh(g, M.terrain(gt, rt, { scale: texScale, grassTint }));
  m.receiveShadow = true; m.name = "terrain"; _stage.scene.add(m);
  return m;
}
export function resetTerrain() { Object.assign(T, { amp: 0, rise: 0, valley: 0 }); }

/** cottage / town house: textured walls, windows with frames, a door, gable or flat roof; lit = glowing windows */
export async function house(loc, { w = 6, d = 5, h = 3.2, rot = 0, floors = 1, wall = "clay_plaster", wallTint = [0.95, 0.85, 0.75],
  roof = "corrugated_iron", roofTint = [0.75, 0.2, 0.15], roofKind = "gable", lit = false } = {}) {
  const root = new THREE.Group(); root.position.set(loc[0], loc[1], groundHeight(loc[0], loc[1]) - 0.3); root.rotation.z = rot * DEG;
  _stage.scene.add(root);
  const [wt, rt] = await Promise.all([PH.texture(wall), PH.texture(roof)]);
  const wm = M.triplanar(wt, { tint: wallTint, scale: 0.5 }), rm = M.triplanar(rt, { tint: roofTint, scale: 0.5, side: THREE.DoubleSide });
  const trim = M.flat([0.92, 0.9, 0.86], 0.5), glass = lit ? M.glow([1, 0.72, 0.4], 6) : M.flat([0.03, 0.04, 0.05], 0.05, { coat: 1 });
  const door = M.flat([0.25, 0.12, 0.07], 0.5), H = h * floors + 0.3, o = { parent: root };
  box([w, d, H], [0, 0, H / 2], wm, o);
  const nx = Math.max(1, Math.floor(w / 2.2));
  for (let f = 0; f < floors; f++) {
    const zc = 0.3 + f * h + h * 0.55;
    for (const side of [-1, 1])
      for (let i = 0; i < nx; i++) {
        const wx = -w / 2 + (i + 0.5) * w / nx;
        if (f === 0 && side === -1 && i === Math.floor(nx / 2)) { box([0.95, 0.06, 2], [wx, -d / 2 - 0.01, 1.3], door, o); continue; }
        box([0.9, 0.04, 1.1], [wx, side * (d / 2 + 0.005), zc], glass, { ...o, shadow: false });
        box([1.05, 0.03, 0.08], [wx, side * (d / 2 + 0.03), zc - 0.58], trim, o);
        box([1.05, 0.03, 0.08], [wx, side * (d / 2 + 0.03), zc + 0.58], trim, o);
      }
  }
  if (roofKind === "flat") box([w + 0.3, d + 0.3, 0.2], [0, 0, H + 0.1], rm, o);
  else {
    const pitch = 28 * DEG, half = d / 2 + 0.45, L = half / Math.cos(pitch);
    for (const side of [-1, 1]) box([w + 0.6, L, 0.08], [0, side * half / 2, H + half / 2 * Math.tan(pitch)], rm, { ...o, rot: [side * -28, 0, 0] });
    const top = H + d / 2 * Math.tan(pitch), shape = new THREE.Shape([new THREE.Vector2(-d / 2, 0), new THREE.Vector2(d / 2, 0), new THREE.Vector2(0, top - H)]);
    for (const gx of [-w / 2, w / 2]) {
      const g = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: 0.15, bevelEnabled: false }), wm);
      // shape x -> house depth (Y), shape y -> up (Z), extrusion -> along the house (X)
      g.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, 0, 1), new THREE.Vector3(1, 0, 0)));
      g.position.set(gx - 0.075, 0, H); g.castShadow = g.receiveShadow = true; root.add(g);
    }
  }
  return root;
}

/** wooden railing along a polyline [[x, y], ...] */
export async function railing(points, { height = 1, postGap = 1.6, wood = "brown_planks_05" } = {}) {
  const m = M.triplanar(await PH.texture(wood), { tint: [0.8, 0.65, 0.5], scale: 2 });
  const P = points.map(([x, y]) => new THREE.Vector3(x, y, groundHeight(x, y)));
  for (let i = 0; i < P.length - 1; i++) {
    const a = P[i], b = P[i + 1], seg = b.clone().sub(a), n = Math.max(1, Math.floor(seg.length() / postGap));
    for (let k = 0; k <= n; k++) { const p = a.clone().addScaledVector(seg, k / n); box([0.09, 0.09, height], [p.x, p.y, p.z + height / 2], m); }
    const mid = a.clone().add(b).multiplyScalar(0.5), ang = Math.atan2(seg.y, seg.x) / DEG;
    for (const hz of [height * 0.5, height]) box([seg.length(), 0.06, 0.07], [mid.x, mid.y, mid.z + hz], m, { rot: [0, 0, ang] });
  }
}

/** paved strip following the ground */
export async function path(points, { width = 2, tex = "cobblestone_floor_01", tint = [1, 1, 1], scale = 0.5 } = {}) {
  const P = points.map(([x, y]) => new THREE.Vector2(x, y)), pos = [], idx = [];
  P.forEach((p, i) => {
    const t = P[Math.min(i + 1, P.length - 1)].clone().sub(P[Math.max(i - 1, 0)]).normalize(), n = new THREE.Vector2(-t.y, t.x).multiplyScalar(width / 2);
    for (const q of [p.clone().add(n), p.clone().sub(n)]) pos.push(q.x, q.y, groundHeight(q.x, q.y) + 0.03);
  });
  for (let i = 0; i < P.length - 1; i++) { const a = 2 * i; idx.push(a, a + 1, a + 3, a, a + 3, a + 2); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  const m = new THREE.Mesh(g, M.triplanar(await PH.texture(tex), { tint, scale, side: THREE.DoubleSide })); m.receiveShadow = true;
  _stage.scene.add(m); return m;
}

// ------------------------------------------------------------------ photo sets
/**
 * The character inside a real place: an HDRI projected onto the ground, its light and reflections, a sun that
 * agrees with the photo, and a shadow catcher.  height = the photo's camera height (m) - raise it if the ground
 * looks too close / big, lower it if it looks far / small.  Stand the character near the origin (the tripod spot).
 */
export async function photo(hdri, { height = 1.7, radius = 150, rot = 0, strength = 1, sun = 1, shadow = 0.6, exposure = 0.3 } = {}) {
  const info = await _stage.hdri(hdri, { strength, rot, background: "ground", ground: { height, radius } });
  if (sun) _stage.sun({ scale: sun, area: 10 });                 // measured from the photo; sun = strength multiplier
  _stage.shadowCatcher({ opacity: shadow });
  _stage.autoExposure(exposure);                                  // exposure = bias in stops
  return info;
}

/** park / garden: lawn, hedges and trees from the photo; a real bench beside the action */
export async function park({ hdri = "symmetrical_garden", rot = 0, height = 1.7, props = true } = {}) {
  const info = await photo(hdri, { height, rot });
  if (props) await model("painted_wooden_bench", { loc: [2.6, 0.6], rot: -100 });
  return info;
}

/** stadium: the photo supplies pitch, stands and floodlights; a real football at his feet */
export async function stadium({ hdri = "stadium_01", rot = 0, height = 1.7, ball = true } = {}) {
  const info = await photo(hdri, { height, rot });
  if (ball) await model("football", { loc: [0.45, -0.35], height: 0.22, keep: ["inflated"] });
  return info;
}

/** town street from a photo; add street props if wanted */
export async function street({ hdri = "wide_street_01", rot = 0, height = 1.7, props = false } = {}) {
  const info = await photo(hdri, { height, rot });
  if (props) await Promise.all([model("street_lamp_02", { loc: [2.6, 2.5] }), model("metal_trash_can", { loc: [2.1, 1.6], rot: 30 })]);
  return info;
}

/** a real interior from a photo (lounge, cafe, cabin...).  Character stands near the origin. */
export async function interior({ hdri = "lythwood_lounge", rot = 0, height = 1.4, sun = 0 } = {}) {
  return photo(hdri, { height, rot, sun, shadow: 0.35 });
}

// ------------------------------------------------------------------ built sets
/** mountain viewpoint: flat terrace, wooden railing on the valley side (+Y), cottages, pines, cobbled path, haze */
export async function hillStation({ hdri = "alps_field", rot = 180, evening = false, seed = 3 } = {}) {
  await _stage.hdri(hdri, { strength: evening ? 0.6 : 1, rot, background: true });
  _stage.sun(evening ? { energy: 1.2, elevation: 8, azimuth: -40, color: [1, 0.7, 0.45], area: 22 } : { area: 22 });
  _stage.autoExposure(0.1);
  await terrain({ amp: 10, flatR: 7, rise: 0, valley: 70, seed, size: 500 });   // the land falls away past the railing
  const rnd = random(seed), jobs = [
    path([[-30, -4], [-12, -3], [0, -2.5], [12, -3], [30, -6]], { width: 2.2 }),
    railing([[-6, 4.5], [-2, 5.2], [2, 5.2], [6, 4.5]]),
  ];
  [[-18, 14], [-15, 27], [17, 25], [21, 11], [-27, 33], [29, 36], [-32, 50]].forEach(([x, y]) => jobs.push(house([x, y], {   // clear of the view
    w: rnd.range(5, 8), d: rnd.range(4.5, 6), rot: rnd.range(-25, 25), floors: rnd.pick([1, 1, 2]),
    wall: rnd.pick(["clay_plaster", "blue_plaster_weathered"]),
    wallTint: rnd.pick([[1, 0.92, 0.8], [0.85, 0.95, 1], [1, 0.85, 0.85], [0.9, 1, 0.88]]),
    roofTint: rnd.pick([[0.75, 0.18, 0.14], [0.2, 0.45, 0.3], [0.25, 0.35, 0.6]]), lit: evening })));
  const pad = [[0, 0, 9], [-12, -3, 3], [12, -3, 3]];
  const view = [[0, 14, 9], [0, 32, 15], [3, 60, 22]];             // keep the view over the railing clear
  jobs.push(
    scatter("fir_sapling", 70, [-90, 90, 8, 160], { seed, height: [7, 13], avoid: [...pad, ...view], minGap: 4 }),
    scatter("pine_sapling_small", 40, [-90, 90, -60, 160], { seed: seed + 1, height: [6, 11], avoid: [...pad, ...view], minGap: 5 }),
    scatter("fir_sapling", 25, [-30, 30, -20, 40], { seed: seed + 2, height: [1.2, 3], avoid: [...pad, ...view], minGap: 2 }),
    scatter("boulder_01", 15, [-40, 40, -25, 40], { seed: seed + 3, scale: [0.4, 1.2], avoid: pad, minGap: 3 }),
    model("painted_wooden_bench", { loc: [3.5, 3.6], rot: 180 }));
  await Promise.all(jobs);
  _stage.haze(evening ? 0.004 : 0.0025);
}

/** forest clearing: dense firs and pines around a flat clearing, ferns, boulders, dappled sun */
export async function forest({ hdri = "forest_slope", rot = 0, seed = 7 } = {}) {
  await _stage.hdri(hdri, { strength: 0.9, rot, background: true });
  _stage.sun({ area: 20 });                                  // measured from the photo
  _stage.autoExposure(0);
  await terrain({ amp: 6, flatR: 6, rise: 10, seed, grass: "forest_ground_04", rock: "cliff_side", texScale: 0.35 });
  const pad = [[0, 0, 7]];
  await Promise.all([
    scatter("fir_sapling", 90, [-70, 70, -70, 90], { seed, height: [8, 16], avoid: pad, minGap: 3.5 }),
    scatter("pine_sapling_small", 50, [-70, 70, -70, 90], { seed: seed + 1, height: [7, 13], avoid: pad, minGap: 4 }),
    scatter("island_tree_02", 12, [-40, 40, -40, 60], { seed: seed + 2, height: [6, 10], avoid: pad, minGap: 6 }),
    scatter("shrub_01", 30, [-20, 20, -20, 25], { seed: seed + 6, height: [0.6, 1.4], avoid: [[0, 0, 3]], minGap: 1.5 }),
    scatter("fern_02", 80, [-20, 20, -20, 25], { seed: seed + 3, avoid: [[0, 0, 3]], minGap: 1.2 }),
    scatter("boulder_01", 12, [-25, 25, -25, 30], { seed: seed + 4, scale: [0.5, 1.5], avoid: pad, minGap: 3 }),
  ]);
  _stage.haze(0.0018, [0.55, 0.62, 0.5]);              // light haze: depth between tree layers
}

/**
 * Night desk room (the Blender example's room): desk, armchair, lamp, books, corkboard, fairy lights, shelves,
 * plant, clock, and a laptop whose screen shows a canvas you draw each frame (screen.ctx, screen.update()).
 * The character sits at (0, ROOM.SEAT_Y, 0.2) facing the camera.
 */
export const ROOM = { DESK_Z: 0.8, WALL_Y: 1.35, SEAT_Y: 0.62, FRONT_Y: -2.0 };
export async function room({ day = false } = {}) {
  const { DESK_Z, WALL_Y, SEAT_Y, FRONT_Y } = ROOM;
  await _stage.hdri("art_studio", { strength: day ? 0.5 : 0.035, background: false });
  const [floorT, wallT] = await Promise.all([PH.texture("wood_floor"), PH.texture("painted_plaster_wall")]);
  const floor = M.triplanar(floorT, { tint: [0.75, 0.6, 0.48], scale: 0.6 }), wall = M.triplanar(wallT, { tint: [0.34, 0.4, 0.52], scale: 0.7 });
  box([6, 6, 0.02], [0, 0, -0.01], floor);
  box([6, 0.05, 3.2], [0, WALL_Y + 0.025, 1.6], wall); box([0.05, 6, 3.2], [-1.725, 0, 1.6], wall); box([6, 0.05, 3.2], [0, FRONT_Y - 0.025, 1.6], wall);
  const jobs = [
    model("wooden_bookshelf_worn", { loc: [0.9, FRONT_Y + 0.3], rot: 180 }), model("potted_plant_02", { loc: [-1.3, FRONT_Y + 0.4], rot: 10 }),
    model("wooden_table_02", { loc: [0, 0] }), model("modern_arm_chair_01", { loc: [0, SEAT_Y + 0.08], scale: 0.95 }),
    model("desk_lamp_arm_01", { loc: [0.47, 0.18, DESK_Z], rot: 210 }), model("book_encyclopedia_set_01", { loc: [0.5, -0.12, DESK_Z], rot: 90, height: 0.24 }),
    model("standing_picture_frame_01", { loc: [-0.3, -0.18, DESK_Z], rot: 160 }), model("potted_plant_02", { loc: [1.0, 0.9], rot: 40 }),
    model("wooden_bookshelf_worn", { loc: [-1.2, WALL_Y - 0.32] }), model("wall_clock", { loc: [-0.55, WALL_Y, 1.75], onGround: false }),
    model("stationery_supplies", { loc: [0.36, -0.22, DESK_Z], rot: 15 }),
    model("office_notepads", { loc: [0.32, -0.05, DESK_Z], rot: -10, keep: ["note_stack", "note_sheet"] }),
  ];
  await Promise.all(jobs);
  corkboard(0.25, WALL_Y, 1.55); fairyLights(-1, 1, 2.05, 0.22, WALL_Y - 0.015);
  // front wall (seen in the over-the-shoulder shots): a night-city window
  const winTex = await new THREE.TextureLoader().loadAsync(new URL("../assets/window_night.png", import.meta.url).href);
  winTex.colorSpace = THREE.SRGBColorSpace;
  const win = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 0.9),
    new THREE.MeshStandardMaterial({ color: 0x000000, emissive: 0xffffff, emissiveMap: winTex, emissiveIntensity: day ? 3 : 1 }));
  win.rotation.order = "ZYX"; win.rotation.set(Math.PI / 2, 0, Math.PI); win.position.set(-0.45, FRONT_Y + 0.01, 1.45); _stage.scene.add(win);
  const frm = M.flat([0.85, 0.84, 0.8], 0.4);
  for (const [sx, sz, px, pz] of [[1.28, 0.05, 0, 0.47], [1.28, 0.05, 0, -0.47], [0.05, 0.98, 0.62, 0], [0.05, 0.98, -0.62, 0], [0.035, 0.9, 0, 0]])
    box([sx, 0.05, sz], [-0.45 + px, FRONT_Y + 0.03, 1.45 + pz], frm);
  const screen = laptop([0, 0.1, DESK_Z], 180);
  const lamp = _stage.light("spot", { loc: [0.38, 0.12, DESK_Z + 0.55], energy: 35, color: [1, 0.7, 0.42], spot: 110, target: [0, SEAT_Y, 1.05], shadow: true });
  _stage.light("area", { loc: [0, 0.16, DESK_Z + 0.14], energy: 6, color: [1, 0.97, 0.9], size: 0.28, target: [0, SEAT_Y, 1.2] });
  _stage.light("area", { loc: [0.7, WALL_Y - 0.15, 1.6], energy: 25, color: [0.45, 0.55, 1], size: 0.8, target: [0, SEAT_Y, 1.1] });
  _stage.light("area", { loc: [0.3, -1.8, 1.4], energy: 18, color: [1, 0.85, 0.7], size: 1.5, target: [0, SEAT_Y, 1] });
  if (day) _stage.light("area", { loc: [-1.6, -0.5, 1.6], energy: 160, color: [1, 0.97, 0.92], size: 1.6, target: [0, SEAT_Y, 1] });
  // lamp.userData.watts = its energy in watts; set lamp.intensity = watts / (4 pi) to animate it (e.g. a flicker)
  lamp.userData.watts = 35;
  return { screen, lamp };
}

/** modern aluminium laptop; returns {mesh, canvas, ctx, update()} - draw your UI on ctx, then call update() */
export function laptop(loc, rot = 0, { W = 0.32, D = 0.22, H = 0.014, LIDH = 0.205, tilt = 15 } = {}) {
  const root = new THREE.Group(); root.position.set(...loc); root.rotation.z = rot * DEG; _stage.scene.add(root);
  const alu = M.flat([0.62, 0.63, 0.65], 0.3, { metal: 1 }), keys = M.flat([0.025, 0.025, 0.028], 0.55), bez = M.flat([0.01, 0.01, 0.012], 0.15);
  const o = { parent: root };
  box([W, D, H], [0, 0, H / 2], alu, o);
  const kw = 0.0175, kp = 0.0205;
  for (let r = 0; r < 5; r++) for (let c = 0; c < 13; c++) box([kw, kw, 0.003], [-6 * kp + c * kp, 0.07 - r * kp, H + 0.0012], keys, o);
  box([kp * 6 - 0.003, kw, 0.003], [0, 0.07 - 5 * kp, H + 0.0012], keys, o);
  box([0.115, 0.07, 0.0008], [0, -0.068, H + 0.0002], M.flat([0.5, 0.51, 0.53], 0.35), o);
  const hinge = new THREE.Group(); hinge.position.set(0, D / 2 - 0.004, H); hinge.rotation.x = -tilt * DEG; root.add(hinge);
  box([W, 0.006, LIDH], [0, 0.003, LIDH / 2], alu, { parent: hinge });
  box([W - 0.008, 0.0012, LIDH - 0.008], [0, -0.0003, LIDH / 2], bez, { parent: hinge });
  const canvas = document.createElement("canvas"); canvas.width = 1440; canvas.height = 900;
  const ctx = canvas.getContext("2d"); ctx.fillStyle = "#ececea"; ctx.fillRect(0, 0, 1440, 900);
  const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const sm = new THREE.MeshPhysicalMaterial({ color: 0x000000, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 0.85, roughness: 0.08, clearcoat: 0.6, clearcoatRoughness: 0.03 });
  const sw = 0.29, sh = 0.29 * 900 / 1440;
  const scr = new THREE.Mesh(new THREE.PlaneGeometry(sw, sh), sm); scr.rotation.x = Math.PI / 2;    // faces the user (-Y)
  scr.position.set(0, -0.0011, LIDH / 2 + 0.004); hinge.add(scr);
  return { mesh: scr, canvas, ctx, update: () => { tex.needsUpdate = true; } };
}

function corkboard(x, y, z, w = 0.7, h = 0.48) {
  box([w + 0.04, 0.02, h + 0.04], [x, y - 0.012, z], M.flat([0.12, 0.07, 0.04], 0.5));
  box([w, 0.008, h], [x, y - 0.024, z], M.flat([0.42, 0.26, 0.14], 0.9, { bump: 0.6, bumpScale: 180 }));
  const rnd = random(4), cols = [[1, 0.85, 0.3], [1, 0.5, 0.6], [0.5, 0.85, 1], [0.6, 0.95, 0.5], [1, 0.65, 0.3]];
  for (let i = 0; i < 9; i++) {
    const px = x - w / 2 + 0.08 + (i % 3) * (w - 0.16) / 2 + rnd.range(-0.04, 0.04), pz = z + h / 2 - 0.1 - Math.floor(i / 3) * (h - 0.2) / 2 + rnd.range(-0.03, 0.03);
    box([0.1, 0.002, 0.1], [px, y - 0.03, pz], M.flat(cols[i % 5], 0.8), { rot: [0, rnd.range(-8, 8), 0] });
    const pin = new THREE.Mesh(new THREE.SphereGeometry(0.006, 10, 6), M.flat([0.8, 0.08, 0.08], 0.25)); pin.position.set(px, y - 0.033, pz + 0.04); _stage.scene.add(pin);
  }
}

function fairyLights(x0, x1, zTop, sag, y, n = 26) {
  const cols = [[1, 0.55, 0.2], [1, 0.25, 0.35], [0.35, 0.8, 1], [0.5, 1, 0.45], [1, 0.85, 0.35]], mats = cols.map((c) => M.glow(c, 30));
  const pts = [];
  for (let i = 0; i < n; i++) {
    const u = i / (n - 1), x = x0 + (x1 - x0) * u, z = zTop - sag * 4 * u * (1 - u); pts.push(new THREE.Vector3(x, y, z));
    const b = new THREE.Mesh(new THREE.SphereGeometry(0.009, 12, 8), mats[i % 5]); b.scale.z = 1.5; b.position.set(x, y - 0.004, z - 0.012); _stage.scene.add(b);
  }
  const wire = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 60, 0.0012, 5), M.flat([0.02, 0.02, 0.02], 0.4)); _stage.scene.add(wire);
  for (let k = 0; k < 3; k++) {
    const u = (k + 0.5) / 3;
    _stage.light("point", { loc: [x0 + (x1 - x0) * u, y - 0.06, zTop - sag * 4 * u * (1 - u) - 0.02], energy: 1.2, color: cols[k * 2 % 5] });
  }
}

const api = { use, box, model, scatter, groundHeight, terrain, resetTerrain, house, railing, path, photo, park, stadium, street, interior,
  hillStation, forest, room, laptop, ROOM };
export default api;
