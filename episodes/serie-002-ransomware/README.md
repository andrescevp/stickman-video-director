# Serie 002 — El Ransomware del Viernes

Branched Spanish Shorts series for **@droptablehistorias**. Five levels of decisions,
two branches per decision, 63 videos: **31 decision nodes + 32 endings**.

Every video is 9:16 (720x1280, 30 fps), 13-32 s, with the skelly-amber avatar,
`es-MX-JorgeNeural` narration, dark server-room art direction and the two options
presented in neutral amber until the countdown, so neither is spoiled.

## The tree

```
N1  cifran producción ──A apagar──► N2_A ──┬─A─► N3_AA ──► …
                        └─B cortar red─► N2_B ─┴─B─► N3_AB ──► …
```

`series.json` is the source of truth: 31 nodes with their route (`N3_AB` = A then B),
screen text, the two options and the child ids, plus 32 endings tagged
`GAME_OVER`, `FINAL_SUPERVIVENCIA`, `FINAL_CAOS_CONTROLADO` or `FINAL_LEYENDA`.

Counts: 16 `GAME_OVER`, 7 `FINAL_SUPERVIVENCIA`, 6 `FINAL_CAOS_CONTROLADO`,
3 `FINAL_LEYENDA`.

## Episode file format

One JSON per episode. The renderer only needs this:

```json
{
  "id": "N1",
  "level": 1,
  "route": "",
  "voice": {"name": "es-MX-JorgeNeural", "rate": "+10%"},
  "alert": "ALERTA: *.locked",
  "options": {"A": "shutdown -h now", "B": "ip link set eth0 down"},
  "beats": [
    {"kind": "hook", "pose": "panic", "text": "Viernes, siete y cuarto de la tarde.",
     "caption": ["Viernes,", "siete y cuarto"], "screen": ["ALERTA: *.locked", "DISCO 98%"]},
    {"kind": "countdown", "pose": "shock", "text": "Tres.", "count": 3, "bob": 1}
  ]
}
```

- `kind` drives the pose and the visual state: `hook`, `pressure`, `dilemma`,
  `countdown`, `reveal`, `vote`.
- `text` is what the voice reads; `caption` is what appears on screen (max two lines,
  four words each). They differ because the voice needs phonetic respellings
  (`lokt`, `güeb`, `rút`, `báquet`) and the caption does not exist for those.
- `count` turns the beat into a countdown digit.
- `screen` holds the real commands, never spoken.

## Rebuilding

```bash
P=~/.hermes/profiles/droptablehistorias

python3 $P/scripts/build_from_review.py   # rebuild the 63 from the reviewed text
python3 $P/scripts/verify_series.py       # gate: must print VEREDICTO: OK
$P/scripts/batch_render.sh                # render, skip fresh, log the pace
```

Do not hand-edit a beat. The builder is idempotent and applies every rule at once;
patching already-built beats is what produced mislabelled options once.

## Rules the scripts obey

1. **Order is fixed**: hook → pressure → option A → option B → countdown → close.
   Option B after the countdown ruins the vote.
2. **No internal vocabulary.** Never "nivel" or "ir al siguiente nivel". The approved
   forward reference is "Vota A o B para la siguiente parte."
3. **Every node stands alone.** No "Elegiste A.": a viewer landing on the video never
   saw the previous part. Start with what happened.
4. **No padding.** A 24-second node is correct. Invented filler to reach a duration is
   what made the first render worthless.
5. **No spoiler.** Neither option may read as obviously right or obviously fatal.
6. **One idea per sentence**, at most 9 words (12 when there is no comma, rather than
   chopping a phrase in half).
7. **TTS safe**: no digits, no acronyms, English terms respelled phonetically.

## History of this build

| Step | Outcome |
|---|---|
| Scripts reviewed by Claude Sonnet (script doctor) | 31 nodes + 32 endings returned with corrections, all applied |
| Reviewed by Claude Haiku (first-time viewer) | found 30 nodes opening with "Elegiste A/B" and 13 biased dilemmas |
| Dilemmas rebalanced | the trap option now has a reason to look good; the honest path shows its cost |
| Subtitle sync fixed | beats mapped by word range, not by index |
| Audio fixed | `silenceremove` removed; deterministic 26 s for N1 in any shell |
| Gate added | `verify_series.py`: nine invariants, exit code |

Full operations manual: `~/.hermes/profiles/droptablehistorias/DOCS.md`.
