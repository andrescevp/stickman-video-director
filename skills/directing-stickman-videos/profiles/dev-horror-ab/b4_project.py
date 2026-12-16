#!/usr/bin/env python3
"""Build a B4 (Survival Thriller) autopilot project from a dev-horror-ab plan.

Emits per-shot before/after art on the 1280-wide design plane and a
project.json that satisfies the B4 contract: three-second shots, one
picture_motion entry per shot, the portrait opening preset, timed captions,
native-rate narration with an explicit voice override, ambience, music and SFX.

Art is drawn at output size and upscaled to the design plane, so the renderer
brings it back to 720x1280 without resampling loss.
"""
import argparse
import json
import math
import os
import subprocess
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render as art  # noqa: E402  (same drawing primitives as the sample renderer)

DESIGN_W = 1280
OUT_W, OUT_H = 720, 1280
DESIGN_H = DESIGN_W * OUT_H / OUT_W


def state_art(shot, phase, plates):
    """One art state for a shot. phase is 'before' or 'after'.

    The shot index feeds the seeds so no two shots share identical art: B4
    rejects reused picture content across shots, and each sentence needs its own
    visible state change.
    """
    img = art.plate_for(plates, shot["beat"], shot["index"]).copy()
    d = ImageDraw.Draw(img)
    beat = shot["beat"]
    overlay = shot.get("overlay") or {}
    p = {"before": 0.0, "mid": 0.5, "after": 1.0}[phase]
    after = phase == "after"
    k = shot["index"]

    if beat == "hook":
        art.terminal(d, (80, 300, OUT_W - 80, 640), art.RED, crack=after, rows=6, seed=2 + k)
        art.stickman(d, OUT_W / 2, 1010, 1.55, arm=0.35 + 0.04 * (k % 3) + 0.25 * p, sweat=3)
        if p > 0:
            art.diskbar(d, 0.94 + 0.06 * p, y=930)
            for i in range(1 + int(round(2 * p))):
                y = 700 + i * 74
                art.rr(d, [470, y, 660, y + 62], 10, fill=(26, 12, 12), outline=art.RED, width=3)
                art.glyph_bars(d, (486, y + 10, 644, y + 52), 3, seed=20 + i, color=(226, 150, 150))
        if False:
            # Visible change inside the portrait picture band (below the title, above captions):
            # the disk bar fills to the edge and three alerts stack beside the figure.
            art.diskbar(d, 1.0, y=930)
            for i in range(3):
                y = 700 + i * 74
                art.rr(d, [470, y, 660, y + 62], 10, fill=(26, 12, 12), outline=art.RED, width=3)
                art.glyph_bars(d, (486, y + 10, 644, y + 52), 3, seed=20 + i, color=(226, 150, 150))
    elif beat == "pressure":
        art.racks(d, 0.4 * (k % 5) + 0.6 * p, count=4, y=610, height=290)
        art.alerts(d, 1 + (k % 3) + int(round(2 * p)), 0.0)
        art.stickman(d, 240, 1040, 1.05, arm=0.3 + 0.06 * (k % 4) + 0.3 * p, sweat=2)
        art.diskbar(d, 0.90 + 0.02 * (k % 4) + 0.07 * p, y=985)
    elif beat == "dilemma":
        label = overlay.get("label")
        rows = 4 + int(round(2 * p))
        art.terminal(d, (50, 300, 330, 620), art.RED, crack=True, rows=rows, seed=5 + k + int(7 * p), label="A")
        art.terminal(d, (390, 300, OUT_W - 50, 620), art.GREEN, crack=False, rows=rows, seed=9 + k + int(7 * p), label="B")
        if p > 0:
            # A band that grows with the state so mid differs from both ends.
            accent = art.RED if label == "A" else art.GREEN if label == "B" else art.AMBER
            d.rounded_rectangle([50, 296, 50 + (OUT_W - 100) * p, 372], radius=12, fill=accent)
            d.rectangle([50, 620, 50 + (OUT_W - 100) * p, 640], fill=accent)
        art.stickman(d, OUT_W / 2, 960, 0.95, arm=0.15 + 0.05 * (k % 3) + 0.3 * p, sweat=1)
        if p > 0 and label:
            box = [50, 300, 330, 620] if label == "A" else [390, 300, OUT_W - 50, 620]
            d.rectangle(box, outline=art.RED if label == "A" else art.GREEN, width=max(2, int(8 * p)))
    else:  # climax
        if overlay.get("kind") == "countdown":
            art.racks(d, 0.5 * (k % 4) + p, count=4, y=900, height=150)
            art.countdown(d, overlay["digit"], 0.0, grow=p)
        else:
            good = "B" in (shot.get("caption") or "")
            tint = Image.new("RGB", (OUT_W, OUT_H), (8, 34, 20) if good else (38, 8, 10))
            img.paste(Image.blend(img, tint, 0.55), (0, 0))
            d = ImageDraw.Draw(img)
            accent = art.GREEN if good else art.RED
            art.terminal(d, (80, 300, OUT_W - 80, 560), accent, crack=not good, rows=4, seed=11 + k)
            if p > 0:
                d.rounded_rectangle([100, 470, 100 + (OUT_W - 200) * p, 545], radius=10, fill=accent)
            art.stickman(d, OUT_W / 2, 1000, 1.3, arm=0.1 + 0.08 * (k % 3) + 0.4 * p, sweat=3)

    if overlay.get("kind") == "command":
        art.command_card(d, overlay["label"], overlay["command"], overlay["verdict"])
    img = art.vignette(img)
    return img.resize((DESIGN_W, int(round(DESIGN_H))), Image.LANCZOS)


