#!/usr/bin/env python3
"""Sample renderer for the dev-horror-ab niche profile.

Composites a planned script into a 9:16 MP4: Flow-generated beat plates (when
present), a code-drawn stick figure and props, command/countdown overlays and
word-aligned captions, over the real edge-tts narration track.

This is a preview renderer for the profile, not an approved B4/B3 production:
it does not run those styles' review ledgers or acceptance gates.
"""
import argparse
import json
import math
import os
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 720, 1280, 30
SKILL_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FONT_DIR = os.path.join(SKILL_ROOT, "assets", "fonts")

BG = (11, 13, 16)
INK = (242, 244, 248)
RED = (226, 59, 59)
AMBER = (242, 166, 59)
GREEN = (63, 224, 138)
TERM_BG = (5, 7, 10)
TERM_FG = (201, 209, 217)
SLATE = (92, 104, 118)

_FONTS = {}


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


def stickman(d, x, foot_y, scale=1.0, arm=0.0, sweat=0, dim=1.0):
    """White single-line figure: hollow head, dot eyes, sweat drops, two arms."""
    ink = tuple(int(c * dim) for c in INK)
    head_y = foot_y - 150 * scale
    head_r = 26 * scale
    d.ellipse([x - head_r, head_y - head_r, x + head_r, head_y + head_r], outline=ink, width=int(5 * scale))
    for dx in (-9, 9):
        d.ellipse([x + dx * scale - 3.2 * scale, head_y - 4 * scale,
                   x + dx * scale + 3.2 * scale, head_y + 2.4 * scale], fill=ink)
    # sweat drops run down the right side of the head, never stacked over it
    for i in range(sweat):
        dx = head_r * (0.85 + 0.28 * i)
        dy = head_y - head_r * 0.45 + i * 13
        d.ellipse([x + dx, dy, x + dx + 6, dy + 13], fill=AMBER)
    limb(d, [(x, head_y + head_r + 6 * scale), (x, foot_y - 62 * scale)], 6 * scale, ink)
    limb(d, [(x, foot_y - 62 * scale), (x - 26 * scale, foot_y)], 6 * scale, ink)
    limb(d, [(x, foot_y - 62 * scale), (x + 26 * scale, foot_y)], 6 * scale, ink)
    sh_y = head_y + head_r + 18 * scale
    elbow = (x + 30 * scale, sh_y + 34 * scale - arm * 26 * scale)
    hand = (x + 54 * scale, sh_y + 58 * scale - arm * 58 * scale)
    limb(d, [(x, sh_y), elbow, hand], 6 * scale, ink)
    limb(d, [(x, sh_y), (x - 30 * scale, sh_y + 34 * scale + arm * 10 * scale)], 6 * scale, ink)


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
    rr(d, box, 14, fill=TERM_BG, outline=accent, width=4)
    d.line([(x0 + 14, y0 + 34), (x1 - 14, y0 + 34)], fill=accent, width=2)
    for i, c in enumerate((RED, AMBER, GREEN)):
        d.ellipse([x0 + 16 + i * 18, y0 + 13, x0 + 26 + i * 18, y0 + 23], fill=c)
    glyph_bars(d, (x0 + 18, y0 + 46, x1 - 18, y1 - 16), rows, seed)
    if crack:
        mid = (x0 + x1) / 2
        d.line([(mid - 18, y0 + 40), (mid + 6, y0 + (y1 - y0) * 0.45), (mid - 12, y1 - 10)], fill=RED, width=5)
    if label:
        f = font("Anton.ttf", 34)
        d.text((x1 - 26, y0 + 40), label, font=f, fill=accent, anchor="ra")


def racks(d, t, count=4, y=760, height=380):
    span = W - 120
    wid = span / count - 18
    for i in range(count):
        x = 60 + i * (wid + 18)
        pulse = 0.45 + 0.55 * abs(math.sin(t * 2.1 + i * 1.3))
        col = tuple(int(c * pulse) for c in RED)
        rr(d, [x, y, x + wid, y + height], 10, fill=(18, 20, 24), outline=col, width=3)
        for row in range(5):
            ry = y + 26 + row * (height - 46) / 5
            d.rounded_rectangle([x + 12, ry, x + wid - 12, ry + 16], radius=4,
                                fill=tuple(int(c * (0.25 + 0.75 * pulse)) for c in RED))


def alerts(d, n, t):
    for i in range(n):
        y = 300 + i * 96 - (t * 30) % 24
        x = 470 + (i % 2) * 26
        rr(d, [x, y, x + 210, y + 74], 10, fill=(26, 12, 12), outline=RED, width=3)
        d.ellipse([x + 16, y + 24, x + 42, y + 50], fill=RED)
        glyph_bars(d, (x + 58, y + 18, x + 196, y + 60), 3, seed=i + 3, color=(220, 190, 190))


def diskbar(d, pct, y=1090):
    x0, x1 = 70, W - 70
    rr(d, [x0, y, x1, y + 34], 17, fill=(20, 22, 26), outline=SLATE, width=2)
    fill_w = (x1 - x0 - 8) * min(pct, 1.0)
    if fill_w > 6:
        col = RED if pct > 0.92 else AMBER if pct > 0.7 else GREEN
        rr(d, [x0 + 4, y + 4, x0 + 4 + fill_w, y + 30], 13, fill=col)


