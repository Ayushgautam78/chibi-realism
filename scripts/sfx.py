"""Realistic Foley from the ElevenLabs sound-effects API -> <project>/sfx/<name>.mp3 (existing files are skipped).

  python sfx.py                          the whole built-in library below
  python sfx.py typing chime             just these
  python sfx.py my_sound "prompt" 1.5    a new sound: name, description, seconds

Describe sounds as close, clean recordings ('close Foley, clean, no music'): that is what makes them crisp."""
import json, os, sys, urllib.request
from paths import p, env_key

LIB = {
    # indoor / desk
    "typing": ("close-up recording of fast typing on a laptop keyboard, crisp clear individual key clicks, quiet room, no music", 4.0),
    "enter_key": ("a single firm press of the Enter key on a modern laptop keyboard, close and crisp", 0.6),
    "paste_keys": ("two quick laptop key presses, control and V, close and crisp", 0.6),
    "desk_pat": ("two hands pat a wooden desk twice, close Foley, clean", 0.8),
    "chair_creak": ("office chair creaks as a person leans back into it, close, clear, quiet room", 1.5),
    "seat_shuffle": ("person shifts in a padded office chair, soft creak and fabric, close", 1.0),
    "lamp_flicker": ("desk lamp switch clicks off and on quickly, bulb buzz flickers, close", 1.2),
    "room_tone": ("quiet bedroom at night, soft laptop fan hum, very faint distant city ambience, steady, no music", 10.0),
    "clock": ("wall clock ticking slowly in a quiet room, close, clear", 6.0),
    # body
    "cloth": ("cotton hoodie fabric rustle from a quick arm movement, close Foley, clean", 1.0),
    "cloth_fold": ("person folds arms, soft cotton clothing rustle, close Foley, clean", 1.2),
    "steps_grass": ("light footsteps walking on grass, close Foley, clean, no music", 3.0),
    "steps_stone": ("light sneaker footsteps on a stone path, close Foley, clean", 3.0),
    "steps_pavement": ("sneaker footsteps on a city pavement, close, clean", 3.0),
    "jump_land": ("small person jumps and lands on the ground, close Foley", 1.0),
    # outdoor beds
    "mountain_wind": ("gentle mountain breeze, distant birds, open valley ambience, no music", 10.0),
    "forest_amb": ("calm forest ambience, birdsong, leaves rustling, no music", 10.0),
    "street_amb": ("small town street ambience by day, distant cars, people far away, no music", 10.0),
    "night_amb": ("quiet night outdoors, crickets, faint distant traffic, no music", 10.0),
    # ui / transitions
    "chime": ("soft pleasant modern app notification chime, short, clean", 1.0),
    "whoosh": ("very soft short air whoosh for a camera cut, subtle, clean", 0.6),
    "pop": ("soft cartoon pop as an object appears, clean, short", 0.5),
}


def gen(name, text, dur):
    dst = p("sfx", name + ".mp3")
    if os.path.exists(dst):
        return
    os.makedirs(p("sfx"), exist_ok=True)
    body = json.dumps({"text": text, "duration_seconds": dur, "prompt_influence": 0.6}).encode()
    req = urllib.request.Request("https://api.elevenlabs.io/v1/sound-generation?output_format=mp3_44100_128", data=body,
                                 headers={"xi-api-key": env_key(), "Content-Type": "application/json"})
    data = urllib.request.urlopen(req, timeout=180).read()
    open(dst + ".part", "wb").write(data); os.replace(dst + ".part", dst)
    print("made", name, len(data) // 1024, "KB")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] not in LIB:
        gen(a[0], a[1], float(a[2]))
    else:
        for n in (a or LIB):
            gen(n, *LIB[n])
