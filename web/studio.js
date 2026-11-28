// Studio: loads a film module, plays it, renders look-check stills and exports the MP4.
// URL parameters:  ?film=<url of film.js>  &q=preview|draft|final|mobile  &t=<seconds to show>
//                  &stills=1.5,4,7.2&save=out/stills   (agent mode: render these times and save them via serve.py)
import * as THREE from "three";
import { Stage, QUALITY } from "./engine/stage.js";
import Sets from "./engine/sets.js";
import * as C from "./engine/character.js";
import * as PH from "./engine/polyhaven.js";
import * as M from "./engine/materials.js";
import { timing } from "./engine/timing.js";
import { mix, loadBuffer, exportMP4 } from "./engine/output.js";
import { DEG, random, Track } from "./engine/core.js";

const $ = (s) => document.querySelector(s);
const params = new URLSearchParams(location.search);
const status = (msg) => { $("#status").textContent = msg; };
let stage, film, T, audio = null, playing = false, t = 0, started = 0, audioCtx = null, audioSrc = null, files = null;

PH.stats.onChange = (s) => { if (s.loading) status(`Loading assets... ${s.done} done, ${s.loading} in progress`); };

/** resolve a project-relative path: picked local files first, else relative to the film's URL */
function resolver(base) {
  return (rel) => {
    if (!rel) return null;
    if (files) { const f = files.find((x) => x.webkitRelativePath.endsWith(rel) || x.name === rel.split("/").pop()); return f ? URL.createObjectURL(f) : null; }
    return new URL(rel, base).href;
  };
}

async function load(filmUrl, quality) {
  status("Loading film...");
  const mod = await import(filmUrl);
  film = { fps: 24, width: 1280, height: 720, ...mod.film };
  const res = resolver(filmUrl);
  let words = null;
  if (film.words) { try { const u = res(film.words); if (u) { const r = await fetch(u); if (r.ok) words = await r.json(); } } catch { /* estimated */ } }
  T = timing({ words, script: film.script || "", minEnd: film.duration || 0 });
  if (film.duration) T.END = film.duration;
  stage = new Stage({ width: film.width, height: film.height, fps: film.fps, quality });
  Sets.use(stage);
  const E = { THREE, stage, scene: stage.scene, sets: Sets, PH, M, C, POSES: C.POSES, wave: C.wave, sit: C.sit, DEG, random,
    W: T.W, END: T.END, timing: T, character: (o) => stage.character(o), shot: (...a) => stage.shot(...a), onFrame: (f) => stage.onFrame(f), onPrepare: (f) => stage.onPrepare(f),
    file: res, Track };                                                   // E.file("screen/events.json") -> URL of a project file
  await mod.build(E);
  T.END = E.END;
  if (film.captions !== false && params.get("captions") !== "0") stage.setCaptions(T.captions());   // &captions=0: clean plates for editing
  const host = $("#view"); host.innerHTML = ""; host.appendChild(stage.canvas);
  $("#scrub").max = T.END; $("#title").textContent = film.title || "Untitled film";
  // sound (optional): narration + Foley from the project folder
  try {
    audioCtx = new AudioContext();
    const voice = film.voice ? await loadBuffer(res(film.voice), audioCtx).catch(() => null) : null;
    const sfx = {};
    const names = new Set([...(film.beds || []).map((b) => b[0]), ...((film.cues ? film.cues(T.W) : []).map((c) => c[0]))]);
    await Promise.all([...names].map(async (n) => { const u = res((film.sfx || "sfx/") + n + ".mp3"); if (u) sfx[n] = await loadBuffer(u, audioCtx).catch(() => null); }));
    if (voice || Object.values(sfx).some(Boolean))
      audio = await mix({ duration: T.END, voice, voOff: T.voOff, sfx, beds: film.beds || [], cues: film.cues ? film.cues(T.W) : [] });
  } catch (e) { console.warn("no sound:", e); }
  status(`${film.title || "Film"}: ${T.END.toFixed(1)} s at ${film.fps} fps, ${film.width}x${film.height}` +
    (T.estimated ? " (timing estimated from the script: add voice/words.json for real timing)" : "") + (audio ? "" : " (no sound)"));
  show(+params.get("t") || 0);
}

async function show(time, quality) {
  t = Math.max(0, Math.min(time, T.END));
  await stage.prepare(t);                                        // per-frame images (screens) are loaded first
  stage.render(t, quality ? QUALITY[quality] : { samples: 1, ao: stage.q.ao, dof: false, blur: false });
  $("#scrub").value = t; $("#time").textContent = `${t.toFixed(2)} / ${T.END.toFixed(2)} s`;
}

function playAudio(from) {
  if (!audio || !audioCtx) return;
  audioSrc = audioCtx.createBufferSource(); audioSrc.buffer = audio; audioSrc.connect(audioCtx.destination);
  audioCtx.resume(); audioSrc.start(0, from);
}
function stopAudio() { try { audioSrc?.stop(); } catch { /* already stopped */ } audioSrc = null; }

