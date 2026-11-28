// Materials: physically based (MeshPhysicalMaterial) with small shader patches for what Blender's node trees did:
// tri-planar texture mapping in object space, skin blush and pores, the eye's iris, terrain slope blending.
import * as THREE from "three";

const rgb = (c) => (c instanceof THREE.Color ? c : new THREE.Color().setRGB(c[0], c[1], c[2]));   // linear values, like Blender

const NOISE_GLSL = /* glsl */`
float cr_hash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float cr_vnoise(vec3 x) {
  vec3 i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(cr_hash(i), cr_hash(i + vec3(1,0,0)), f.x), mix(cr_hash(i + vec3(0,1,0)), cr_hash(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(cr_hash(i + vec3(0,0,1)), cr_hash(i + vec3(1,0,1)), f.x), mix(cr_hash(i + vec3(0,1,1)), cr_hash(i + vec3(1,1,1)), f.x), f.y), f.z);
}
float cr_fbm(vec3 x) { float a = 0.5, s = 0.0; for (int i = 0; i < 4; i++) { s += a * cr_vnoise(x); x *= 2.03; a *= 0.5; } return s; }
// bump from a height value using screen-space derivatives (same maths as three's bump map)
vec3 cr_bump(vec3 n, float h, float strength) {
  vec3 dpdx = dFdx(-vViewPosition), dpdy = dFdy(-vViewPosition);
  float dhx = dFdx(h) * strength, dhy = dFdy(h) * strength;
  vec3 r1 = cross(dpdy, n), r2 = cross(n, dpdx);
  float det = dot(dpdx, r1);
  vec3 g = sign(det) * (dhx * r1 + dhy * r2);
  return normalize(abs(det) * n - g);
}
`;

const DECL = "varying vec3 vObjPos;\nvarying vec3 vObjNrm;\nvarying vec3 vO2V0;\nvarying vec3 vO2V1;\nvarying vec3 vO2V2;\n";

/**
 * Patch a material's shader.  parts (all optional GLSL):
 *   pars   declarations/functions for the fragment shader (uniforms from `uniforms`)
 *   color  runs after the base colour is set; may change diffuseColor using vObjPos / vObjNrm (object space)
 *   rough  replaces roughness: must set `float roughnessFactor`
 *   normal runs after normal maps; may change `normal` (view space).  objToView(n) turns an object-space normal to view space.
 */
export function patch(mat, parts, uniforms = {}) {
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, uniforms);
    sh.vertexShader = DECL + sh.vertexShader.replace("#include <skinning_vertex>",
      "#include <skinning_vertex>\n vObjPos = transformed; vObjNrm = objectNormal;\n" +
      " vO2V0 = normalMatrix * vec3(1.0, 0.0, 0.0); vO2V1 = normalMatrix * vec3(0.0, 1.0, 0.0); vO2V2 = normalMatrix * vec3(0.0, 0.0, 1.0);");
    // after <common>: vViewPosition (used by cr_bump) is already declared there in every lit material
    let f = sh.fragmentShader.replace("#include <common>", "#include <common>\n" + DECL + NOISE_GLSL +
      "\nvec3 objToView(vec3 n) { return normalize(mat3(vO2V0, vO2V1, vO2V2) * n); }\n" + (parts.pars || "") + "\n");
    if (parts.color) f = f.replace("#include <map_fragment>", "#include <map_fragment>\n{\n" + parts.color + "\n}\n");
    if (parts.rough) f = f.replace("#include <roughnessmap_fragment>", parts.rough);
    if (parts.normal) f = f.replace("#include <normal_fragment_maps>", "#include <normal_fragment_maps>\n{\n" + parts.normal + "\n}\n");
    sh.fragmentShader = f;
  };
  mat.customProgramCacheKey = () => (parts.key || "") + JSON.stringify(Object.keys(uniforms));
  return mat;
}

/** plain physical material: col (linear rgb), rough, and optional {metal, coat, coatRough, sheen, sheenColor, bump, bumpScale} */
export function flat(col, rough = 0.5, o = {}) {
  const m = new THREE.MeshPhysicalMaterial({
    color: rgb(col), roughness: rough, metalness: o.metal || 0,
    clearcoat: o.coat || 0, clearcoatRoughness: o.coatRough ?? 0.05,
    sheen: o.sheen || 0, sheenColor: rgb(o.sheenColor || [1, 1, 1]), sheenRoughness: o.sheenRough ?? 0.5,
    side: o.side || THREE.FrontSide,
  });
  if (o.bump) {
    patch(m, { key: "bump" + o.bumpScale, normal: `normal = cr_bump(normal, cr_fbm(vObjPos * ${(o.bumpScale || 400).toFixed(1)}), ${(o.bump * 0.002).toFixed(5)});` });
  }
  if (o.polygonOffset) { m.polygonOffset = true; m.polygonOffsetFactor = -1; m.polygonOffsetUnits = o.polygonOffset; }
  return m;
}

