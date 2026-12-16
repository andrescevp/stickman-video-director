#!/usr/bin/env python3
"""Sample renderer for the dev-horror-ab niche profile.

Art direction follows the approved reference: deep teal-black room, heavy
charcoal window frame, mustard hooded figure whose pale mask-face melts at the
chin, thick black ink, halftone stipple and heavy film grain.

Composites a planned script into a 9:16 MP4: beat plates (when present), the
code-drawn figure and props, command/countdown overlays, word-aligned captions
and the real narration track.

This is a preview renderer for the profile, not an approved B4/B3 production:
it does not run those styles' review ledgers or acceptance gates.
"""
import argparse
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 720, 1280, 30
SKILL_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FONT_DIR = os.path.join(SKILL_ROOT, "assets", "fonts")

BG = (22, 38, 42)
BG_DEEP = (14, 26, 28)
FRAME = (26, 26, 26)
FRAME_HL = (58, 58, 58)
HOOD = (200, 155, 60)
HOOD_SH = (138, 106, 42)
HOOD_HL = (232, 197, 106)
FACE = (217, 217, 217)
HOLE = (26, 26, 26)
INK = (240, 240, 240)
GREY = (128, 128, 128)
RED = (196, 54, 46)
AMBER = (226, 150, 46)
GREEN = (72, 176, 116)
TERM_BG = (12, 20, 22)
TERM_FG = (176, 190, 190)
SLATE = (92, 104, 118)

_FONTS = {}
_RNG = np.random.default_rng(7)


def font(name, size):
    key = (name, size)
    if key not in _FONTS:
        _FONTS[key] = ImageFont.truetype(os.path.join(FONT_DIR, name), size)
    return _FONTS[key]


def rr(d, box, r, fill=None, outline=None, width=3):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def limb(d, pts, width, fill):
    d.line(pts, fill=fill, width=int(width), joint="curve")
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2], fill=fill)


def room(d):
    """Teal-black room: vertical gradient plus faint tree silhouettes outside."""
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(BG_DEEP[0] + (BG[0] - BG_DEEP[0]) * k),
                                       int(BG_DEEP[1] + (BG[1] - BG_DEEP[1]) * k),
                                       int(BG_DEEP[2] + (BG[2] - BG_DEEP[2]) * k)))
    for i, x in enumerate((40, 120, 640, 690)):
        top = 120 + (i * 37) % 90
        d.polygon([(x - 26, 520), (x, top), (x + 26, 520)], fill=BG_DEEP)


def window(d, box=(26, 90, W - 26, 1010)):
    """Heavy double-hung window: thick frame, meeting rail, sill, edge light."""
    x0, y0, x1, y1 = box
    d.rectangle([x0, y0, x1, y1], outline=FRAME, width=22)
    d.rectangle([x0 + 4, y0 + 4, x1 - 4, y0 + 9], fill=FRAME_HL)
    d.rectangle([x0 + 4, y0 + 4, x0 + 9, y1 - 4], fill=FRAME_HL)
    mid = y0 + (y1 - y0) * 0.52
    d.rectangle([x0, mid - 13, x1, mid + 13], fill=FRAME)
    d.rectangle([x0 + 6, mid - 13, x1 - 6, mid - 9], fill=FRAME_HL)
    d.rectangle([x0 - 16, y1, x1 + 16, y1 + 26], fill=FRAME)
    d.rectangle([x0 - 16, y1, x1 + 16, y1 + 5], fill=FRAME_HL)


