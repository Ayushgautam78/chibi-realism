// The stage: renderer, world (HDRI sky, sun, lights, haze), actors, cameras and film-quality rendering.
// Final frames average many sub-frames with a jittered lens, shutter and sun: real depth of field, motion blur,
// soft sun shadows and clean anti-aliasing, the same idea as EEVEE's sampling.
import * as THREE from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { GTAOPass } from "three/addons/postprocessing/GTAOPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { GroundedSkybox } from "three/addons/objects/GroundedSkybox.js";
import { RectAreaLightUniformsLib } from "three/addons/lights/RectAreaLightUniformsLib.js";
import { DEG, Track, clamp } from "./core.js";
import * as PH from "./polyhaven.js";
import * as C from "./character.js";

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);        // Z up, like Blender
RectAreaLightUniformsLib.init();

/** render quality presets.  samples = sub-frames averaged per frame */
export const QUALITY = {
  preview: { samples: 1, ao: false, shadow: 2048, dof: false, blur: false, hdri: "1k" },
  draft: { samples: 4, ao: true, shadow: 2048, dof: true, blur: true, hdri: "2k" },
  final: { samples: 16, ao: true, shadow: 4096, dof: true, blur: true, hdri: "4k" },
  mobile: { samples: 6, ao: false, shadow: 2048, dof: true, blur: true, hdri: "2k" },
};

const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };

export class Stage {
  constructor({ width = 1280, height = 720, fps = 24, quality = "preview", exposure = 0 } = {}) {
    this.width = width; this.height = height; this.fps = fps;
    this.q = { ...QUALITY[quality] }; this.qualityName = quality;
    const r = this.renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance" });
    r.setPixelRatio(1); r.setSize(width, height, false);
    r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
    r.toneMapping = THREE.NoToneMapping;
    this.scene = new THREE.Scene();
    this.scene.environmentRotation.set(Math.PI / 2, 0, 0);          // HDRIs are Y-up; our world is Z-up
    this.scene.backgroundRotation.set(Math.PI / 2, 0, 0);
    this.camera = new THREE.PerspectiveCamera(40, width / height, 0.05, 4000);
    this.actors = []; this.updaters = []; this.lights = []; this.captions = []; this.exposure = exposure;
    this.cam = { x: new Track(0), y: new Track(-6), z: new Track(1.2), lx: new Track(0), ly: new Track(0), lz: new Track(1), lens: new Track(40), fstop: new Track(5.6) };
    this._camPrepped = false;
    this._buildPipeline();
    this.canvas = document.createElement("canvas"); this.canvas.width = width; this.canvas.height = height;   // output (with captions)
    this.ctx = this.canvas.getContext("2d");
  }

