"""Laptop screen frames: a simple, light-theme Claude Code chat a 10-year-old can follow.
Paste a link -> "Installing..." -> "Done! I installed ...".  One PNG per film frame -> screen/s_####.png
The repo links are shown with their path blurred (the video doesn't name them).  python screen_ui.py"""
import os, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from timing import W, FPS, LAST_FRAME
from paths import p, find_font

OUT = p("screen")
SW, SH = 1440, 900
BG = (250, 249, 245); INK = (38, 38, 36); DIM = (128, 126, 120); ORANGE = (217, 119, 87); GREEN = (46, 160, 80)
USERBOX = (236, 234, 227); LINK = (40, 110, 200); BAR_BG = (226, 223, 214); CHIP = (232, 244, 235)
_UI, _UIB = find_font("segoeui.ttf", "SF-Pro.ttf", "Helvetica.ttc", "DejaVuSans.ttf"), find_font("segoeuib.ttf", "SF-Pro.ttf", "Helvetica.ttc", "DejaVuSans-Bold.ttf")
F = lambda n, b=False: ImageFont.truetype(_UIB if b else _UI, n)
SYMF = ImageFont.truetype(find_font("seguisym.ttf", "Apple Symbols.ttf", "DejaVuSans.ttf"), 34)
T_BIG, T_MID, T_SMALL = F(36), F(32), F(22)
T_BIG_B = F(36, True)
LH = 58; PAD = 70; TOP = 92
SPIN = "✢✳✶✻✽✻✶✳"


def typed(text, t0, t, seed, speed=0.05):
    rnd = random.Random(seed); tt = t0; n = 0
    for ch in text:
        tt += speed * rnd.uniform(0.55, 1.5) + (0.05 if ch == " " and rnd.random() < 0.3 else 0)
        if tt > t:
            break
        n += 1
    return text[:n], tt


# ---------------------------------------------------------------- what happens when
INSTALL = "install this "
EV = {}
EV["p1"] = W("One") - 0.05                     # starts typing "install this", then pastes the link
EV["p1_paste"] = typed(INSTALL, EV["p1"], 1e9, 1, 0.035)[1] + 0.1
EV["p1_send"] = EV["p1_paste"] + 0.35
EV["r1_done"] = W("Blender", 2) + 0.35
EV["r1_more"] = W("build") - 0.1
EV["p2"] = W("other") - 0.2
EV["p2_paste"] = typed(INSTALL, EV["p2"], 1e9, 2, 0.035)[1] + 0.1
EV["p2_send"] = EV["p2_paste"] + 0.3
EV["r2_done"] = W("script") - 0.45
EV.update({f"chip{i}": W(w) for i, w in enumerate(("script", "voice", "shots", "subtitles"))})
P3 = "make a 30-second video about black holes"
EV["p3"] = W("Install") + 0.05
EV["p3_send"] = typed(P3, EV["p3"], 1e9, 3, 0.04)[1] + 0.12
EV["r3_start"] = W("When") - 0.15
EV["r3_done"] = W("rendered")