def hooded_figure(d, x, foot_y, scale=1.0, arm=0.0, melt=None, sweat=0, dim=1.0):
    """Mustard hoodie, hood up, pale mask face melting at the chin.

    `melt` (0..1) lengthens the drips; `sweat` is accepted for compatibility and
    maps onto the same tension. `arm` (0..1) lifts the near arm.
    """
    s = scale
    if melt is None:
        melt = min(1.0, 0.25 + 0.25 * sweat)
    hood = tuple(int(c * dim) for c in HOOD)
    hood_sh = tuple(int(c * dim) for c in HOOD_SH)
    hood_hl = tuple(int(c * dim) for c in HOOD_HL)
    face = tuple(int(c * dim) for c in FACE)
    ink = max(2, int(5 * s))

    torso = [(x - 46 * s, foot_y), (x - 40 * s, foot_y - 96 * s), (x - 26 * s, foot_y - 122 * s),
             (x + 26 * s, foot_y - 122 * s), (x + 40 * s, foot_y - 96 * s), (x + 46 * s, foot_y)]
    d.polygon(torso, fill=hood, outline=HOLE, width=ink)
    d.polygon([(x - 40 * s, foot_y - 96 * s), (x - 26 * s, foot_y - 122 * s),
               (x - 6 * s, foot_y - 122 * s), (x - 20 * s, foot_y - 96 * s)], fill=hood_sh)
    d.line([(x + 8 * s, foot_y - 118 * s), (x + 16 * s, foot_y - 62 * s)], fill=HOOD_SH, width=max(2, int(3 * s)))
    d.polygon([(x + 30 * s, foot_y - 100 * s), (x + 40 * s, foot_y - 96 * s),
               (x + 44 * s, foot_y - 40 * s), (x + 34 * s, foot_y - 44 * s)], fill=hood_hl)

    d.ellipse([x - 44 * s, foot_y - 196 * s, x + 44 * s, foot_y - 108 * s], fill=hood, outline=HOLE, width=ink)
    d.pieslice([x - 38 * s, foot_y - 190 * s, x + 38 * s, foot_y - 112 * s], 200, 340, fill=hood_sh)

    fy0, fy1 = foot_y - 180 * s, foot_y - 124 * s
    d.rounded_rectangle([x - 27 * s, fy0, x + 27 * s, fy1], radius=20 * s, fill=face, outline=HOLE,
                        width=max(2, int(3 * s)))
    for ex in (-12, 12):
        d.ellipse([x + ex * s - 7 * s, foot_y - 166 * s, x + ex * s + 7 * s, foot_y - 148 * s], fill=HOLE)
    d.rounded_rectangle([x - 7 * s, foot_y - 140 * s, x + 7 * s, foot_y - 134 * s], radius=3 * s, fill=HOLE)

    # the melt: viscous drips off the chin, the only organic edge in frame
    for i, dx in enumerate((-19, -6, 8, 20)):
        length = (8 + 26 * melt + (i * 5) % 9) * s
        top = fy1 - 4 * s
        limb(d, [(x + dx * s, top), (x + dx * s, top + length)], 11 * s, face)
        d.ellipse([x + dx * s - 6 * s, top + length - 7 * s, x + dx * s + 6 * s, top + length + 7 * s], fill=face)
    d.ellipse([x - 4 * s, fy1 - 2 * s, x + 4 * s, fy1 + (10 + 14 * melt) * s], fill=face)

    sh = (x + 34 * s, foot_y - 104 * s)
    elbow = (x + (50 + 8 * arm) * s, foot_y - (74 - 26 * arm) * s)
    hand = (x + (58 + 16 * arm) * s, foot_y - (40 - 56 * arm) * s)
    limb(d, [sh, elbow, hand], 17 * s, hood)
    limb(d, [sh, elbow, hand], 9 * s, hood_hl)
    d.ellipse([hand[0] - 8 * s, hand[1] - 8 * s, hand[0] + 8 * s, hand[1] + 8 * s], fill=face,
              outline=HOLE, width=max(2, int(2 * s)))


stickman = hooded_figure  # b4_project.py builds on the same entry point


def glyph_bars(d, box, rows, seed, color=TERM_FG, alpha=1.0):
    x0, y0, x1, y1 = box
    c = tuple(int(v * alpha) for v in color)
    step = (y1 - y0) / max(rows, 1)
    for i in range(rows):
        rnd = (seed * 37 + i * 61) % 100
        width = (x1 - x0) * (0.22 + (rnd % 55) / 100.0)
        y = y0 + i * step + step * 0.34
        d.rounded_rectangle([x0, y, x0 + width, y + max(4, step * 0.28)], radius=3, fill=c)