def evidence_times(start, dur, t_mid, t_after, fade_mid, fade_after):
    """Absolute before/mid/after/hold times that stay inside the shot and keep
    B4's 0.16 s readable hold after the state change."""
    hold = start + dur - 0.05
    after = start + t_after + fade_after + 0.03
    if hold - after < 0.18:
        after = hold - 0.18
    mid = min(start + t_mid + fade_mid + 0.03, after - 0.16)
    before = min(start + max(0.05, t_mid * 0.35), mid - 0.10)
    return {"before": round(before, 3), "mid": round(mid, 3),
            "after": round(after, 3), "hold": round(hold, 3)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--timings", required=True)
    ap.add_argument("--audio", required=True, help="narration.wav (project-relative copy is made)")
    ap.add_argument("--project", required=True)
    ap.add_argument("--plates", default="")
    ap.add_argument("--limit", type=int, default=0, help="only author the first N body shots (validation probes)")
    a = ap.parse_args()

    plan = json.load(open(a.plan))
    timings = json.load(open(a.timings))
    bounds = {s["shot"]: (s["start"], s["end"]) for s in timings["shots"]}
    total = float(timings["duration"])

    shots_in = plan["shots"]
    if a.limit:
        shots_in = shots_in[:a.limit]
    proj = os.path.abspath(a.project)
    artdir = os.path.join(proj, "art")
    os.makedirs(artdir, exist_ok=True)

    # art per shot
    for s in shots_in:
        for phase in ("before", "mid", "after"):
            path = os.path.join(artdir, f"shot-{s['index']:02d}-{phase}.png")
            if not os.path.exists(path):
                state_art(s, phase, a.plates).save(path)

    # Use the probed narration length, floored, so the bed covers rangeEnd and
    # never overshoots the runtime's own duration by a rounding tick.
    probe = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                  "-of", "default=nw=1:nk=1", a.audio],
                                 capture_output=True, text=True).stdout.strip())
    end = math.floor(probe * 100) / 100 if not a.limit else bounds[shots_in[-1]["index"]][1]

    # The hook beat becomes the B4 opening: one shot, authored by makeB4Opening.
    hook = [s for s in shots_in if s["beat"] == "hook"]
    body = [s for s in shots_in if s["beat"] != "hook"]
    opening_recipe = None
    if hook:
        hook_end = bounds[hook[-1]["index"]][1]
        opening_recipe = {
            "setup": "PRODUCCIÓN", "payoff": "DISCO LLENO", "payoffLines": ["DISCO", "LLENO"],
            "lineSizes": [242, 162],
            "before": f"art/shot-{hook[0]['index']:02d}-before.png",
            "after": f"art/shot-{hook[-1]['index']:02d}-after.png",
            "meaning": "Production has no disk left and the payments service stops writing.",
            "width": OUT_W, "height": OUT_H, "duration": round(hook_end, 3),
        }

    shots, picture = [], []
    seq = ([{"index": hook[0]["index"], "beat": "hook", "caption": hook[0]["caption"],
             "overlay": None, "_opening": True, "_start": bounds[hook[0]["index"]][0],
             "_end": bounds[hook[-1]["index"]][1]}] if hook else []) + body
    for i, s in enumerate(seq):
        if s.get("_opening"):
            shots.append(None)  # filled from the helper below
            picture.append({"shot": i, "kind": "state_reveal",
                            "intent": "The opening's disk-full state becomes visible",
                            "before": "The terminal looks intact", "after": "The terminal is cracked and red",
                            "layer_ids": ["hook-before", "hook-after"],
                            "region": {"x": 80, "y": 760, "w": 1120, "h": 1000},
                            "times": {"before": round(s["_start"] + 0.4, 3), "mid": round(s["_start"] + 0.8, 3),
                                      "after": round(s["_start"] + 1.2, 3), "hold": round(s["_end"] - 0.15, 3)}})
            continue
        start, stop = bounds[s["index"]]
        if a.limit and i == len(seq) - 1:
            stop = min(stop, start + 2.9)
        dur = round(stop - start, 3)
        t_mid, t_after = round(dur * 0.30, 3), round(dur * 0.58, 3)
        fade_mid = round(min(0.30, max(0.14, (t_after - t_mid) * 0.9)), 3)
        fade_after = round(min(0.30, max(0.14, (dur - t_after) * 0.9)), 3)
        layers = [
            {"id": f"s{s['index']}-before", "type": "image",
             "path": f"art/shot-{s['index']:02d}-before.png", "x": 0, "y": 0, "w": 1280, "h": DESIGN_H},
            {"id": f"s{s['index']}-mid", "type": "image",
             "path": f"art/shot-{s['index']:02d}-mid.png", "x": 0, "y": 0, "w": 1280, "h": DESIGN_H,
             "from": t_mid, "keys": [{"t": t_mid, "alpha": 0}, {"t": round(t_mid + fade_mid, 3), "alpha": 1}]},
            {"id": f"s{s['index']}-after", "type": "image",
             "path": f"art/shot-{s['index']:02d}-after.png", "x": 0, "y": 0, "w": 1280, "h": DESIGN_H,
             "from": t_after, "keys": [{"t": t_after, "alpha": 0}, {"t": round(t_after + fade_after, 3), "alpha": 1}]},
        ]
        shots.append({"start": round(start, 3), "end": round(stop, 3), "layers": layers})
        picture.append({
            "shot": i, "kind": "state_reveal",
            "intent": f"Beat {s['beat']}: {s['caption']}",
            "before": f"{s['beat']} state before the beat lands",
            "after": f"{s['beat']} state after the beat lands",
            "layer_ids": [f"s{s['index']}-before", f"s{s['index']}-mid", f"s{s['index']}-after"],
            "region": {"x": 30, "y": 500, "w": 1220, "h": 1700},
            "times": evidence_times(start, dur, t_mid, t_after, fade_mid, fade_after),
        })

    caps = [{"start": round(c["start"], 3), "end": round(c["end"], 3), "text": c["text"]}
            for c in timings["captions"]]

    # Sound bed and cues: server-room hum, tense bed, error hit and countdown ticks.
    lib = os.path.join(HERE, "..", "..", "assets", "b-audio-library", "audio")
    lib = os.path.abspath(lib)
    snd = os.path.join(proj, "sound")
    os.makedirs(snd, exist_ok=True)
    sources = {
        "ambience.wav": os.path.join(lib, "the-shop", "TheShopCollection_convenience_store_drinks_fridge_drone.wav"),
        "music.mp3": os.path.join(lib, "music", "bgm-cipher.mp3"),
        "tick.ogg": os.path.join(lib, "kenney-interface", "click_002.ogg"),
        "hit.ogg": os.path.join(lib, "kenney-interface", "bong_001.ogg"),
    }
    for name, src in sources.items():
        dst = os.path.join(snd, name)
        if os.path.exists(src) and not os.path.exists(dst):
            with open(src, "rb") as fh, open(dst, "wb") as out:
                out.write(fh.read())

    countdown_shots = [s for s in shots_in if (s.get("overlay") or {}).get("kind") == "countdown"]
    sfx = [{"time": round(bounds[countdown_shots[0]["index"]][0] - 0.25, 3), "kind": "file", "path": "sound/hit.ogg", "gain": 0.12}] if countdown_shots else []
    for s in countdown_shots:
        sfx.append({"time": round(bounds[s["index"]][0], 3), "kind": "file", "path": "sound/tick.ogg", "gain": 0.10})

    project = {
        "version": 1, "style": "B4", "width": OUT_W, "height": OUT_H, "fps": 30,
        "voice": {"path": "narration.wav", "lead": 0, "tail": 0, "name": "Alvaro",
                  "id": "es-ES-AlvaroNeural",
                  "user_override": "Spanish narrator approved by the operator for this niche; B4 default Brian is English-only"},
        "captions": caps,
        "shots": shots,
        "sfx": sfx,
        "ambience": [{"path": "sound/ambience.wav", "start": 0, "end": round(end, 3), "gain": 0.05, "loop": True}],
        "dialogue": [],
        "audio_cuts": [],
        "music": {"path": "sound/music.mp3", "gain": 0.06},
        "picture_motion": {"author_id": "hermes-dev-horror-ab", "shots": picture},
        "rangeEnd": round(end, 3),
    }

    if opening_recipe:
        module = "file://" + os.path.abspath(os.path.join(HERE, "..", "..", "scripts", "b4-opening.mjs"))
        code = (f"import {{makeB4Opening}} from {json.dumps(module)};"
                "const r=makeB4Opening(JSON.parse(process.argv[1]));"
                "process.stdout.write(JSON.stringify(r));")
        res = subprocess.run(["node", "--input-type=module", "-e", code, json.dumps(opening_recipe)],
                             capture_output=True, text=True)
        if res.returncode:
            raise SystemExit((res.stderr or res.stdout).strip())
        built = json.loads(res.stdout)
        project["opening"] = built["opening"]
        shots[0] = built["shot"]
        picture[0]["region"] = built["opening"]["picture"]["region"]
        # Align the evidence times with the helper's actual reveal instant: the
        # crossfade has not started before it, so an earlier "mid" is a static frame.
        change = next(l["from"] for l in built["shot"]["layers"] if l["id"] == "hook-after")
        open_end = built["shot"]["end"]
        picture[0]["times"] = {"before": round(max(0.08, change * 0.35), 3),
                               "mid": round(change + 0.18, 3),
                               "after": round(change + 0.32, 3),
                               "hold": round(open_end - 0.12, 3)}
    json.dump(project, open(os.path.join(proj, "project.json"), "w"), ensure_ascii=False, indent=2)
    print(json.dumps({"project": os.path.join(proj, "project.json"), "shots": len(shots),
                      "end": round(end, 3), "captions": len(caps)}))


if __name__ == "__main__":
    main()