def blurred_link(path_len=22):
    """'github.com/' + a blurred path, as an RGBA strip"""
    shown = "github.com/"
    w = int(T_MID.getlength(shown + "x" * path_len)) + 10
    im = Image.new("RGBA", (w, 46), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.text((0, 4), shown, font=T_MID, fill=LINK)
    x = T_MID.getlength(shown)
    sec = Image.new("RGBA", (w - int(x), 46), (0, 0, 0, 0)); ds = ImageDraw.Draw(sec)
    ds.text((0, 4), "mxxxxxxv/xxxxxx-xxxxx", font=T_MID, fill=LINK)
    sec = sec.filter(ImageFilter.GaussianBlur(7))
    im.alpha_composite(sec, (int(x), 0))
    d.line([0, 42, w - 10, 42], fill=LINK + (160,), width=2)
    return im


LINK_IMG = blurred_link()


def bar(d, x, y, w, p, col):
    d.rounded_rectangle([x, y, x + w, y + 16], radius=8, fill=BAR_BG)
    if p > 0.02:
        d.rounded_rectangle([x, y, x + max(16, w * p), y + 16], radius=8, fill=col)


def ease(p):
    p = min(1.0, max(0.0, p)); return p * p * (3 - 2 * p)


def blocks_at(t):
    """list of drawable blocks: (kind, payload, height)"""
    B = []
    spin = SPIN[int(t * 12) % len(SPIN)]
    def user(with_link=True, text=INSTALL):
        B.append(("user", (text, with_link), 92))
    def claude(lines, h=None):
        B.append(("claude", lines, h or (LH * len(lines) + 24)))
    if t >= EV["p1_send"]:
        user()
        if t < EV["r1_done"]:
            p = ease((t - EV["p1_send"]) / (EV["r1_done"] - EV["p1_send"]))
            claude([("spin", spin, "Installing the Blender connection…"), ("bar", p, ORANGE)])
        else:
            L = [("done", "Done! I installed the Blender connection.")]
            if t >= EV["r1_more"]:
                L.append(("text", "Now I can build and move anything in Blender."))
            claude(L)
    if t >= EV["p2_send"]:
        user()
        if t < EV["r2_done"]:
            p = ease((t - EV["p2_send"]) / (EV["r2_done"] - EV["p2_send"]))
            claude([("spin", spin, "Installing the video maker…"), ("bar", p, ORANGE)])
        else:
            chips = [w for i, w in enumerate(("Script", "Voice", "Shots", "Subtitles")) if t >= EV[f"chip{i}"]]
            claude([("done", "Done! I installed the video maker."), ("text", "Now I can make:"), ("chips", chips, None)])
    if t >= EV["p3_send"]:
        B.append(("user", (P3, False), 92))
        if t < EV["r3_start"]:
            claude([("spin", spin, "Making your video…")])
        elif t < EV["r3_done"]:
            p = ease((t - EV["r3_start"]) / (EV["r3_done"] - EV["r3_start"]))
            claude([("spin", spin, f"Rendering your video…  {int(p * 100)}%"), ("bar", p, ORANGE)])
        else:
            claude([("done", "Your video is ready!"), ("file", "video.mp4", None)])
    return B


def input_text(t):
    for t0, paste, send, seed in ((EV["p1"], EV["p1_paste"], EV["p1_send"], 1), (EV["p2"], EV["p2_paste"], EV["p2_send"], 2)):
        if t0 <= t < send:
            s, _ = typed(INSTALL, t0, t, seed, 0.035)
            return s, t >= paste
    if EV["p3"] <= t < EV["p3_send"]:
        return typed(P3, EV["p3"], t, 3, 0.04)[0], False
    return "", False


_scroll = {"v": 0.0, "f": -5}


def draw_block(im, d, kind, payload, y):
    if kind == "user":
        text, link = payload
        w = T_MID.getlength(text) + (LINK_IMG.width if link else 0) + 50
        x0 = SW - PAD - w
        d.rounded_rectangle([x0, y, SW - PAD, y + 70], radius=22, fill=USERBOX)
        d.text((x0 + 25, y + 13), text, font=T_MID, fill=INK)
        if link:
            im.alpha_composite(LINK_IMG, (int(x0 + 25 + T_MID.getlength(text)), int(y + 12)))
    else:
        d.text((PAD, y + 2), "✻", font=SYMF, fill=ORANGE)
        x = PAD + 54; yy = y
        for item in payload:
            k = item[0]
            if k == "spin":
                d.text((x, yy), item[2], font=T_BIG, fill=DIM)
            elif k == "bar":
                bar(d, x, yy + 18, 560, item[1], item[2]); yy -= 20
            elif k == "done":
                d.ellipse([x, yy + 8, x + 34, yy + 42], fill=GREEN)
                d.line([x + 8, yy + 25, x + 15, yy + 33, x + 27, yy + 16], fill=(255, 255, 255), width=4)
                d.text((x + 48, yy), item[1], font=T_BIG_B, fill=INK)
            elif k == "text":
                d.text((x, yy), item[1], font=T_BIG, fill=INK)
            elif k == "chips":
                cx = x
                for c in item[1]:
                    w = T_MID.getlength(c) + 70
                    d.rounded_rectangle([cx, yy + 4, cx + w, yy + 52], radius=24, fill=CHIP, outline=(150, 210, 165), width=2)
                    d.line([cx + 18, yy + 28, cx + 25, yy + 36, cx + 38, yy + 20], fill=GREEN, width=4)   # drawn tick (font lacks one)
                    d.text((cx + 48, yy + 9), c, font=T_MID, fill=GREEN)
                    cx += w + 14
            elif k == "file":
                d.rounded_rectangle([x, yy + 4, x + 300, yy + 60], radius=14, fill=(255, 255, 255), outline=(215, 212, 204), width=2)
                d.polygon([(x + 22, yy + 16), (x + 22, yy + 48), (x + 48, yy + 32)], fill=ORANGE)
                d.text((x + 64, yy + 12), item[1], font=T_MID, fill=INK)
            yy += LH


def render(f):
    t = (f - 1) / FPS
    im = Image.new("RGBA", (SW, SH), BG + (255,)); d = ImageDraw.Draw(im)
    blocks = blocks_at(t)
    gap = 26
    total = sum(h + gap for _, _, h in blocks)
    view = SH - TOP - 150
    target = max(0.0, total - view)
    if _scroll["f"] != f - 1:
        _scroll["v"] = target
    _scroll["v"] += (target - _scroll["v"]) * 0.3; _scroll["f"] = f
    y = TOP + 10 - _scroll["v"]
    if not blocks:
        d.text((SW / 2 - T_BIG_B.getlength("What should we make today?") / 2, SH / 2 - 90), "What should we make today?", font=T_BIG_B, fill=INK)
    for kind, payload, h in blocks:
        if y + h > TOP - 40 and y < SH:
            draw_block(im, d, kind, payload, y)
        y += h + gap
    # top bar
    d.rectangle([0, 0, SW, TOP - 12], fill=(243, 241, 235))
    d.text((PAD, 22), "✻", font=SYMF, fill=ORANGE)
    d.text((PAD + 46, 24), "Claude Code", font=F(30, True), fill=INK)
    d.line([0, TOP - 12, SW, TOP - 12], fill=(225, 222, 214), width=2)
    # message box
    iy = SH - 128
    d.rectangle([0, iy - 16, SW, SH], fill=BG)
    d.rounded_rectangle([PAD, iy, SW - PAD, iy + 84], radius=28, fill=(255, 255, 255), outline=(214, 211, 203), width=2)
    txt, pasted = input_text(t)
    tx = PAD + 32; ty = iy + 20
    if txt or pasted:
        d.text((tx, ty), txt, font=T_MID, fill=INK); tx += T_MID.getlength(txt)
        if pasted:
            im.alpha_composite(LINK_IMG, (int(tx), int(ty - 1))); tx += LINK_IMG.width - 10
    else:
        d.text((tx, ty), "Message Claude Code…", font=T_MID, fill=(165, 162, 155))
    if int(t * 2.2) % 2 == 0 or txt:
        d.rectangle([tx + 2, ty + 6, tx + 5, ty + 42], fill=INK)
    sx = SW - PAD - 64
    d.ellipse([sx, iy + 14, sx + 56, iy + 70], fill=ORANGE if txt else (220, 216, 206))
    d.line([sx + 28, iy + 56, sx + 28, iy + 28], fill=(255, 255, 255), width=5)
    d.line([sx + 17, iy + 38, sx + 28, iy + 27, sx + 39, iy + 38], fill=(255, 255, 255), width=5)
    return im.convert("RGB")


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in range(1, LAST_FRAME + 1):
        render(f).save(os.path.join(OUT, f"s_{f:04d}.png"))
    import json; json.dump(EV, open(os.path.join(OUT, "events.json"), "w"), indent=1)   # read by film.py (Blender has no PIL)
    print("screen frames:", LAST_FRAME)


if __name__ == "__main__":
    main()