  // ---------------------------------------------------------------- pipeline
  _buildPipeline() {
    const { width: w, height: h, renderer: r } = this;
    const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType });
    this.composer = new EffectComposer(r, rt); this.composer.renderToScreen = false;
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.gtao = new GTAOPass(this.scene, this.camera, w, h);
    this.gtao.updateGtaoMaterial({ radius: 0.35, distanceExponent: 1.5, thickness: 1.5, scale: 1.0, samples: 16 });
    this.gtao.blendIntensity = 0.85;
    this.composer.addPass(this.gtao);
    this.bloom = new UnrealBloomPass(new THREE.Vector2(w, h), 0.12, 0.5, 1.6);
    this.composer.addPass(this.bloom);
    this.accum = new THREE.WebGLRenderTarget(w, h, { type: THREE.FloatType });
    const quad = (mat) => { const s = new THREE.Scene(); s.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat)); return s; };
    const vs = "varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }";
    this.addMat = new THREE.ShaderMaterial({ uniforms: { t: { value: null }, w: { value: 1 } }, vertexShader: vs,
      fragmentShader: "uniform sampler2D t; uniform float w; varying vec2 vUv; void main() { gl_FragColor = vec4(texture2D(t, vUv).rgb * w, 1.0); }",
      blending: THREE.AdditiveBlending, depthTest: false, depthWrite: false, toneMapped: false });
    this.finalMat = new THREE.ShaderMaterial({
      uniforms: { t: { value: this.accum.texture }, toneMappingExposure: { value: 1 }, sat: { value: 1.12 }, contrast: { value: 0.18 },
        vignette: { value: 0.18 }, seed: { value: 0 } },
      vertexShader: vs, toneMapped: false, depthTest: false, depthWrite: false,
      fragmentShader: /* glsl */`
        #include <tonemapping_pars_fragment>
        uniform sampler2D t; uniform float sat, contrast, vignette, seed; varying vec2 vUv;
        float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + seed) * 43758.5453); }
        void main() {
          vec3 c = AgXToneMapping(texture2D(t, vUv).rgb);          // filmic, like Blender's AgX
          c = sRGBTransferOETF(vec4(c, 1.0)).rgb;
          float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
          c = mix(vec3(l), c, sat);                                  // "punchy" look
          c = clamp(c, 0.0, 1.0); c = mix(c, c * c * (3.0 - 2.0 * c), contrast);
          vec2 d = vUv - 0.5; c *= 1.0 - vignette * dot(d, d) * 1.6;
          c += (hash(gl_FragCoord.xy) - 0.5) / 255.0;               // dither: no banding in skies
          gl_FragColor = vec4(c, 1.0);
        }`,
    });
    this.addScene = quad(this.addMat); this.finalScene = quad(this.finalMat);
    this.quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  }

  setQuality(name) { this.q = { ...QUALITY[name] }; this.qualityName = name; for (const l of this.lights) this._shadowSize(l); }
  _shadowSize(l) { if (l.shadow && l.castShadow) { l.shadow.mapSize.set(this.q.shadow, this.q.shadow); l.shadow.map?.dispose(); l.shadow.map = null; } }

  // ---------------------------------------------------------------- world
  /**
   * HDRI sky and light from Poly Haven.  strength scales its light.  rot (deg) turns it around the vertical.
   * background: true shows the sky photo far away; "ground" projects the photo onto the ground too, so the
   * character stands inside the photographed place (pass ground: {height: camera height of the photo, radius}).
   * false keeps the HDRI for light and reflections only (interiors).
   */
  async hdri(id, { strength = 1, rot = 0, background = true, ground = { height: 1.7, radius: 120 }, bgStrength = 1, res } = {}) {
    const src = await PH.hdri(id, res || this.q.hdri);
    const tex = rotateEquirect(src, rot);
    this.scene.environment = tex; this.scene.environmentIntensity = strength;
    this.hdriInfo = tex.userData.info ||= analyseEquirect(tex);    // once per texture: it clamps the sun out
    if (this.skybox) { this.scene.remove(this.skybox); this.skybox = null; }
    this.scene.background = null;
    if (background === "ground") {
      const sky = new GroundedSkybox(tex, ground.height, ground.radius, 128);
      sky.rotation.x = Math.PI / 2; sky.material.color.setScalar(bgStrength); sky.material.fog = false;
      sky.renderOrder = -1; this.skybox = sky; this.scene.add(sky);
    } else if (background) {
      this.scene.background = tex; this.scene.backgroundIntensity = bgStrength;
    } else this.scene.background = new THREE.Color().setRGB(0.01, 0.01, 0.012);
    return this.hdriInfo;
  }

  /** exposure from the HDRI's average brightness (bias in stops: + brighter) */
  autoExposure(bias = 0) {
    const i = this.hdriInfo; if (!i) return this.exposure;
    const photo = Math.log2(0.2 / i.logAvg);                       // exposes the place
    const subject = Math.log2(0.42 / (0.5 / Math.PI * (i.sunIrradiance * 0.55 + Math.PI * i.logAvg * 1.5)));   // a sunlit character
    this.exposure = Math.min(photo, subject + 0.4) + bias;         // like a camera: never burn out the person in the sun
    return this.exposure;
  }

  /**
   * Sun for crisp shadows.  With no arguments it is measured from the HDRI: direction, strength and colour of the
   * photo's own sun (an overcast photo gets a faint, very soft one), so shadows agree with the picture.
   * energy like Blender's sun strength (W/m2); angle (deg) = softness; area = half-size of the shadowed area (m).
   */
  sun({ energy, elevation, azimuth, color, angle, area = 18, center = [0, 0, 0], scale = 1 } = {}) {
    const info = this.hdriInfo, fromPhoto = elevation === undefined && info;
    if (energy === undefined) energy = fromPhoto ? (info.sunIrradiance > 0.05 ? info.sunIrradiance : info.logAvg * 0.8) : 3.5;
    energy *= scale;
    color ??= fromPhoto ? info.sunColor : [1, 0.95, 0.88];
    angle ??= fromPhoto && !(info.sunIrradiance > 0.05) ? 25 : 1.5;
    let dir;
    if (fromPhoto) dir = info.sunDir.clone();
    else {
      const el = (elevation ?? 35) * DEG, az = (azimuth ?? -40) * DEG;
      // Blender sun at rotation (90 - elevation, 0, azimuth) shines along -Z of that frame; it comes FROM dir:
      dir = new THREE.Vector3(Math.sin(az) * Math.cos(el), -Math.cos(az) * Math.cos(el), Math.sin(el));
    }
    const l = new THREE.DirectionalLight(new THREE.Color().setRGB(...color), energy);
    l.castShadow = true; l.shadow.bias = -0.0002; l.shadow.normalBias = 0.02;
    const cam = l.shadow.camera; cam.left = cam.bottom = -area; cam.right = cam.top = area; cam.near = 0.5; cam.far = 400;
    l.userData = { dir: dir.normalize(), angle, center: new THREE.Vector3(...center) };
    this._placeSun(l, 0, 0);
    this.scene.add(l, l.target); this.lights.push(l); this._shadowSize(l); this.sunLight = l;
    return l;
  }
  _placeSun(l, jx, jy) {
    const { dir, angle, center } = l.userData;
    const d = dir.clone();
    if (jx || jy) {                                             // jitter inside the sun's disc: soft shadows when averaged
      const t1 = new THREE.Vector3(0, 0, 1).cross(d).normalize(), t2 = d.clone().cross(t1);
      const r = Math.tan(angle * DEG / 2); d.addScaledVector(t1, jx * r).addScaledVector(t2, jy * r).normalize();
    }
    l.position.copy(center).addScaledVector(d, 150); l.target.position.copy(center);
  }

  /**
   * Lamp with Blender-like units.  kind: "point" | "spot" | "area".  energy in watts.  size: area side (m).
   * spot: cone angle (deg).  target: point it looks at.  shadow: point/spot only.
   */
  light(kind, { loc, energy = 10, color = [1, 1, 1], size = 0.5, spot = 60, target = [0, 0, 0], shadow = false, distance = 0 } = {}) {
    const col = new THREE.Color().setRGB(...color);
    let l;
    if (kind === "area") {
      l = new THREE.RectAreaLight(col, energy / (Math.PI * size * size), size, size);
      l.position.set(...loc); l.lookAt(...target);
    } else {
      const I = energy / (4 * Math.PI);                         // watts -> radiant intensity, matching Blender's point lamps
      l = kind === "spot" ? new THREE.SpotLight(col, I, distance, spot * DEG / 2, 0.6, 2) : new THREE.PointLight(col, I, distance, 2);
      l.position.set(...loc);
      if (kind === "spot") { l.target.position.set(...target); this.scene.add(l.target); }
      if (shadow) { l.castShadow = true; l.shadow.bias = -0.0005; l.shadow.normalBias = 0.01; l.shadow.radius = 4; }
    }
    this.scene.add(l); this.lights.push(l); this._shadowSize(l);
    return l;
  }

  /** distance haze; colour defaults to the HDRI's horizon so far terrain melts into the photo */
  haze(density = 0.0025, color) {
    const c = color ? new THREE.Color().setRGB(...color) : (this.hdriInfo?.horizon.clone() || new THREE.Color(0.8, 0.85, 0.9));
    this.scene.fog = new THREE.FogExp2(c, density);
  }

  /** invisible ground that only shows shadows (for photo-ground HDRIs) */
  shadowCatcher({ size = 60, opacity = 0.55, z = 0.002 } = {}) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(size, size), new THREE.ShadowMaterial({ opacity, color: 0x000000 }));
    m.position.z = z; m.receiveShadow = true; m.name = "shadowCatcher"; this.scene.add(m);
    return m;
  }

  add(...objs) { this.scene.add(...objs); return objs[0]; }

  // ---------------------------------------------------------------- cast
  /** a chibi character (see engine/character.js for options); returns {root, J, anim} */
  async character(opts = {}) {
    const c = await C.build({ texRes: "1k", ...opts });
    this.scene.add(c.root); this.actors.push(c.anim);
    return c;
  }
  /** call fn(t) every frame (props, screens, anything procedural) */
  onFrame(fn) { this.updaters.push(fn); }
  /** async work before a frame renders, e.g. loading that frame's screen image: fn(t) returns a promise */
  onPrepare(fn) { (this.preparers ||= []).push(fn); }
  async prepare(t) { for (const f of this.preparers || []) await f(t); }

  // ---------------------------------------------------------------- camera
  /**
   * Camera key: at time t the camera is at pos looking at look, with lens (mm, 36 mm sensor) and fstop.
   * Two keys less than 0.1 s apart make a hard cut (the earlier one is held, so the camera jumps).
   */
  shot(t, pos, look, lens = 40, fstop) {
    const c = this.cam;
    [["x", pos[0]], ["y", pos[1]], ["z", pos[2]], ["lx", look[0]], ["ly", look[1]], ["lz", look[2]], ["lens", lens]].forEach(([k, v]) => c[k].key(t, v));
    if (fstop !== undefined) c.fstop.key(t, fstop);
    this._camPrepped = false;
    return this;
  }
  _prepCam() {
    const times = [...new Set(this.cam.x.keys.map((k) => k.t))].sort((a, b) => a - b);
    this.cuts = [];
    for (let i = 0; i < times.length - 1; i++) if (times[i + 1] - times[i] <= 0.1) this.cuts.push(times[i + 1]);
    for (const tr of Object.values(this.cam))
      for (const k of tr.keys) k.hold = times.some((t, i) => Math.abs(t - k.t) < 1e-6 && times[i + 1] !== undefined && times[i + 1] - t <= 0.1);
    for (const tr of Object.values(this.cam)) tr._dirty = true;
    this._camPrepped = true;
  }
  _camAt(t) {
    if (!this._camPrepped) this._prepCam();
    const c = this.cam, v = (k) => c[k].value(t);
    return { pos: new THREE.Vector3(v("x"), v("y"), v("z")), look: new THREE.Vector3(v("lx"), v("ly"), v("lz")), lens: v("lens"), fstop: v("fstop") };
  }

  // ---------------------------------------------------------------- time + render
  setTime(t) {
    this.time = t;
    for (const a of this.actors) a.apply(t);
    for (const f of this.updaters) f(t);
  }

  /** render the frame at film time t into this.canvas (and return it).  opts override the quality preset. */
  render(t, opts = {}) {
    const q = { ...this.q, ...opts }, n = Math.max(1, q.samples), r = this.renderer, cam = this.camera;
    if (!this._camPrepped) this._prepCam();
    this.gtao.enabled = q.ao && !this.skybox;    // photo ground bends from floor to walls: AO would draw a dark band along the bend
    this.bloom.threshold = 8 / Math.pow(2, this.exposure);         // bloom only real highlights (bulbs, glints), whatever the exposure
    const shutter = q.blur ? 0.5 / this.fps : 0;
    const nextCut = (this.cuts || []).find((c) => c > t + 1e-4);
    const span = nextCut !== undefined ? Math.min(shutter, nextCut - t - 1e-3) : shutter;
    r.setRenderTarget(this.accum); r.setClearColor(0x000000, 0); r.clear();
    for (let k = 0; k < n; k++) {
      const ts = t + (n > 1 ? span * (k + 0.5) / n : 0);
      this.setTime(ts);
      const c = q.camera || this._camAt(ts);
      cam.position.copy(c.pos); cam.up.set(...(c.up || [0, 0, 1])); cam.lookAt(c.look);
      cam.fov = 2 * Math.atan((36 / (this.width / this.height)) / 2 / c.lens) / DEG;
      cam.aspect = this.width / this.height; cam.updateProjectionMatrix();
      if (n > 1) {
        const jx = halton(k + 1, 2) - 0.5, jy = halton(k + 1, 3) - 0.5;             // sub-pixel anti-aliasing
        let sx = jx * 2 / this.width, sy = jy * 2 / this.height;
        if (q.dof) {                                                                   // thin lens: move the eye, keep the focus plane
          const ang = 2 * Math.PI * halton(k + 1, 5), rad = Math.sqrt(halton(k + 1, 7)) * (c.lens / c.fstop / 2) / 1000;
          const F = c.pos.distanceTo(c.look), dx = Math.cos(ang) * rad, dy = Math.sin(ang) * rad;
          cam.translateX(dx); cam.translateY(dy);
          const tanV = Math.tan(cam.fov * DEG / 2), tanH = tanV * cam.aspect;
          sx += dx / (F * tanH); sy += dy / (F * tanV);
        }
        cam.projectionMatrix.elements[8] -= sx; cam.projectionMatrix.elements[9] -= sy;
        cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
        if (this.sunLight) this._placeSun(this.sunLight, halton(k + 1, 11) * 2 - 1, halton(k + 1, 13) * 2 - 1);
      }
      cam.updateMatrixWorld();
      this.composer.render();
      this.addMat.uniforms.t.value = this.composer.readBuffer.texture; this.addMat.uniforms.w.value = 1 / n;
      r.setRenderTarget(this.accum); r.autoClear = false; r.render(this.addScene, this.quadCam); r.autoClear = true;
    }
    this.finalMat.uniforms.toneMappingExposure.value = Math.pow(2, this.exposure);
    this.finalMat.uniforms.seed.value = t * 13.1;
    r.setRenderTarget(null); r.render(this.finalScene, this.quadCam);
    this.ctx.drawImage(r.domElement, 0, 0);
    if (q.captions !== false) this._drawCaption(t);
    return this.canvas;
  }

  /**
   * Floor plan for staging: a top view (+X right, +Y up) of everything within `range` metres, with a 1 m grid and
   * labels.  On photo sets it shows where the photo's flat ground, hedges, walls and furniture are, so you can put
   * the character and cameras where the illusion holds.
   */
  groundMap(t = 0, range = 6) {
    const V = THREE.Vector3, lens = 18 * 9 / (range * 1.1 * this.width / this.height);   // whole range fits vertically
    this.render(t, { samples: 1, ao: false, dof: false, blur: false, captions: false, camera: { pos: new V(0, 0, 9), look: new V(0, 0, 0), up: [0, 1, 0], lens, fstop: 16 } });
    const g = this.ctx, cam = this.camera, W = this.width, H = this.height;
    const pr = (x, y) => { const v = new V(x, y, 0).project(cam); return [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]; };
    g.save(); g.lineWidth = 1; g.font = "600 13px system-ui, sans-serif";
    for (let k = -range; k <= range; k++) {
      g.strokeStyle = k === 0 ? "rgba(255,80,80,0.9)" : "rgba(255,230,0,0.45)";
      let a = pr(k, -range), b = pr(k, range); g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke();
      a = pr(-range, k); b = pr(range, k); g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke();
    }
    g.fillStyle = "#ffe600";
    for (let x = -range; x <= range; x += 2) for (let y = -range; y <= range; y += 2) { const p = pr(x, y); g.fillText(`${x},${y}`, p[0] + 3, p[1] - 3); }
    g.restore();
    return this.canvas;
  }

  // ---------------------------------------------------------------- captions
  /** burned-in subtitles: [{t0, t1, text}] (Timing.captions() builds these from the narration) */
  setCaptions(list) { this.captions = list || []; }
  _drawCaption(t) {
    const c = this.captions.find((x) => t >= x.t0 && t < x.t1);
    if (!c) return;
    const g = this.ctx, H = this.height, size = Math.round(H * 0.05);
    g.save();
    g.font = `600 ${size}px "Inter", "Segoe UI", system-ui, -apple-system, sans-serif`;
    g.textAlign = "center"; g.textBaseline = "alphabetic"; g.lineJoin = "round";
    const x = this.width / 2, y = H * 0.9;
    g.shadowColor = "rgba(0,0,0,0.55)"; g.shadowBlur = size * 0.35;
    g.lineWidth = size * 0.16; g.strokeStyle = "rgba(0,0,0,0.7)"; g.strokeText(c.text, x, y);
    g.shadowBlur = 0; g.fillStyle = "#fff"; g.fillText(c.text, x, y);
    g.restore();
  }
}

