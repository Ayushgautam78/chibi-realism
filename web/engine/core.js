// Shared math, seeded randomness, noise and keyframe tracks.
// Coordinates match the Blender library: Z is up, characters face -Y, angles are in degrees.

export const DEG = Math.PI / 180;
export const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
export const lerp = (a, b, u) => a + (b - a) * u;
export const smoothstep = (a, b, x) => { const u = clamp((x - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); };

/** seeded random in [0, 1): rnd(); rnd.range(a, b); rnd.pick(list) */
export function random(seed = 1) {
  let s = (seed * 2654435761) >>> 0 || 1;
  const rnd = () => {
    s = (s + 0x6D2B79F5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  rnd.range = (a, b) => a + (b - a) * rnd();
  rnd.pick = (list) => list[Math.floor(rnd() * list.length)];
  return rnd;
}

// Improved Perlin noise in 3D, output roughly in [-1, 1] (like Blender's noise.noise).
const P = new Uint8Array(512);
{
  const r = random(1337), p = [...Array(256).keys()];
  for (let i = 255; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [p[i], p[j]] = [p[j], p[i]]; }
  for (let i = 0; i < 512; i++) P[i] = p[i & 255];
}
const fade = (t) => t * t * t * (t * (t * 6 - 15) + 10);
const grad = (h, x, y, z) => {
  const u = h < 8 ? x : y, v = h < 4 ? y : (h === 12 || h === 14 ? x : z);
  return ((h & 1) ? -u : u) + ((h & 2) ? -v : v);
};
export function noise3(x, y, z) {
  const X = Math.floor(x) & 255, Y = Math.floor(y) & 255, Z = Math.floor(z) & 255;
  x -= Math.floor(x); y -= Math.floor(y); z -= Math.floor(z);
  const u = fade(x), v = fade(y), w = fade(z);
  const A = P[X] + Y, AA = P[A] + Z, AB = P[A + 1] + Z, B = P[X + 1] + Y, BA = P[B] + Z, BB = P[B + 1] + Z;
  return lerp(
    lerp(lerp(grad(P[AA] & 15, x, y, z), grad(P[BA] & 15, x - 1, y, z), u),
      lerp(grad(P[AB] & 15, x, y - 1, z), grad(P[BB] & 15, x - 1, y - 1, z), u), v),
    lerp(lerp(grad(P[AA + 1] & 15, x, y, z - 1), grad(P[BA + 1] & 15, x - 1, y, z - 1), u),
      lerp(grad(P[AB + 1] & 15, x, y - 1, z - 1), grad(P[BB + 1] & 15, x - 1, y - 1, z - 1), u), v), w);
}

/** trapezoid velocity profile: accelerate over the first fraction a, cruise, decelerate over the last a */
export function easeTrap(u, a) {
  a = Math.min(a, 0.5); const c = 1 / (1 - a);
  if (u < a) return c * u * u / (2 * a);
  if (u > 1 - a) return 1 - c * (1 - u) ** 2 / (2 * a);
  return c * (u - a / 2);
}

/**
 * One animated number.  Keys interpolate like Blender's auto-clamped Bezier keys (smooth, no overshoot at
 * extremes, flat at the first and last key).  A key marked `hold` keeps its value until the next key (camera cuts).
 */
export class Track {
  constructor(rest = 0) { this.rest = rest; this.keys = []; this._dirty = false; }
  key(t, v, hold = false) {
    const i = this.keys.findIndex((k) => Math.abs(k.t - t) < 1e-6);
    if (i >= 0) this.keys[i] = { t, v, hold }; else this.keys.push({ t, v, hold });
    this._dirty = true;
  }
  _prep() {
    const K = this.keys.sort((a, b) => a.t - b.t);
    for (let i = 0; i < K.length; i++) {
      const p = K[i - 1], n = K[i + 1], k = K[i];
      if (!p || !n) { k.m = 0; continue; }
      const extreme = (k.v - p.v) * (n.v - k.v) <= 0;
      k.m = extreme ? 0 : (n.v - p.v) / (n.t - p.t);
      // clamp so the curve stays between neighbours (Blender's auto-clamped handles)
      const lim = 3 * Math.min(Math.abs((k.v - p.v) / (k.t - p.t)), Math.abs((n.v - k.v) / (n.t - k.t)));
      if (Math.abs(k.m) > lim) k.m = Math.sign(k.m) * lim;
    }
    this._dirty = false;
  }
  value(t) {
    const K = this.keys;
    if (!K.length) return this.rest;
    if (this._dirty) this._prep();
    if (t <= K[0].t) return K[0].v;
    const last = K[K.length - 1];
    if (t >= last.t) return last.v;
    let lo = 0, hi = K.length - 1;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (K[mid].t <= t) lo = mid; else hi = mid; }
    const a = K[lo], b = K[hi];
    if (a.hold) return a.v;
    const h = b.t - a.t, u = (t - a.t) / h, u2 = u * u, u3 = u2 * u;
    return (2 * u3 - 3 * u2 + 1) * a.v + (u3 - 2 * u2 + u) * h * a.m + (-2 * u3 + 3 * u2) * b.v + (u3 - u2) * h * b.m;
  }
}

/** quick self-check of the track maths (runs once at import, costs microseconds) */
{
  const tr = new Track(); tr.key(0, 0); tr.key(1, 10); tr.key(2, 10, true); tr.key(3, 0);
  console.assert(tr.value(-1) === 0 && tr.value(0.5) > 0 && tr.value(0.5) < 10 && tr.value(2.5) === 10 && tr.value(9) === 0,
    "Track interpolation self-check failed");
}
