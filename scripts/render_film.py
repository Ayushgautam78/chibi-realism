"""Resumable, laptop-friendly render of the project's film.py, then assembly.

  python render_film.py [--pct 67] [--name my_short] [--autostart]

- Run it again any time (or after a crash / reboot): finished frames are kept, half-written ones are deleted and
  redone.  To redo some frames after a fix, just delete them and run again.
- Heat: Blender runs at below-normal priority on 6 threads and rests $COOLDOWN (3) s after each frame.
- --autostart (Windows): also restarts the render (minimized) at login until the video exists.
- Only one render at a time (a lock file).  Never start a second Blender while this runs: small GPUs crash."""
import os, subprocess, sys, time
from paths import p, find_blender, SCRIPTS
from timing import LAST_FRAME

FRAMES = p("out", "frames")
LOG = p("out", "render.log")


def log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    print(line, flush=True); open(LOG, "a", encoding="utf-8").write(line + "\n")


def ok(path):
    if not os.path.exists(path) or os.path.getsize(path) < 10_000:
        return False
    try:
        from PIL import Image
        with Image.open(path) as im:
            im.load()
    except ImportError:
        pass
    except Exception:
        return False
    return True


def missing():
    bad = []
    for f in range(1, LAST_FRAME + 1):
        q = os.path.join(FRAMES, f"f_{f:04d}.png")
        if not ok(q):
            if os.path.exists(q):
                os.remove(q)
            bad.append(f)
    return bad


def autostart(on, name):
    if os.name != "nt":
        return
    f = os.path.join(os.environ["APPDATA"], r"Microsoft\Windows\Start Menu\Programs\Startup", f"chibi_{name}.cmd")
    if on:                                  # minimized window: closing it stops the render (just run it again)
        run = os.path.join(SCRIPTS, "render_film.py")
        lines = ["@echo off", f'cd /d "{p()}"', f'start "" /min "{sys.executable}" "{run}" --name {name} --autostart']
        open(f, "w").write("\n".join(lines) + "\n")
    elif os.path.exists(f):
        os.remove(f); log("auto-resume at login removed")


def main():
    a = sys.argv[1:]
    pct = a[a.index("--pct") + 1] if "--pct" in a else "67"
    name = a[a.index("--name") + 1] if "--name" in a else "short"
    os.makedirs(FRAMES, exist_ok=True)
    if os.path.exists(p("out", name + ".mp4")):
        autostart(False, name); print("already finished:", p("out", name + ".mp4")); return
    if os.name == "nt":
        import msvcrt, ctypes
        lock = open(p("out", "render.lock"), "w")
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print("another render is already running"); return
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)      # no idle sleep while rendering
    if "--autostart" in a:
        autostart(True, name)
    flags = {"creationflags": subprocess.BELOW_NORMAL_PRIORITY_CLASS} if os.name == "nt" else {"preexec_fn": lambda: os.nice(10)}
    for attempt in range(3):
        todo = missing()
        if not todo:
            break
        log(f"{len(todo)} of {LAST_FRAME} frames to render")
        t0 = time.time()
        r = subprocess.run([find_blender(), "-b", "--factory-startup", "-t", "6", "-P", p("film.py"), "--", FRAMES, pct],
                           cwd=p(), env=dict(os.environ, COOLDOWN=os.environ.get("COOLDOWN", "3"), CHIBI_SCRIPTS=SCRIPTS, CHIBI_PROJECT=p()),
                           stdout=open(p("out", "blender.log"), "w"), stderr=subprocess.STDOUT, **flags)
        log(f"blender exit {r.returncode} after {(time.time() - t0) / 60:.1f} min")
    left = missing()
    if left:
        log(f"stopping: {len(left)} frames still missing (first {left[0]}); run again to retry"); sys.exit(1)
    log("all frames rendered, assembling")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "assemble.py"), "--name", name], cwd=p(), check=True)
    log("FINISHED: " + p("out", name + ".mp4"))
    autostart(False, name)


if __name__ == "__main__":
    main()
