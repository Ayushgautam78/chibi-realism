"""Look-check: render a few frames of the project's film.py at low resolution -> out/stills/s_####.png + a contact sheet.

  python stills.py 1,60,120 [pct=34]

Always check stills (and a short moving test clip) before a full render.  Don't run this while a full render is going:
two Blenders at once crash small GPUs."""
import os, subprocess, sys
from paths import p, find_blender, SCRIPTS


def main():
    frames = sys.argv[1]; pct = sys.argv[2] if len(sys.argv) > 2 else "34"
    outdir = p("out", "stills"); os.makedirs(outdir, exist_ok=True)
    r = subprocess.run([find_blender(), "-b", "--factory-startup", "-t", "6", "-P", p("film.py"), "--", outdir, pct, frames],
                       cwd=p(), env=dict(os.environ, CHIBI_SCRIPTS=SCRIPTS, CHIBI_PROJECT=p()), capture_output=True, text=True)
    errs = [l for l in (r.stdout + r.stderr).splitlines() if "Error" in l or "Traceback" in l or l.startswith("  File")]
    if errs:
        print("\n".join(errs[-15:]))
    try:
        from PIL import Image
        ims = [Image.open(os.path.join(outdir, f"s_{int(f):04d}.png")).convert("RGB") for f in frames.split(",")]
        w, h = ims[0].size; cols = min(3, len(ims)); rows = (len(ims) + cols - 1) // cols
        sheet = Image.new("RGB", (w * cols, h * rows))
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % cols) * w, (i // cols) * h))
        sheet.save(os.path.join(outdir, "sheet.jpg"), quality=88); print("contact sheet:", os.path.join(outdir, "sheet.jpg"))
    except Exception as e:
        print("stills written to", outdir, f"({e})")


if __name__ == "__main__":
    main()
