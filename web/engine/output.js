// Sound mixing and MP4 export, all inside the browser (WebCodecs + mp4-muxer).  Works on desktop Chrome/Edge,
// Android Chrome and recent Safari.  Frames are rendered one by one at full quality, so the video is perfectly
// smooth however slow the device is.
const MUXER = "https://cdn.jsdelivr.net/npm/mp4-muxer@5.2.2/+esm";

export async function loadBuffer(url, ac) {
  const r = await fetch(url);
  if (!r.ok) return null;
  return ac.decodeAudioData(await r.arrayBuffer());
}

const peak = (buf) => { let p = 0; for (let c = 0; c < buf.numberOfChannels; c++) { const d = buf.getChannelData(c); for (let i = 0; i < d.length; i++) p = Math.max(p, Math.abs(d[i])); } return p || 1; };
const db = (x) => Math.pow(10, x / 20);

/**
 * Mix narration + ambience beds + one-shot cues into one stereo buffer, then normalise loudness.
 * beds: [[name, peakDb]]; cues: [[name, start, clipIn, length, peakDb]] - the same format as cues.py.
 */
export async function mix({ duration, voice, voOff = 0.2, voiceDb = -2, sfx = {}, beds = [], cues = [], sampleRate = 48000, targetDb = -14 }) {
  const ac = new OfflineAudioContext(2, Math.ceil(duration * sampleRate), sampleRate);
  const play = (buf, when, offset, len, level, loop = false) => {
    if (!buf) return;
    const s = ac.createBufferSource(), g = ac.createGain(); s.buffer = buf; s.loop = loop; g.gain.value = db(level) / peak(buf);
    s.connect(g).connect(ac.destination); loop ? s.start(when) : s.start(when, offset, len);
  };
  play(voice, voOff, 0, undefined, voiceDb);
  for (const [name, level] of beds) play(sfx[name], 0, 0, undefined, level, true);
  for (const [name, start, clipIn = 0, len, level = -12] of cues) if (sfx[name]) play(sfx[name], Math.max(0, start), clipIn, len, level);
  else if (Object.keys(sfx).length) console.warn(`sound "${name}" not loaded`);
  const out = await ac.startRendering();
  const lufs = await loudness(out), gain = isFinite(lufs) ? db(targetDb - lufs) : 1, ceil = db(-1);
  const L = out.getChannelData(0), R = out.getChannelData(1);
  for (const ch of [L, R]) for (let i = 0; i < ch.length; i++) { const x = ch[i] * gain; ch[i] = Math.abs(x) < ceil * 0.8 ? x : Math.sign(x) * ceil * Math.tanh(Math.abs(x) / ceil); }
  return out;
}

/** integrated loudness (LUFS, ITU-R BS.1770: K-weighting, 400 ms blocks, absolute and relative gates) */
export async function loudness(buf) {
  const sr = buf.sampleRate, ac = new OfflineAudioContext(2, buf.length, sr);
  const src = ac.createBufferSource(); src.buffer = buf;
  const shelf = ac.createBiquadFilter(); shelf.type = "highshelf"; shelf.frequency.value = 1681; shelf.gain.value = 4;
  const hp = ac.createBiquadFilter(); hp.type = "highpass"; hp.frequency.value = 38; hp.Q.value = 0.5;
  src.connect(shelf).connect(hp).connect(ac.destination); src.start();
  const k = await ac.startRendering(), L = k.getChannelData(0), R = k.getChannelData(1);
  const blk = Math.round(0.4 * sr), hop = Math.round(0.1 * sr), z = [];
  for (let i = 0; i + blk <= L.length; i += hop) { let s = 0; for (let j = i; j < i + blk; j++) s += L[j] * L[j] + R[j] * R[j]; z.push(s / blk); }
  const lu = (m) => -0.691 + 10 * Math.log10(m), mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
  const abs = z.filter((m) => lu(m) > -70);
  if (!abs.length) return -Infinity;
  const rel = lu(mean(abs)) - 10;
  return lu(mean(abs.filter((m) => lu(m) > rel)));
}

