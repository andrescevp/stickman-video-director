# Niche profile · Dev Horror A/B

Programmer horror stories built on a single A/B technical dilemma: a production
incident forces one binary choice, one option is a fatal trap, the other saves
production.

This is a **niche layer**, not a new visual style. It reuses an existing style's
renderer (`visual.preferred_style`) and adds the parts a generic style does not
own: a fixed four-beat narrative clock, a dilemma contract, narration hygiene
rules and a dark art-direction block.

## Who writes it

The writing contract is [`WRITER.md`](WRITER.md): the screenwriter role, the
anti-spoiler rule, the voice-hygiene map, both modes (`CORTO` and the branching
`SERIE`) and the exact JSON the planner reads. Read it before scripting; the
validator only enforces what a machine can check.

## Format

| Field | Value |
|---|---|
| Ratio | `9:16` vertical short |
| Size | 720 × 1280, 30 fps |
| Duration | 45–60 s (target 52 s) |
| Language | **Spanish by default** (`es-ES`), `es-MX` and `en-US` available as overrides |
| Docs and code | English, always |

## Narrative clock

Shares are fractions of the final runtime, so the same structure holds at 45 s
and at 60 s. At 60 s the bands land exactly on `0–3 / 3–20 / 20–45 / 45–60`.

| Beat | Share | Band at 60 s | Job |
|---|---|---|---|
| `hook` | 0–0.05 | 0–3 s | Name the disaster in one breath. No greeting, no context. |
| `pressure` | 0.05–0.3333 | 3–20 s | Raise the cost: revenue, customers, alerts, the CTO. |
| `dilemma` | 0.3333–0.75 | 20–45 s | Two plausible fixes. Both sound professional. One is a trap. |
| `climax` | 0.75–1 | 45–60 s | 3-second countdown, the cost of the trap, the mechanism that saves. |

Hard rule: the hook beat never exceeds 3 s of speech, and no single shot exceeds
3 s (`visual.max_shot_s`). One sentence is one shot.

## Dilemma contract

- Exactly two options, labelled `A` and `B`, in that order for the whole video.
- One `verdict: "trap"`, one `verdict: "save"`. The dilemma beat never says which.
- Both options must be real commands or real config changes an engineer would
  genuinely consider, and the trap must look cleaner or faster than the save.
- The save is justified by a mechanism (`why_it_works`), never by authority.
- The trap carries its `failure_mode`, revealed in the climax.

## Narration

Spanish, fast, tense, colloquial, second person (`tú`). Short declarative
sentences, one idea each, at most 7 words per sentence and 12 per line.

Timing is calibrated against real audio, not guessed: `es-ES-AlvaroNeural` at
`+18%` delivers **2.23 words per second** including sentence pauses (a 127-word
script rendered 56.9 s). The planner uses 2.25 w/s, so a script that validates at
45–60 s lands inside 45–60 s of real narration. The 7-word sentence cap exists
because 7 ÷ 2.25 ≈ 3.1 s: one sentence is one shot, and no shot may exceed 3 s.
Re-measure before trusting these numbers with another voice or rate.

Non-negotiable:

- **Commands never enter the voice track.** The voice says the intent
  ("borrar el fichero"), the screen shows `rm -f payments.log`. Edge TTS mangles
  flags and paths.
- **Digits are written as words** so the TTS reads them correctly.
- No interjections or onomatopoeia; a full stop is the pause.
- No invented metrics, clients or incident numbers. If a figure is not
  verifiable, cut it.
- A speaker beat is one dilemma; never stack two incidents in one short.

Voice defaults are per language in `profile.json → voice.by_lang`:
`es-ES-AlvaroNeural` at `+8%` for peninsular Spanish, `es-MX-JorgeNeural` for
neutral Latin American, `en-US-AndrewMultilingualNeural` for the English
override.

For a script that carries several English technical terms in one sentence, the
`voice.multilingual_override` voice (`en-US-AndrewMultilingualNeural`)
code-switches instead of reading them with Spanish phonetics. Pick it before
synthesis and keep it for the whole short; never switch voices mid-video.

## Visual direction

Preferred style `B4` (dark survival thriller, native portrait, 3 s dwell gate),
`B3` retro CRT as the zero-API fallback when no image tool is available.

- Stickman: white single line, hollow circular head, two dot eyes, no mouth,
  three sweat drops, exactly two arms and two legs.
- Palette: near-black `#0B0D10`, alert red `#E23B3B`, amber `#F2A63B`, success
  green `#3FE08A`, terminal `#05070A` / `#C9D1D9`.
- Light: one hard monitor key, red rim from the racks, black falloff, no fill.
- Camera: locked-off tripod, eye-level, 50 mm, one slow push-in per video. No
  orbits.
