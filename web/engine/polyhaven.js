// Poly Haven (polyhaven.com, CC0) streamed straight from its CDN: HDRIs, PBR textures and glTF models.
// No download step and no account, so this works the same on a phone, a laptop or a cloud agent.
import * as THREE from "three";
import { HDRLoader } from "three/addons/loaders/HDRLoader.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const API = "https://api.polyhaven.com/files/";
const cache = new Map();
const once = (key, make) => { if (!cache.has(key)) cache.set(key, make()); return cache.get(key); };
export const stats = { bytes: 0, loading: 0, done: 0, onChange: null };
const bump = (d) => { stats.loading += d; if (d < 0) stats.done++; stats.onChange && stats.onChange(stats); };

async function files(id) {
  return once("files:" + id, async () => {
    const r = await fetch(API + encodeURIComponent(id));
    if (!r.ok) throw new Error(`Poly Haven asset "${id}" not found (search ids at polyhaven.com)`);
    return r.json();
  });
}
const pickRes = (byRes, want) => {
  const order = ["1k", "2k", "4k", "8k"];
  const have = order.filter((r) => byRes[r]);
  return have.includes(want) ? want : have.reduce((best, r) => (order.indexOf(r) <= order.indexOf(want) ? r : best), have[0]);
};

/** HDRI as an equirectangular float texture (sky, lighting and reflections).  res: 1k | 2k | 4k */
export function hdri(id, res = "2k") {
  return once(`hdri:${id}:${res}`, async () => {
    const f = await files(id); const r = pickRes(f.hdri, res); const url = f.hdri[r].hdr.url;
    bump(1);
    try {
      const tex = await new HDRLoader().loadAsync(url);
      tex.mapping = THREE.EquirectangularReflectionMapping;
      tex.userData.url = url;
      return tex;
    } finally { bump(-1); }
  });
}

/** PBR texture set {diff, rough, nor} (colour is sRGB, data maps linear); repeats in both directions */
export function texture(id, res = "1k") {
  return once(`tex:${id}:${res}`, async () => {
    const f = await files(id);
    const get = async (keys, srgb) => {
      const k = keys.find((x) => f[x]);
      if (!k) return null;
      const r = pickRes(f[k], res); const url = f[k][r].jpg?.url || f[k][r].png?.url;
      bump(1);
      try {
        const t = await new THREE.TextureLoader().loadAsync(url);
        t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8;
        t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
        return t;
      } finally { bump(-1); }
    };
    const [diff, rough, nor] = await Promise.all([get(["Diffuse", "diff", "Color"], true), get(["Rough", "rough", "arm"], false),
      get(["nor_gl", "Normal", "nor"], false)]);
    const flatTex = (c) => { const t = new THREE.DataTexture(new Uint8Array(c), 1, 1); t.needsUpdate = true; return t; };
    return { diff: diff || flatTex([255, 255, 255, 255]), rough: rough || flatTex([200, 200, 200, 255]), nor: nor || flatTex([128, 128, 255, 255]) };
  });
}

/**
 * glTF model.  Returns a fresh clone each call (geometry and textures shared).  Converted to Z-up so it stands on
 * the XY ground like in Blender.  Check sizes before using a model on phones: some trees are 100 MB or more.
 */
export async function model(id, res = "1k") {
  const src = await once(`model:${id}:${res}`, async () => {
    const f = await files(id);
    if (!f.gltf) throw new Error(`Poly Haven model "${id}" has no glTF version`);
    const r = pickRes(f.gltf, res); const g = f.gltf[r].gltf;
    const map = {};
    for (const [rel, v] of Object.entries(g.include || {})) map[rel] = v.url;
    const mgr = new THREE.LoadingManager();
    mgr.setURLModifier((u) => { const key = Object.keys(map).find((k) => u.endsWith(k)); return key ? map[key] : u; });
    bump(1);
    try {
      const gl = await new GLTFLoader(mgr).loadAsync(g.url);
      const root = new THREE.Group(); root.name = id;
      gl.scene.rotation.x = Math.PI / 2;            // glTF is Y-up; our world is Z-up
      root.add(gl.scene);
      root.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
      return root;
    } finally { bump(-1); }
  });
  return src.clone(true);
}

/** download size in MB of a model at a resolution (glTF + its textures), to keep phones safe */
export async function modelSizeMB(id, res = "1k") {
  const f = await files(id); const g = f.gltf[pickRes(f.gltf, res)].gltf;
  return (g.size + Object.values(g.include || {}).reduce((s, v) => s + v.size, 0)) / 1e6;
}

/** search ids: type = "hdris" | "models" | "textures"; matches names, tags and categories */
export async function search(type, words) {
  const all = await once("list:" + type, () => fetch("https://api.polyhaven.com/assets?type=" + type).then((r) => r.json()));
  const w = words.toLowerCase().split(/\s+/);
  return Object.entries(all).filter(([k, v]) => w.every((x) => (k + " " + (v.tags || []).join(" ") + " " + (v.categories || []).join(" ")).toLowerCase().includes(x)))
    .map(([k]) => k);
}
