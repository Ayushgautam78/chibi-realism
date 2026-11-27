"""Sound design for this example: every cue sits on a narrated word (W) or a screen event (EV).
(sfx name, start s, clip-in s, length s, peak dB) -- see scripts/assemble.py"""
from timing import W
from shots import SHOTS, S, EV

BEDS = [("room_tone", -31), ("clock", -30)]


def typing(t0, t1, cin=0.3, pk=-7):
    return ("typing", t0, cin, max(0.2, t1 - t0), pk)


# (sfx, start, clip-in, length, peak dB) -- every sound is peak-normalised, so these levels are exact
CUES = [
    typing(0.0, 0.75), ("cloth", 0.75, 0, 0.7, -14), ("cloth", 1.2, 0, 0.8, -13), ("cloth_fold", 2.3, 0, 1.0, -13), ("cloth", 3.0, 0, 0.8, -13),
    ("cloth", S["room"] + 0.3, 0, 0.8, -13), ("desk_pat", W("desk") - 0.05, 0, 0.6, -6), ("lamp_flicker", W("lights") - 0.4, 0, 1.0, -9),
    ("cloth", W("lights") - 0.15, 0, 0.7, -14), ("cloth", W("camera"), 0, 0.7, -14),
    ("seat_shuffle", W("every"), 0, 0.9, -12), ("seat_shuffle", W("every") + 0.55, 0, 0.6, -14),
    ("cloth", S["trick"], 0, 0.8, -14),
    typing(S["repo1"] + 0.05, EV["p1_paste"] - 0.05, 1.0), ("paste_keys", EV["p1_paste"] - 0.08, 0, 0.5, -8),
    ("enter_key", EV["p1_send"] - 0.02, 0, 0.45, -6), ("chime", EV["r1_done"], 0, 0.9, -15),
    typing(S["repo2"] + 0.1, EV["p2_paste"] - 0.05, 1.8), ("paste_keys", EV["p2_paste"] - 0.08, 0, 0.5, -8),
    ("enter_key", EV["p2_send"] - 0.02, 0, 0.45, -6), ("chime", EV["r2_done"], 0, 0.9, -16),
    typing(S["oneline"] + 0.12, EV["p3_send"] - 0.25, 2.2, -6), ("enter_key", EV["p3_send"] - 0.02, 0, 0.45, -4),
    ("chair_creak", S["leanback"] + 0.25, 0, 1.4, -9), ("cloth", S["leanback"] + 0.3, 0, 0.8, -13),
    ("seat_shuffle", S["render"], 0, 0.8, -13), ("chime", EV["r3_done"], 0, 1.0, -9),
    ("cloth", S["finale"] + 0.1, 0, 0.8, -13),
] + [("whoosh", t - 0.12, 0, 0.45, -27) for sid, t in SHOTS[1:]]
