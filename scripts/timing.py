"""Film clock from the narration's word timestamps (voice/words.json, made by tts.py).  Shared by the project's
film.py (Blender), cues.py and assemble.py.  All times are film seconds.  FPS: $CHIBI_FPS (default 24)."""
import json, os
from paths import p

FPS = int(os.environ.get("CHIBI_FPS", "24"))
VO_OFF = 0.2                                   # narration starts 0.2 s into the film
TAIL = 1.3                                     # seconds held after the last word
WORDS = json.load(open(p("voice", "words.json"))) if os.path.exists(p("voice", "words.json")) else []


def W(word, nth=1):
    """film time of the nth word starting with `word` (case and punctuation ignored).  Cue every action on a word."""
    k = 0
    for w in WORDS:
        if w["w"].lower().strip(".,?!:;\"'").startswith(word.lower()):
            k += 1
            if k == nth:
                return w["s"] + VO_OFF
    raise KeyError(f"word {word!r} (#{nth}) not in the narration")


END = (WORDS[-1]["e"] + VO_OFF + TAIL) if WORDS else 10.0
LAST_FRAME = int(END * FPS)


def frame(t):
    return int(round(t * FPS)) + 1


def check_shots(shots):
    """shots: [(name, start_s), ...] in order.  Prints the frame ranges; asserts they don't overlap."""
    ends = [t for _, t in shots[1:]] + [END]
    for (a, t0), t1 in zip(shots, ends):
        print(f"{a:12s} {t0:6.2f} - {t1:6.2f}  ({t1 - t0:4.2f} s)  frames {frame(t0)}-{frame(t1) - 1}")
        assert t1 > t0, f"shot {a} ends before it starts"
    print("LAST_FRAME", LAST_FRAME)