// ------------------------------------------------------------------ HDRI helpers
const toFloat = (arr) => (arr instanceof Uint16Array ? (i) => THREE.DataUtils.fromHalfFloat(arr[i]) : (i) => arr[i]);

/** turn an equirectangular texture around the vertical by deg (shifts its columns); shared when deg = 0 */
function rotateEquirect(src, deg) {
  if (!deg) return src;
  const { width: W, height: H, data } = src.image, ch = data.length / (W * H), shift = Math.round(((deg / 360) % 1 + 1) % 1 * W);
  const out = new data.constructor(data.length);
  for (let y = 0; y < H; y++)
    for (let x = 0; x < W; x++) {
      const a = (y * W + x) * ch, b = (y * W + (x + shift) % W) * ch;
      for (let k = 0; k < ch; k++) out[b + k] = data[a + k];
    }
  const t = new THREE.DataTexture(out, W, H, src.format, src.type);
  t.mapping = THREE.EquirectangularReflectionMapping; t.colorSpace = src.colorSpace; t.flipY = src.flipY;
  t.minFilter = src.minFilter; t.magFilter = src.magFilter; t.generateMipmaps = src.generateMipmaps; t.needsUpdate = true;
  return t;
}

/**
 * Measure an equirect HDRI: the sun (direction, irradiance, colour), the scene's average brightness (for exposure)
 * and the horizon colour (for haze).  The sun's pixels are then clamped out of the image, so the sun lights the
 * scene once - through the shadow-casting sun lamp - instead of twice.  Modifies tex in place.
 */