function loop() {
  if (!playing) return;
  const now = (performance.now() - started) / 1000;
  if (now >= T.END) { playing = false; stopAudio(); $("#play").textContent = "Play"; show(T.END); return; }
  show(now); requestAnimationFrame(loop);
}
$("#play").onclick = () => {
  playing = !playing; $("#play").textContent = playing ? "Pause" : "Play";
  if (playing) { if (t >= T.END - 0.01) t = 0; started = performance.now() - t * 1000; playAudio(t); loop(); }
  else { stopAudio(); still(); }
};
let settle;
$("#scrub").oninput = (e) => { if (playing) $("#play").click(); show(+e.target.value); clearTimeout(settle); settle = setTimeout(still, 350); };
$("#quality").onchange = (e) => { stage.setQuality(e.target.value); still(); };
function still() { status("Rendering a full-quality still..."); setTimeout(async () => { await show(t, $("#quality").value); status(`Still at ${t.toFixed(2)} s (${$("#quality").value})`); }, 30); }
$("#still").onclick = async () => { await show(t, $("#quality").value); download(stage.canvas.toDataURL("image/png"), `still_${t.toFixed(2)}s.png`); };
$("#export").onclick = async () => {
  await window.chibi.ready;                                      // never export a film that is still loading
  if (!stage) { status("Load a film first."); return; }
  if (playing) $("#play").click();
  const ctl = new AbortController(); $("#cancel").hidden = false; $("#cancel").onclick = () => ctl.abort();
  const t0 = performance.now();
  try {
    // &from=&to= export only part of the film (a test clip); the file name gets the range
    const from = +params.get("from") || 0, to = Math.min(T.END, +params.get("to") || T.END);
    const blob = await exportMP4(stage, { start: from, duration: to - from, audio, signal: ctl.signal, onProgress: (f, n) => {
      const el = (performance.now() - t0) / 1000, eta = el / f * (n - f);
      status(`Exporting frame ${f} / ${n}  (${Math.round(100 * f / n)} %, about ${Math.ceil(eta / 60)} min left)`);
      $("#scrub").value = from + f / stage.fps; } });
    const name = (film.title || "film").replace(/\W+/g, "_").toLowerCase() + (from || to < T.END ? `_${from}-${to}s` : "") + (params.get("captions") === "0" ? "_clean" : "") + ".mp4", path = (params.get("save") || "out") + "/" + name;
    const saved = await saveToServer(blob, path);                   // with serve.py: straight into the project folder
    if (!saved) download(URL.createObjectURL(blob), name);           // otherwise: a normal download (phones too)
    status(`Exported ${(blob.size / 1e6).toFixed(1)} MB in ${((performance.now() - t0) / 60000).toFixed(1)} min` + (saved ? ` to ${path}` : ""));
    document.title = "EXPORT DONE " + (saved ? path : name);
  } catch (e) { status("Export stopped: " + e.message); }
  $("#cancel").hidden = true;
};
$("#open").onclick = () => $("#picker").click();
$("#picker").onchange = async (e) => {
  files = [...e.target.files];
  const f = files.find((x) => /(^|\/)film\.m?js$/.test(x.webkitRelativePath || x.name));
  if (!f) { status("Pick film.js (and its words.json, voice.mp3 and sound files, if any)"); return; }
  load(URL.createObjectURL(new Blob([await f.text()], { type: "text/javascript" })), $("#quality").value);
};
function download(url, name) { const a = document.createElement("a"); a.href = url; a.download = name; a.click(); }

/** with tools/serve.py running, files can be saved straight into the project folder */
async function saveToServer(blob, path) {
  try { const r = await fetch("/__save?path=" + encodeURIComponent(path), { method: "POST", body: blob }); return r.ok; } catch { return false; }
}

// agent / automation API
window.chibi = {
  get stage() { return stage; }, get timing() { return T; },
  /** render a still at time t with a quality preset; returns a PNG data URL */
  async still(time, quality = "final") { await show(time, quality); return stage.canvas.toDataURL("image/png"); },
  /** render and save stills through serve.py into the project folder */
  async saveStills(times, dir = "out/stills", quality = "final") {
    const out = [];
    for (const tt of times) {
      await show(tt, quality);
      const blob = await new Promise((r) => stage.canvas.toBlob(r, "image/png"));
      const p = `${dir}/s_${tt.toFixed(2).replace(".", "_")}.png`; out.push([p, await saveToServer(blob, p)]);
      await new Promise((r) => setTimeout(r, 0));
    }
    return out;
  },
  exportMP4: () => $("#export").click(),
  /** top-view floor plan with a 1 m grid (+X right, +Y up), to stage characters and cameras on photo sets */
  groundMap(range = 6, time = t) { stage.groundMap(time, range); return stage.canvas.toDataURL("image/png"); },
  async saveGroundMap(path = "out/ground_map.png", range = 6) {
    stage.groundMap(t, range); return saveToServer(await new Promise((r) => stage.canvas.toBlob(r, "image/png")), path);
  },
};

const filmUrl = params.get("film");
const q = params.get("q") || (/Android|iPhone|iPad/i.test(navigator.userAgent) ? "mobile" : "draft");
$("#quality").value = q;
window.chibi.ready = (filmUrl ? load(new URL(filmUrl, location.href).href, q) : Promise.resolve(status("Open a project folder, or add ?film=<url of film.js> to the address.")))
  .then(async () => {
    if (!filmUrl) return;
    if (params.get("stills")) {
      const res = await window.chibi.saveStills(params.get("stills").split(",").map(Number), params.get("save") || "out/stills", q);
      document.title = "STILLS DONE " + JSON.stringify(res);
    }
  })
  .catch((e) => { status("Error: " + e.message); console.error(e); document.title = "ERROR " + e.message; });
