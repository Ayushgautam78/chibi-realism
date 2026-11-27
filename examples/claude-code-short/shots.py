"""Shot list for this example (pure Python: imported by film.py inside Blender and by cues.py)."""
import json, os
from timing import W
from paths import p

SHOTS = [            # (name, start s): each shot runs until the next one starts
    ("hook", 0.0),
    ("room", W("Claude") - 0.15),
    ("trick", W("Here's") - 0.12),
    ("repo1", W("One") - 0.12),
    ("repo2", W("other") - 0.3),            # "The other teaches it..."
    ("oneline", W("Install") - 0.1),
    ("leanback", W("away") - 0.75),
    ("render", W("When") - 0.1),
    ("finale", W("rendered") + 0.05),
]
S = dict(SHOTS)
EV = json.load(open(p("screen", "events.json"))) if os.path.exists(p("screen", "events.json")) else {}   # screen_ui.py timings