def terminal(d, box, accent, crack=False, rows=7, seed=1, label=None):
    x0, y0, x1, y1 = box
    rr(d, box, 10, fill=TERM_BG, outline=FRAME, width=12)
    rr(d, box, 10, fill=None, outline=accent, width=4)
    d.line([(x0 + 14, y0 + 34), (x1 - 14, y0 + 34)], fill=accent, width=2)
    for i, c in enumerate((RED, AMBER, GREEN)):
        d.ellipse([x0 + 16 + i * 18, y0 + 13, x0 + 26 + i * 18, y0 + 23], fill=c)
    glyph_bars(d, (x0 + 18, y0 + 46, x1 - 18, y1 - 16), rows, seed)
    if crack:
        mid = (x0 + x1) / 2
        d.line([(mid - 18, y0 + 40), (mid + 6, y0 + (y1 - y0) * 0.45), (mid - 12, y1 - 10)], fill=RED, width=6)
    if label:
        d.text((x1 - 26, y0 + 40), label, font=font("Anton.ttf", 34), fill=accent, anchor="ra")


def racks(d, t, count=4, y=760, height=380):
    span = W - 120
    wid = span / count - 18
    for i in range(count):
        x = 60 + i * (wid + 18)
        pulse = 0.45 + 0.55 * abs(math.sin(t * 2.1 + i * 1.3))
        rr(d, [x, y, x + wid, y + height], 6, fill=(16, 24, 26), outline=FRAME, width=8)
        for row in range(5):
            ry = y + 26 + row * (height - 46) / 5
            d.rounded_rectangle([x + 12, ry, x + wid - 12, ry + 16], radius=4,
                                fill=tuple(int(c * (0.25 + 0.75 * pulse)) for c in RED))


def alerts(d, n, t):
    for i in range(n):
        y = 300 + i * 96 - (t * 30) % 24
        x = 470 + (i % 2) * 26
        rr(d, [x, y, x + 210, y + 74], 6, fill=(30, 18, 16), outline=RED, width=4)
        d.ellipse([x + 16, y + 24, x + 42, y + 50], fill=RED)
        glyph_bars(d, (x + 58, y + 18, x + 196, y + 60), 3, seed=i + 3, color=(214, 176, 170))


def diskbar(d, pct, y=1090):
    x0, x1 = 70, W - 70
    rr(d, [x0, y, x1, y + 34], 6, fill=(16, 24, 26), outline=FRAME, width=4)
    fill_w = (x1 - x0 - 8) * min(pct, 1.0)
    if fill_w > 6:
        col = RED if pct > 0.92 else AMBER if pct > 0.7 else GREEN
        rr(d, [x0 + 4, y + 4, x0 + 4 + fill_w, y + 30], 4, fill=col)


CAP_TOP = int(H * 0.63)  # captions live at 63% of the height: the bottom 25% is platform UI


def caption(d, text):
    f = font("ArchivoBlack.ttf", 40)
    y = CAP_TOP
    lines, cur = [], ""
    for word in text.split():
        probe = (cur + " " + word).strip()
        if d.textlength(probe, font=f) > W - 130:
            lines.append(cur)
            cur = word
        else:
            cur = probe
    lines.append(cur)
    lines = lines[-2:]
    widest = max(d.textlength(line, font=f) for line in lines)
    d.rectangle([(W - widest) / 2 - 20, y - 12, (W + widest) / 2 + 20,
                 y + 44 + (len(lines) - 1) * 52], fill=(6, 10, 11))
    for i, line in enumerate(lines):
        d.text((W / 2, y + 18 + i * 52), line, font=f, fill=INK, anchor="mm")