/** emissive surface (bulbs, screens, lit windows); strength like Blender's emission strength */
export function glow(col, strength = 1) {
  return new THREE.MeshStandardMaterial({ color: 0x000000, emissive: rgb(col), emissiveIntensity: strength, roughness: 1 });
}

/**
 * PBR texture set mapped tri-planar from object coordinates (metres): no UVs needed, like Blender's box mapping.
 * tex = {diff, rough, nor} from polyhaven.texture(); scale = texture repeats per metre; tint multiplies the colour.
 */
export function triplanar(tex, { tint = [1, 1, 1], scale = 1, roughMul = 1, sharp = 4, side = THREE.FrontSide, spec = 0.5 } = {}) {
  const m = new THREE.MeshPhysicalMaterial({ color: rgb(tint), roughness: 1, side, specularIntensity: spec });   // fabric, plaster, stone: duller than plastic
  const u = { tpDiff: { value: tex.diff }, tpRough: { value: tex.rough }, tpNor: { value: tex.nor }, tpScale: { value: scale },
    tpRoughMul: { value: roughMul } };
  return patch(m, {
    key: "triplanar" + sharp,
    pars: /* glsl */`
uniform sampler2D tpDiff, tpRough, tpNor; uniform float tpScale, tpRoughMul;
vec3 tpW() { vec3 w = pow(abs(normalize(vObjNrm)), vec3(${sharp.toFixed(1)})); return w / (w.x + w.y + w.z); }
vec4 tpSample(sampler2D t) { vec3 p = vObjPos * tpScale; vec3 w = tpW();
  return texture2D(t, p.zy) * w.x + texture2D(t, p.xz) * w.y + texture2D(t, p.xy) * w.z; }`,
    color: "diffuseColor.rgb *= tpSample(tpDiff).rgb;",
    rough: "float roughnessFactor = clamp(tpSample(tpRough).g * tpRoughMul, 0.03, 1.0);",
    normal: /* glsl */`
vec3 N = normalize(vObjNrm), p = vObjPos * tpScale, w = tpW(), s = sign(N);
vec3 tx = texture2D(tpNor, p.zy).xyz * 2.0 - 1.0, ty = texture2D(tpNor, p.xz).xyz * 2.0 - 1.0, tz = texture2D(tpNor, p.xy).xyz * 2.0 - 1.0;
tx.x *= s.x; ty.x *= s.y; tz.x *= -s.z;
tx = vec3(tx.xy + N.zy, abs(tx.z) * N.x); ty = vec3(ty.xy + N.xz, abs(ty.z) * N.y); tz = vec3(tz.xy + N.xy, abs(tz.z) * N.z);
vec3 nObj = normalize(tx.zyx * w.x + ty.xzy * w.y + tz.xyz * w.z);
normal = objToView(nObj) * faceDirection;`,
  }, u);
}

export const SKIN = [0.86, 0.62, 0.48];

/** skin: warm sheen for the subsurface glow, fine pore bump, rosy cheeks (blush=true for the head only) */
export function skin(col = SKIN, { blush = false, headR = 0.15 } = {}) {
  const m = new THREE.MeshPhysicalMaterial({
    color: rgb(col), roughness: 0.42, sheen: 0.6, sheenRoughness: 0.45, sheenColor: new THREE.Color().setRGB(0.9, 0.32, 0.2),
    clearcoat: 0.08, clearcoatRoughness: 0.35,
  });
  const a = 36 * Math.PI / 180, d = -14 * Math.PI / 180;
  const cheek = new THREE.Vector3(headR * Math.sin(a) * Math.cos(d), -headR * Math.cos(a) * Math.cos(d), headR * Math.sin(d));
  return patch(m, {
    key: "skin" + blush,
    pars: "uniform vec3 cheekPt;",
    color: blush ? `float dd = distance(vec3(abs(vObjPos.x), vObjPos.yz), cheekPt);
      diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.93, 0.45, 0.42), clamp(mix(0.45, 0.0, (dd - 0.01) / 0.045), 0.0, 0.45));` : "",
    rough: "float roughnessFactor = mix(0.36, 0.5, cr_vnoise(vObjPos * 900.0));",
    normal: "normal = cr_bump(normal, cr_fbm(vObjPos * 700.0), 0.00012);",
  }, { cheekPt: { value: cheek } });
}