- Motifs: glowing red racks, terminal with abstract glyph bars and one red error
  band, alert cards stacking, late wall clock, disk bar at the edge.
- **Text is composited in post.** Letters, digits, commands and timers are
  overlays; the image prompt lists readable text, letters, digits and logos as
  exclusions.

## Usage

```bash
cd skills/directing-stickman-videos

# what profiles exist
node scripts/niche-profile.mjs list

# empty four-beat skeleton with word budgets and prompt blocks for a new topic
node scripts/niche-profile.mjs scaffold --topic "100% disk full on prod payments server: rm vs truncate" --out /path/to/project

# check a written script against the profile (exit 1 on error)
node scripts/niche-profile.mjs validate profiles/dev-horror-ab/examples/disk-full-payments.json

# expand into plan.json, script.tts.json and scenes.json (no provider is called)
node scripts/niche-profile.mjs plan profiles/dev-horror-ab/examples/disk-full-payments.json --out /path/to/project/out
```

`plan` writes:

- `plan.json` — per-beat timeline, per-shot timing, warnings.
- `script.tts.json` — input for `scripts/edge-tts-narrate.mjs` (voice, rate, lines).
- `scenes.json` — partial `project.json`-shaped shot list with the composed
  visual prompt and overlays per shot.

The planner is script-only: it never calls an image, video or TTS provider, so it
runs on a machine with no keys and no network.

## Sample render

`render.py` turns a plan into a watchable 9:16 MP4: Flow-generated beat plates
when they exist, a code-drawn stick figure and props, command and countdown
overlays, word-aligned captions and the real narration track.

```bash
# 1. narration + real shot bounds (repo TTS, Spanish voice from the profile)
node scripts/edge-tts-narrate.mjs <project>/out/script.tts.json <project>

# 2. optional: Flow plates, one per beat, 9:16 — <project>/plates/{hook,pressure,dilemma,climax}.png
#    Without them the renderer draws its own dark plates.

# 3. composite
python3 profiles/dev-horror-ab/render.py \
  --plan <project>/out/plan.json \
  --timings <project>/timings.json \
  --audio <project>/narration.m4a \
  --plates <project>/plates \
  --out <project>/dev-horror.mp4
```

It is a **preview renderer for the profile**, not an approved B4/B3 production:
it does not run those styles' review ledgers or acceptance gates, and it does not
replace them for publishing. Cut placement comes from `timings.json`, so the edit
follows the actual voice rather than an estimate.

## B4 production build

`b4_project.py` turns the same plan into a real **B4 Survival Thriller** autopilot
project: three-second shots, one `picture_motion` entry per shot with
before/mid/after/hold evidence, the `b4-portrait-poster-v1` opening built by
`scripts/b4-opening.mjs`, timed captions, native-rate narration with an explicit
`voice.user_override` (B4 rejects any narrator that is not Brian without one),
ambience, a music bed and countdown SFX.

```bash
python3 profiles/dev-horror-ab/b4_project.py \
  --plan <project>/out/plan.json \
  --timings <project>/timings.json \
  --audio <project>/narration.wav \
  --project <project>            # writes art/ + project.json

node scripts/autopilot.mjs validate <project>/project.json
node scripts/autopilot.mjs preview  <project>/project.json --seconds <duration>
```

Two authoring rules the validator enforces, learned the hard way:

- **Every shot needs three coherent art states**, not a before/after pair: the
  `mid` must differ visibly from both ends, or the gate reports a static cut.
- **The state change must sit inside the declared picture region** and must not
  touch the rest of the frame; a full-width banner reads as whole-image drift.

`preview` renders the MP4 and writes the picture and typography evidence plus
their review templates. `render` additionally needs an approved preview, which
requires two independent reviews (`--picture-review` and `--text-review`) from
someone other than `picture_motion.author_id`; that gate is deliberately not
self-approvable.

## Files

| Path | Role |
|---|---|
| `profile.json` | Single source of truth: format, beats, narration, voice, visual, dilemma, prompts |
| `examples/disk-full-payments.json` | Worked example, validates clean |
| `../../scripts/niche-profile.mjs` | CLI: `list`, `show`, `scaffold`, `validate`, `plan` |
| `../../scripts/niche-profile-core.mjs` | Loader, validator and planner (imported by the CLI and the tests) |
| `../../tests/niche-profile.test.mjs` | Contract tests for the profile and the planner |

## Adding another niche

Copy this directory, change `id`, the beat goals, the narration rules, the
palette and the prompt blocks. Keep the `profile.json` shape and the planner
picks it up with no code change — `list` reads every directory under `profiles/`
that holds a `profile.json`.