function analyseEquirect(tex) {
  const { width: W, height: H, data } = tex.image, ch = data.length / (W * H), f = toFloat(data);
  const half = data instanceof Uint16Array, put = (i, v) => { data[i] = half ? THREE.DataUtils.toHalfFloat(v) : v; };
  const lumAt = (i) => f(i) * 0.2126 + f(i + 1) * 0.7152 + f(i + 2) * 0.0722;
  let best = -1, bx = 0, by = 0, logSum = 0, nLog = 0; const hor = [0, 0, 0]; let nh = 0;
  for (let y = 0; y < H; y++)
    for (let x = 0; x < W; x++) {
      const i = (y * W + x) * ch, lum = lumAt(i), el = (0.5 - (y + 0.5) / H) * 180;
      if (y < H / 2 && lum > best) { best = lum; bx = x; by = y; }
      if (el > -35 && el < 35 && (x + y) % 3 === 0) { logSum += Math.log(1e-4 + Math.min(lum, 50)); nLog++; }
      if (Math.abs(el) < 4) { hor[0] += f(i); hor[1] += f(i + 1); hor[2] += f(i + 2); nh++; }
    }
  const logAvg = Math.exp(logSum / Math.max(1, nLog));
  // three's equirect lookup: u = atan(z, x) / 2pi + 0.5, v = asin(y) / pi + 0.5 (Y-up); the top row is the zenith
  const dirOf = (x, y) => { const el = (0.5 - (y + 0.5) / H) * Math.PI, phi = ((x + 0.5) / W - 0.5) * 2 * Math.PI;
    return new THREE.Vector3(Math.cos(el) * Math.cos(phi), -Math.cos(el) * Math.sin(phi), Math.sin(el)); };   // Y-up -> Z-up
  const sunDir = dirOf(bx, by);
  // the sun: bright pixels within 8 degrees of the peak; irradiance = sum of radiance x solid angle
  const thr = Math.max(25, logAvg * 60), cosR = Math.cos(8 * DEG), dA = (2 * Math.PI / W) * (Math.PI / H);
  const E = [0, 0, 0]; let found = 0;
  if (best > thr)
    for (let y = Math.max(0, by - H / 20 | 0); y < Math.min(H, by + H / 20 | 0); y++)
      for (let x = 0; x < W; x++) {
        const i = (y * W + x) * ch, lum = lumAt(i);
        if (lum <= thr || dirOf(x, y).dot(sunDir) < cosR) continue;
        const el = (0.5 - (y + 0.5) / H) * Math.PI, dO = dA * Math.cos(el), k = thr / lum;
        for (let c = 0; c < 3; c++) { E[c] += (f(i + c) - f(i + c) * k) * dO; put(i + c, f(i + c) * k); }
        found++;
      }
  if (found) tex.needsUpdate = true;
  const sunE = E[0] * 0.2126 + E[1] * 0.7152 + E[2] * 0.0722;
  const sunColor = sunE > 0 ? E.map((v) => v / Math.max(...E)) : [1, 0.95, 0.88];
  const horizon = new THREE.Color(hor[0] / nh, hor[1] / nh, hor[2] / nh);
  return { sunDir, sunElevation: Math.asin(sunDir.z) / DEG, sunIrradiance: sunE, sunColor, logAvg, horizon };
}