/** eyeball: sclera, limbal ring, brown iris with radial fibres, pupil, under a wet clear coat.  Front is -Y. */
export function eye(radius = 0.024, iris = [0.28, 0.15, 0.06]) {
  const m = new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: 0.25, clearcoat: 1, clearcoatRoughness: 0.02 });
  const I = iris.map((c) => c.toFixed(3)).join(", ");
  return patch(m, {
    key: "eye" + I,
    pars: `uniform float eyeR;
vec3 cr_ramp(float r) {
  const int N = 9; float P[9] = float[9](0.0, 0.165, 0.19, 0.33, 0.40, 0.43, 0.47, 0.85, 1.0);
  vec3 C[9] = vec3[9](vec3(0.004, 0.003, 0.003), vec3(0.004, 0.003, 0.003), vec3(${I}) * 0.36, vec3(${I}),
    vec3(${I}) * 0.57, vec3(0.03, 0.02, 0.015), vec3(0.92, 0.89, 0.86), vec3(0.90, 0.84, 0.82), vec3(0.85, 0.7, 0.68));
  for (int i = 0; i < N - 1; i++) if (r <= P[i + 1]) return mix(C[i], C[i + 1], smoothstep(0.0, 1.0, (r - P[i]) / (P[i + 1] - P[i])));
  return C[N - 1];
}`,
    color: `float r = length(vObjPos.xz) / eyeR; if (vObjPos.y > 0.0) r = max(r, 1.0);
      float fib = mix(0.55, 1.5, cr_vnoise(vec3(atan(vObjPos.z, vObjPos.x) * 30.0, r * 6.0, 0.0)));
      float band = smoothstep(0.44, 0.47, r);
      diffuseColor.rgb = cr_ramp(r) * mix(fib, 1.0, band);`,
  }, { eyeR: { value: radius } });
}

/** hair: dark, slightly glossy, with fine strand-direction grooves */
export function hair(col = [0.045, 0.024, 0.014]) {
  const m = new THREE.MeshPhysicalMaterial({ color: rgb(col), roughness: 0.38, clearcoat: 0.25, clearcoatRoughness: 0.3,
    sheen: 0.5, sheenColor: rgb(col.map((c) => c * 6)), sheenRoughness: 0.3, side: THREE.DoubleSide });
  return patch(m, { key: "hair", normal: "normal = cr_bump(normal, sin(vObjPos.z * 1000.0 + cr_vnoise(vObjPos * 200.0) * 6.0), 0.00015);" });
}

/** terrain: two PBR sets in planar XY projection, grass on gentle slopes, rock on steep ones */
export function terrain(grass, rock, { scale = 0.25, grassTint = [0.9, 1.0, 0.85] } = {}) {
  // low specular: soil and grass hide most sky reflection in their own micro-shadows (else grazing views go grey)
  const m = new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: 1, specularIntensity: 0.15 });
  const u = { gD: { value: grass.diff }, gR: { value: grass.rough }, gN: { value: grass.nor },
    rD: { value: rock.diff }, rR: { value: rock.rough }, rN: { value: rock.nor }, tS: { value: scale }, gT: { value: rgb(grassTint) } };
  return patch(m, {
    key: "terrain",
    pars: `uniform sampler2D gD, gR, gN, rD, rR, rN; uniform float tS; uniform vec3 gT;
      float slopeK() { return 1.0 - smoothstep(0.78, 0.93, normalize(vObjNrm).z); }   // 0 flat (grass) .. 1 steep (rock); smoothstep needs edge0 < edge1
      // two scales of the same texture, offset, hide tiling over large areas
      vec4 tx2(sampler2D t, vec2 uv) { return mix(texture2D(t, uv), texture2D(t, uv * 0.27 + 0.31), 0.35); }`,
    color: "vec2 uv = vObjPos.xy * tS; diffuseColor.rgb *= mix(tx2(gD, uv).rgb * gT, tx2(rD, uv).rgb, slopeK());",
    rough: "vec2 uvr = vObjPos.xy * tS; float roughnessFactor = mix(tx2(gR, uvr).g, tx2(rR, uvr).g, slopeK());",
    normal: `vec2 uvn = vObjPos.xy * tS; vec3 tn = mix(tx2(gN, uvn).xyz, tx2(rN, uvn).xyz, slopeK()) * 2.0 - 1.0;
      vec3 N = normalize(vObjNrm); vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), N)); vec3 B = cross(N, T);
      normal = objToView(normalize(T * tn.x + B * tn.y + N * tn.z));`,
  }, u);
}
