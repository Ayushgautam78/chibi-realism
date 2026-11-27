"""Where things live.  The skill's scripts stay in the skill folder; every video is its own project folder.

PROJECT  the current video's folder (cwd, or $CHIBI_PROJECT).  Holds SCRIPT.md, voice/, sfx/, out/, film.py, cues.py
ASSETS   downloaded Poly Haven assets ($CHIBI_ASSETS, default: <PROJECT>/assets).  Point several projects at one
         shared folder to avoid re-downloading.
"""
import glob, os, shutil, sys

PROJECT = os.path.abspath(os.environ.get("CHIBI_PROJECT") or os.getcwd())
ASSETS = os.path.abspath(os.environ.get("CHIBI_ASSETS") or os.path.join(PROJECT, "assets"))
SCRIPTS = os.path.dirname(os.path.abspath(__file__))


def p(*parts):
    """path inside the project"""
    return os.path.join(PROJECT, *parts)


def find_blender():
    """$BLENDER, then PATH, then the usual install folders (newest version first)"""
    if os.environ.get("BLENDER"):
        return os.environ["BLENDER"]
    w = shutil.which("blender")
    if w:
        return w
    pats = [r"C:\Program Files\Blender Foundation\Blender *\blender.exe",
            "/Applications/Blender.app/Contents/MacOS/Blender", "/usr/bin/blender", "/snap/bin/blender",
            os.path.expanduser("~/blender*/blender")]
    for pat in pats:
        hits = sorted(glob.glob(pat), reverse=True)
        if hits:
            return hits[0]
    sys.exit("Blender not found: install Blender 4.2+ or set the BLENDER environment variable to its executable")


def find_font(*names):
    """first existing font file among names (e.g. 'segoeui.ttf', 'DejaVuSans.ttf') across Windows/macOS/Linux font dirs"""
    dirs = [r"C:\Windows\Fonts", "/System/Library/Fonts", "/System/Library/Fonts/Supplemental", "/Library/Fonts",
            os.path.expanduser("~/Library/Fonts"), "/usr/share/fonts", os.path.expanduser("~/.local/share/fonts")]
    for n in names:
        for d in dirs:
            hits = glob.glob(os.path.join(d, "**", n), recursive=True)
            if hits:
                return hits[0]
    raise FileNotFoundError(f"none of these fonts found: {names}")


def env_key(name="ELEVENLABS_API_KEY"):
    """read a key from the environment or the project's .env (never commit .env)"""
    if os.environ.get(name):
        return os.environ[name]
    f = p(".env")
    if os.path.exists(f):
        for line in open(f, encoding="utf-8"):
            k, _, v = line.strip().partition("=")
            if k == name and v:
                return v.strip().strip('"')
    sys.exit(f"{name} missing: set it in the environment or in {f}")
