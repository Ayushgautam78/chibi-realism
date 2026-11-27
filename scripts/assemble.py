"""Final video: out/frames/f_####.png + narration + Foley + optional burned-in subtitles -> out/<name>.mp4

  python assemble.py [--no-subs] [--name my_short]

Sound comes from the project's cues.py:
  BEDS = [("room_tone", -31), ...]                 looped ambience under everything: (sfx name, peak dB)
  CUES = [("typing", start_s, clip_in_s, length_s, peak_dB), ...]   one-shots timed to the animation
Use timing.W("word") for start times so every sound lands on the action it belongs to.  Each sound is
peak-normalised first, so the dB you write is the level you get.  The mix is loudness-normalised to -14 LUFS."""
import importlib.util, json, os, subprocess, sys
from paths import p
from timing import FPS, LAST_FRAME, VO_OFF

DUR = LAST_FRAME / FPS


def load_cues():
    f = p("cues.py")
    if not os.path.exists(f):
        return [], []
    spec = importlib.util.spec_from_file_location("cues", f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return getattr(m, "BEDS", []), getattr(m, "CUES", [])


def peak(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    return float(r.stderr.split("max_volume:")[1].split("dB")[0])


def ass_time(t):
    h, r = divmod(max(0, t), 3600); m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def subtitles(path, w, h):
    """short phrase captions (2-5 words, broken at punctuation), clean white with a soft outline"""
    words = json.load(open(p("voice", "words.json")))
    lines, cur = [], []
    for wd in words:
        cur.append(wd)
        if len(cur) >= 5 or wd["w"][-1] in ".?!:," and len(cur) >= 2:
            lines.append(cur); cur = []
    if cur:
        lines.append(cur)
    ev = []
    for i, ph in enumerate(lines):
        t0 = ph[0]["s"] + VO_OFF
        t1 = (lines[i + 1][0]["s"] + VO_OFF - 0.02) if i + 1 < len(lines) else ph[-1]["e"] + VO_OFF + 0.4
        t1 = min(t1, ph[-1]["e"] + VO_OFF + 0.6)
        ev.append(f"Dialogue: 0,{ass_time(t0)},{ass_time(t1)},Cap,,0,0,0,,{' '.join(x['w'] for x in ph).rstrip(',')}")
    fs = int(min(w, h) * 0.053)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Segoe UI,{fs},&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,1,0,0,0,100,100,1,0,1,{fs * 0.058:.1f},1,2,60,60,{int(h * 0.064 if w > h else h * 0.28)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    open(path, "w", encoding="utf-8").write(head + "\n".join(ev) + "\n")


def main():
    args = sys.argv[1:]
    name = args[args.index("--name") + 1] if "--name" in args else "short"
    out = p("out", name + ".mp4")
    frames = p("out", "frames")
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                            os.path.join(frames, "f_0001.png")], capture_output=True, text=True).stdout.strip().split(",")
    w, h = (int(probe[0]) // 2) * 2, (int(probe[1]) // 2) * 2       # x264 needs even sizes (67% of 1080 is odd)
    beds, cues = load_cues()
    vo = p("voice", "voice.mp3")
    inputs = ["-i", vo]
    chains = [f"[0:a]adelay={int(VO_OFF * 1000)}:all=1,volume={-2 - peak(vo):.2f}dB,apad=whole_dur={DUR}[vo]"]
    labels = ["[vo]"]; pk = {}
    for name_, db in beds:
        src = p("sfx", name_ + ".mp3"); k = sum(1 for a in inputs if a == "-i")
        inputs += ["-stream_loop", "-1", "-i", src]
        chains.append(f"[{k}:a]atrim=0:{DUR},volume={db - peak(src):.2f}dB[b{k}]"); labels.append(f"[b{k}]")
    for i, (sn, t0, cin, ln, db) in enumerate(cues):
        src = p("sfx", sn + ".mp3"); k = sum(1 for a in inputs if a == "-i")
        inputs += ["-i", src]
        pk.setdefault(sn, peak(src)); fade = min(0.08, ln / 4)
        chains.append(f"[{k}:a]atrim={cin}:{cin + ln},asetpts=PTS-STARTPTS,afade=t=in:d=0.008,afade=t=out:st={ln - fade:.3f}:d={fade:.3f},"
                      f"volume={db - pk[sn]:.2f}dB,adelay={int(max(0, t0) * 1000)}:all=1,apad=whole_dur={DUR}[c{i}]")
        labels.append(f"[c{i}]")
    chains.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0,atrim=0:{DUR},loudnorm=I=-14:TP=-1.2:LRA=9[mix]")
    vf = f"scale={w}:{h}:flags=lanczos"
    if "--no-subs" not in args and os.path.exists(p("voice", "words.json")):
        subtitles(p("out", "subs.ass"), w, h); vf += ",ass=out/subs.ass"
    nin = sum(1 for a in inputs if a == "-i")
    chains.append(f"[{nin}:v]{vf}[v]")
    cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-framerate", str(FPS), "-i", os.path.join(frames, "f_%04d.png"),
           "-filter_complex", ";".join(chains), "-map", "[v]", "-map", "[mix]",
           "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "-t", f"{DUR:.3f}", out]
    subprocess.run(cmd, cwd=p(), check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