def caption(d, text):
    f = font("Nunito.ttf", 44)
    y = H - 190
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
    top = y - 10
    bottom = y + 48 + (len(lines) - 1) * 56
    d.rounded_rectangle([(W - widest) / 2 - 20, top, (W + widest) / 2 + 20, bottom], radius=12, fill=(0, 0, 0))
    for i, line in enumerate(lines):
        d.text((W / 2, y + 20 + i * 56), line, font=f, fill=INK, anchor="mm")


def command_card(d, label, command, verdict):
    accent = RED if verdict == "trap" else GREEN
    x0, y0, x1, y1 = 60, 150, W - 60, 272
    rr(d, [x0, y0, x1, y1], 16, fill=(8, 10, 13), outline=accent, width=4)
    d.text((x0 + 22, y0 + 18), f"OPCIÓN {label}", font=font("Anton.ttf", 34), fill=accent)
    d.text((x0 + 22, y0 + 62), command, font=font("NotoSans.ttf", 34), fill=TERM_FG)


def countdown(d, digit, t, grow=0.0):
    """Countdown tick. `grow` (0..1) lets a B4 state build across the shot."""
    pulse = (1.0 + 0.12 * math.sin(t * 12)) * (1.0 + 0.30 * grow)
    size = int(300 * pulse)
    f = font("Anton.ttf", size)
    r = 190 * (1.0 + 0.14 * grow)
    d.ellipse([W / 2 - r, 660 - r, W / 2 + r, 660 + r], outline=RED, width=8 + int(6 * grow))
    d.text((W / 2, 660), digit, font=f, fill=RED, anchor="mm")


def vignette(img):
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([-W * 0.25, -H * 0.18, W * 1.25, H * 1.18], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(90))
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    return Image.composite(img, dark, mask)


def plate_for(plates, beat, shot_index):
    path = os.path.join(plates, f"{beat}.png")
    if os.path.exists(path):
        img = Image.open(path).convert("RGB")
        scale = max(W / img.width, H / img.height)
        img = img.resize((int(img.width * scale) + 1, int(img.height * scale) + 1), Image.LANCZOS)
        left = (img.width - W) // 2
        top = (img.height - H) // 2
        return img.crop((left, top, left + W, top + H))
    base = Image.new("RGB", (W, H), BG)
    bd = ImageDraw.Draw(base)
    for i in range(H):
        k = i / H
        bd.line([(0, i), (W, i)], fill=(int(BG[0] + 12 * k), int(BG[1] + 4 * k), int(BG[2] + 6 * k)))
    return base


def draw_shot(img, shot, t, span, plates):
    """One frame of one shot. Caption band starts at y=1080 and stays clear."""
    d = ImageDraw.Draw(img)
    beat = shot["beat"]
    prog = min(1.0, t / max(span, 0.01))
    overlay = shot.get("overlay") or {}
    sweat = {"hook": 3, "pressure": 2, "dilemma": 1, "climax": 3}.get(beat, 1)

    if beat == "hook":
        terminal(d, (80, 300, W - 80, 640), RED, crack=True, rows=6, seed=2)
        stickman(d, W / 2, 1010, 1.55, arm=0.35, sweat=sweat)
        alerts(d, 1, t)
    elif beat == "pressure":
        racks(d, t, count=4, y=610, height=290)
        alerts(d, 2 + int(prog * 2), t)
        stickman(d, 240, 1040, 1.05, arm=0.65, sweat=sweat)
        diskbar(d, 0.92 + 0.08 * prog, y=985)
    elif beat == "dilemma":
        a_focus = overlay.get("label") == "A"
        b_focus = overlay.get("label") == "B"
        terminal(d, (50, 300, 330, 620), RED, crack=True, rows=5, seed=5, label="A")
        terminal(d, (390, 300, W - 50, 620), GREEN, crack=False, rows=5, seed=9, label="B")
        stickman(d, W / 2, 960, 0.95, arm=0.2, sweat=sweat)
        if a_focus:
            d.rectangle([50, 300, 330, 620], outline=RED, width=6)
        if b_focus:
            d.rectangle([390, 300, W - 50, 620], outline=GREEN, width=6)
    else:  # climax
        if overlay.get("kind") == "countdown":
            racks(d, t, count=4, y=900, height=150)
            countdown(d, overlay["digit"], t)
        else:
            good = "B" in (shot.get("caption") or "")
            tint = Image.new("RGB", (W, H), (8, 34, 20) if good else (38, 8, 10))
            img.paste(Image.blend(img, tint, 0.55), (0, 0))
            d = ImageDraw.Draw(img)
            terminal(d, (80, 300, W - 80, 560), GREEN if good else RED, crack=not good, rows=4, seed=11)
            stickman(d, W / 2, 1000, 1.3, arm=0.1, sweat=sweat)

    if overlay.get("kind") == "command":
        command_card(d, overlay["label"], overlay["command"], overlay["verdict"])
    if shot.get("caption"):
        caption(d, shot["caption"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--plan", required=True, help="plan.json from niche-profile.mjs")
    ap.add_argument("--timings", required=True, help="timings.json from edge-tts-narrate.mjs")
    ap.add_argument("--audio", required=True, help="narration.m4a")
    ap.add_argument("--plates", default="", help="directory with <beat>.png Flow plates")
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
        img = vignette(img)
        proc.stdin.write(img.tobytes())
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