def command_card(d, label, command, verdict):
    accent = INK if verdict == "neutral" else RED if verdict == "trap" else GREEN
    x0, y0, x1, y1 = 60, 150, W - 60, 272
    rr(d, [x0, y0, x1, y1], 8, fill=(10, 16, 18), outline=accent, width=6)
    d.text((x0 + 22, y0 + 14), f"OPCIÓN {label}", font=font("Anton.ttf", 34), fill=accent)
    d.text((x0 + 22, y0 + 62), command, font=font("NotoSans.ttf", 34), fill=INK)


def countdown(d, digit, t, grow=0.0):
    """Countdown tick. `grow` (0..1) lets a B4 state build across the shot."""
    pulse = (1.0 + 0.12 * math.sin(t * 12)) * (1.0 + 0.30 * grow)
    r = 180 * (1.0 + 0.14 * grow)
    cy = 620
    d.ellipse([W / 2 - r, cy - r, W / 2 + r, cy + r], outline=RED, width=8 + int(6 * grow))
    d.text((W / 2, cy), digit, font=font("Anton.ttf", int(290 * pulse)), fill=RED, anchor="mm")


def vignette(img):
    """Vignette, halftone stipple in the mid-tones, then heavy film grain."""
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse([-W * 0.25, -H * 0.18, W * 1.25, H * 1.18], fill=255)
    img = Image.composite(img, Image.new("RGB", (W, H), (0, 0, 0)), mask.filter(ImageFilter.GaussianBlur(90)))

    arr = np.asarray(img).astype(np.int16)
    ys, xs = np.mgrid[0:H:3, 0:W:3]
    lum = arr[ys, xs].mean(axis=2) / 255.0
    weight = (1.0 - np.abs(lum - 0.5) * 2.0).clip(0, 1)
    keep = _RNG.random(weight.shape) < weight * 0.22
    arr[ys[keep], xs[keep]] = (arr[ys[keep], xs[keep]] * 0.55).astype(np.int16)
    arr = np.clip(arr + _RNG.normal(0, 9, (H, W, 1)), 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def plate_for(plates, beat, shot_index):
    path = os.path.join(plates, f"{beat}.png") if plates else ""
    if path and os.path.exists(path):
        img = Image.open(path).convert("RGB")
        scale = max(W / img.width, H / img.height)
        img = img.resize((int(img.width * scale) + 1, int(img.height * scale) + 1), Image.LANCZOS)
        left, top = (img.width - W) // 2, (img.height - H) // 2
        return img.crop((left, top, left + W, top + H))
    base = Image.new("RGB", (W, H), BG)
    room(ImageDraw.Draw(base))
    return base


def draw_shot(img, shot, t, span, plates):
    """One frame of one shot. Caption band starts at y=1080 and stays clear."""
    d = ImageDraw.Draw(img)
    beat = shot["beat"]
    prog = min(1.0, t / max(span, 0.01))
    overlay = shot.get("overlay") or {}
    melt = {"hook": 0.75, "pressure": 0.5, "dilemma": 0.3, "climax": 1.0}.get(beat, 0.4)

    if beat == "hook":
        window(d)
        terminal(d, (80, 240, W - 80, 600), RED, crack=True, rows=6, seed=2)
        alerts(d, 1, t)
        hooded_figure(d, W / 2, 1240, 1.35, arm=0.35, melt=melt)
    elif beat == "pressure":
        window(d)
        racks(d, t, count=4, y=520, height=240)
        alerts(d, 2 + int(prog * 2), t)
        # props first, figure last: no UI bar ever crosses the character
        diskbar(d, 0.92 + 0.08 * prog, y=760)
        hooded_figure(d, 250, 1240, 1.0, arm=0.65, melt=melt)
    elif beat == "dilemma":
        window(d)
        # Neutral on purpose: both options carry the same pale frame, no red, no
        # green, no crack. The picture must not tell the viewer which one is wrong.
        a_focus = overlay.get("label") == "A"
        b_focus = overlay.get("label") == "B"
        terminal(d, (50, 260, 330, 640), INK, crack=False, rows=5, seed=5, label="A")
        terminal(d, (390, 260, W - 50, 640), INK, crack=False, rows=5, seed=9, label="B")
        hooded_figure(d, W / 2, 1240, 0.95, arm=0.2, melt=melt)
        if a_focus:
            d.rectangle([50, 260, 330, 640], outline=AMBER, width=6)
        if b_focus:
            d.rectangle([390, 260, W - 50, 640], outline=AMBER, width=6)
    elif beat == "countdown":
        window(d)
        racks(d, t, count=4, y=900, height=150)
        if overlay.get("kind") == "countdown":
            countdown(d, overlay["digit"], t)
        else:
            # the line that sets the clock, before the first tick
            hooded_figure(d, W / 2, 1240, 1.2, arm=0.5, melt=1.0)
    else:  # reveal: the only beat allowed to use red and green
        window(d)
        # The planner stamps the state and keeps it sticky: once the win starts,
        # every later line, closing question included, stays green.
        good = shot.get("color_state") == "reveal_win"
        tint = Image.new("RGB", (W, H), (10, 34, 26) if good else (40, 12, 12))
        img.paste(Image.blend(img, tint, 0.5), (0, 0))
        d = ImageDraw.Draw(img)
        terminal(d, (80, 240, W - 80, 560), GREEN if good else RED, crack=not good, rows=4, seed=11)
        hooded_figure(d, W / 2, 1240, 1.15, arm=0.1, melt=0.15 if good else 1.0)

    if overlay.get("kind") == "command":
        neutral = beat in ("dilemma", "countdown")
        command_card(d, overlay["label"], overlay["command"], "neutral" if neutral else overlay["verdict"])
    if shot.get("caption"):
        caption(d, shot["caption"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--plan", required=True, help="plan.json from niche-profile.mjs")
    ap.add_argument("--timings", required=True, help="timings.json from edge-tts-narrate.mjs")
    ap.add_argument("--audio", required=True, help="narration.m4a")
    ap.add_argument("--plates", default="", help="directory with <beat>.png plates")
    ap.add_argument("--out", required=True)
    ap.add_argument("--crf", default="18")
    a = ap.parse_args()

    plan = json.load(open(a.plan))
    timings = json.load(open(a.timings))
    bounds = {s["shot"]: (s["start"], s["end"]) for s in timings["shots"]}
    duration = float(timings["duration"])

    shots = []
    for s in plan["shots"]:
        start, end = bounds.get(s["index"], (s["start"], s["end"]))
        shots.append({**s, "start": start, "end": end})

    print(f"shots {len(shots)} | duration {duration:.2f}s | plates {a.plates or 'procedural'}")
    silent = os.path.join(os.path.dirname(os.path.abspath(a.out)), "_silent.mp4")
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pixel_format", "rgb24",
         "-video_size", f"{W}x{H}", "-framerate", str(FPS), "-i", "pipe:0",
         "-an", "-c:v", "libx264", "-preset", "medium", "-crf", a.crf, "-pix_fmt", "yuv420p", silent],
        stdin=subprocess.PIPE)

    total = int(math.ceil(duration * FPS))
    si = 0
    for f in range(total):
        t = f / FPS
        while si + 1 < len(shots) and t >= shots[si]["end"]:
            si += 1
        shot = shots[si]
        span = max(0.1, shot["end"] - shot["start"])
        img = plate_for(a.plates, shot["beat"], shot["index"]).copy()
        draw_shot(img, shot, max(0.0, t - shot["start"]), span, a.plates)
        proc.stdin.write(vignette(img).tobytes())
        if f % 300 == 0:
            print(f"  frame {f}/{total}", flush=True)

    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg encode failed")

    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", a.audio,
                    "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", a.out], check=True)
    os.remove(silent)
    print("OK", a.out)


if __name__ == "__main__":
    main()
