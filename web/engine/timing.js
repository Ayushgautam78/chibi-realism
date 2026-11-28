// Film clock from the narration.  With voice/words.json (from scripts/tts.py or the studio's voice panel) every
// word has its real time; without it, times are estimated from the script so a film still plays and captions.

const clean = (w) => w.toLowerCase().replace(/[^\p{L}\p{N}']/gu, "");

/** rough word timings for a script at `wps` words per second, with pauses at punctuation */
export function estimateWords(script, wps = 2.6) {
  const words = script.trim().split(/\s+/).filter(Boolean), out = [];
  const avg = words.reduce((s, w) => s + w.length + 2, 0) / Math.max(1, words.length);
  let t = 0;
  for (const w of words) {
    const d = (w.length + 2) / avg / wps;
    out.push({ w, s: t, e: t + d * 0.92 });
    t += d + (/[.!?]$/.test(w) ? 0.42 : /[,;:]$/.test(w) ? 0.22 : 0);
  }
  return out;
}

/**
 * timing({words, script}) -> {words, W(word, nth), END, captions()}
 * W("mountains") = film time (s) of the first word starting with "mountains" (case and punctuation ignored).
 */
export function timing({ words, script = "", voOff = 0.2, tail = 1.3, wps = 2.6, minEnd = 0 } = {}) {
  const list = words && words.length ? words : estimateWords(script, wps);
  const estimated = !(words && words.length);
  const END = Math.max(minEnd, list.length ? list[list.length - 1].e + voOff + tail : 5);
  function W(word, nth = 1) {
    let k = 0;
    for (const x of list) if (clean(x.w).startsWith(clean(word)) && ++k === nth) return x.s + voOff;
    throw new Error(`word "${word}" (#${nth}) is not in the narration`);
  }
  /** phrase captions of 2-5 words, split at punctuation */
  function captions() {
    const out = []; let cur = [];
    const flush = () => { if (cur.length) out.push({ t0: cur[0].s + voOff, t1: cur[cur.length - 1].e + voOff + 0.15, text: cur.map((x) => x.w).join(" ") }); cur = []; };
    for (const x of list) {
      cur.push(x);
      if ((/[.!?,;:]$/.test(x.w) && cur.length >= 2) || cur.length >= 5) flush();
    }
    flush();
    for (let i = 0; i < out.length - 1; i++) if (out[i + 1].t0 - out[i].t1 < 0.35) out[i].t1 = out[i + 1].t0;   // no flicker between phrases
    return out;
  }
  return { words: list, estimated, W, END, voOff, captions };
}