async function pickConfig(make, list) {
  for (const c of list) { const cfg = make(c); try { if ((await make.Encoder.isConfigSupported(cfg)).supported) return cfg; } catch { /* next */ } }
  return null;
}

/**
 * Render every frame of the film at full quality and encode an MP4 (H.264 + AAC, or Opus if AAC is missing).
 * stage: the Stage; audio: AudioBuffer or null.  onProgress(frame, total).  Returns a Blob.
 */
export async function exportMP4(stage, { duration, start = 0, audio = null, bitrate = 10e6, onProgress = () => {}, signal } = {}) {
  if (!("VideoEncoder" in window)) throw new Error("This browser cannot encode video (no WebCodecs). Use desktop Chrome, Edge, Android Chrome or Safari 17+.");
  const { Muxer, ArrayBufferTarget } = await import(MUXER);
  const { width, height, fps } = stage;
  const vmake = (codec) => ({ codec, width, height, bitrate, framerate: fps, avc: { format: "avc" } }); vmake.Encoder = VideoEncoder;
  const vcfg = await pickConfig(vmake, ["avc1.640028", "avc1.4d0028", "avc1.42002a", "avc1.42001f"]);
  if (!vcfg) throw new Error("H.264 encoding is not supported in this browser.");
  let acfg = null, acodec = null;
  if (audio && "AudioEncoder" in window) {
    const amake = (codec) => ({ codec, sampleRate: audio.sampleRate, numberOfChannels: 2, bitrate: 192000 }); amake.Encoder = AudioEncoder;
    acfg = await pickConfig(amake, ["mp4a.40.2", "opus"]); acodec = acfg && (acfg.codec === "opus" ? "opus" : "aac");
  }
  const target = new ArrayBufferTarget();
  const muxer = new Muxer({ target, fastStart: "in-memory", video: { codec: "avc", width, height, frameRate: fps },
    ...(acfg ? { audio: { codec: acodec, sampleRate: audio.sampleRate, numberOfChannels: 2 } } : {}) });
  let err = null;
  const venc = new VideoEncoder({ output: (c, m) => muxer.addVideoChunk(c, m), error: (e) => { err = e; } });
  venc.configure(vcfg);
  const total = Math.round(duration * fps);
  for (let f = 0; f < total; f++) {
    if (signal?.aborted) throw new Error("export cancelled");
    if (err) throw err;
    const tf = start + f / fps;                                  // film time (start > 0: a test clip from the middle)
    await stage.prepare(tf);
    stage.render(tf);
    const frame = new VideoFrame(stage.canvas, { timestamp: Math.round(f * 1e6 / fps), duration: Math.round(1e6 / fps) });
    venc.encode(frame, { keyFrame: f % (fps * 2) === 0 }); frame.close();
    while (venc.encodeQueueSize > 3) await new Promise((r) => setTimeout(r, 1));
    onProgress(f + 1, total);
    await new Promise((r) => setTimeout(r, 0));                 // let the page repaint
  }
  await venc.flush();
  if (acfg) {
    const aenc = new AudioEncoder({ output: (c, m) => muxer.addAudioChunk(c, m), error: (e) => { err = e; } });
    aenc.configure(acfg);
    const sr = audio.sampleRate, s0 = Math.round(start * sr), N = Math.min(audio.length - s0, Math.round(duration * sr)), step = 4096;
    const L = audio.getChannelData(0), R = audio.getChannelData(1);
    for (let i = 0; i < N; i += step) {
      const n = Math.min(step, N - i), data = new Float32Array(n * 2);
      data.set(L.subarray(s0 + i, s0 + i + n), 0); data.set(R.subarray(s0 + i, s0 + i + n), n);
      const ad = new AudioData({ format: "f32-planar", sampleRate: sr, numberOfFrames: n, numberOfChannels: 2, timestamp: Math.round(i * 1e6 / sr), data });
      aenc.encode(ad); ad.close();
    }
    await aenc.flush();
  }
  if (err) throw err;
  muxer.finalize();
  return new Blob([target.buffer], { type: "video/mp4" });
}
