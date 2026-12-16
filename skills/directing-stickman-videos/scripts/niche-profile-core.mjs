// Niche profile core: loads a profile under profiles/<id>/, validates a niche
// script against it and expands it into shot/timing/TTS artifacts.
// Script-only: no image, video or TTS provider is called.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

export const ROOT = fileURLToPath(new URL('../', import.meta.url));
export const PROFILES_DIR = path.join(ROOT, 'profiles');
export const BEAT_IDS = ['hook', 'pressure', 'dilemma', 'countdown', 'reveal'];

const words = text => String(text || '').trim().split(/\s+/).filter(Boolean).length;
const round = (n, p = 2) => Number(n.toFixed(p));

export function listProfiles() {
  if (!fs.existsSync(PROFILES_DIR)) return [];
  return fs.readdirSync(PROFILES_DIR)
    .filter(name => fs.existsSync(path.join(PROFILES_DIR, name, 'profile.json')))
    .sort();
}

export function loadProfile(id) {
  const file = path.join(PROFILES_DIR, id, 'profile.json');
  if (!fs.existsSync(file)) throw new Error(`Unknown profile "${id}"; available: ${listProfiles().join(', ') || 'none'}`);
  const profile = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (profile.id !== id) throw new Error(`Profile id mismatch: directory "${id}" holds "${profile.id}"`);
  return profile;
}

// Split a narration line into shots at sentence boundaries; each sentence is one shot.
export function sentences(line) {
  return String(line || '')
    .split(/(?<=[.!?…])\s+/)
    .map(s => s.trim())
    .filter(Boolean);
}

const SHELL_WORDS = ['rm', 'truncate', 'sudo', 'kill', 'killall', 'chmod', 'chown', 'dd', 'mv', 'cp',
  'git', 'docker', 'kubectl', 'systemctl', 'psql', 'mysql', 'redis-cli', 'curl', 'grep', 'awk', 'sed',
  'DROP', 'DELETE', 'UPDATE', 'ALTER', 'VACUUM'];

function shellTokens(text) {
  const hits = [];
  if (/[`$|<>]/.test(text)) hits.push('shell metacharacter');
  if (/(^|\s)--?[A-Za-z]/.test(text)) hits.push('flag token');
  if (/(^|\s)[\w.-]+\/[\w./-]*/.test(text)) hits.push('path token');
  if (/\(\)/.test(text)) hits.push('parentheses');
  for (const word of SHELL_WORDS) {
    if (new RegExp(`\\b${word}\\b`, 'i').test(text)) hits.push(word);
  }
  return [...new Set(hits)];
}

function bandFor(beat, total) {
  return {start: round(beat.share[0] * total), end: round(beat.share[1] * total)};
}

// Expand a niche script into shots, per-beat timing and a TTS spec.
export function plan(script, profile) {
  const errors = [];
  const warnings = [];
  const wps = profile.narration.wps.planning;
  const beats = script.beats || {};
  const missing = BEAT_IDS.filter(id => !beats[id]);
  const extra = Object.keys(beats).filter(id => !BEAT_IDS.includes(id));
  if (missing.length) errors.push(`Missing beats: ${missing.join(', ')}`);
  if (extra.length) errors.push(`Unknown beats: ${extra.join(', ')}`);
  if (errors.length) return {ok: false, errors, warnings, shots: [], timeline: [], tts: null};

  const shots = [];
  const timeline = [];
  let cursor = 0;
  let index = 0;

  for (const id of BEAT_IDS) {
    const beat = beats[id];
    const spec = profile.timeline.beats.find(b => b.id === id);
    const beatStart = cursor;
    const lines = Array.isArray(beat.narration) ? beat.narration : [beat.narration].filter(Boolean);
    if (!lines.length) errors.push(`Beat "${id}" has no narration lines`);

    for (const line of lines) {
      const text = typeof line === 'string' ? line : line.text;
      const hold = typeof line === 'object' ? Number(line.hold_s || 0) : 0;
      const parts = sentences(text);
      if (!parts.length) errors.push(`Beat "${id}" has an empty narration line`);
      if (words(text) > profile.narration.max_words_per_line) {
        errors.push(`Beat "${id}": line has ${words(text)} words, limit ${profile.narration.max_words_per_line}`);
      }
      for (const sentence of parts) {
        const w = words(sentence);
        if (w > profile.narration.max_words_per_sentence) {
          errors.push(`Beat "${id}": sentence "${sentence}" has ${w} words, limit ${profile.narration.max_words_per_sentence} (${profile.visual.max_shot_s}s shots)`);
        }
        if (w < profile.narration.min_words_per_line && !hold) warnings.push(`Beat "${id}": very short sentence "${sentence}"`);
        const spoken = w / wps;
        const duration = round(Math.max(spoken, hold || 0));
        index += 1;
        shots.push({
          index,
          beat: id,
          start: round(cursor),
          end: round(cursor + duration),
          duration,
          spoken_s: round(spoken),
          text: sentence,
          caption: sentence,
          camera: profile.visual.camera,
          overlay: null,
          prompt: null,
        });
        cursor = round(cursor + duration);
      }
    }

    const beatEnd = cursor;
    timeline.push({
      id,
      label: spec.label,
      start: round(beatStart),
      end: round(beatEnd),
      duration: round(beatEnd - beatStart),
      words: shots.filter(s => s.beat === id).reduce((n, s) => n + words(s.text), 0),
    });
    if (spec.hard_max_s && beatEnd - beatStart > spec.hard_max_s + 1e-6) {
      errors.push(`Beat "${id}" runs ${round(beatEnd - beatStart)}s, hard max ${spec.hard_max_s}s`);
    }
  }

  const total = round(cursor);
  const {min, max} = profile.format.duration_s;
  if (total < min || total > max) errors.push(`Total ${total}s outside ${min}–${max}s`);

  for (const entry of timeline) {
    const spec = profile.timeline.beats.find(b => b.id === entry.id);
    const band = bandFor(spec, total);
    entry.band = band;
    entry.drift_s = round(entry.start - band.start);
    if (Math.abs(entry.drift_s) > total * 0.1) {
      warnings.push(`Beat "${entry.id}" starts ${entry.drift_s}s off its ${total}s band (${band.start}s)`);
    }
  }

  // Attach the visual prompt block and overlays per shot.
  let activeOption = null;
  let revealState = 'reveal_fail';
  const TICK = {tres: '3', dos: '2', uno: '1', three: '3', two: '2', one: '1'};
  for (const shot of shots) {
    const block = profile.prompts.beat_blocks[shot.beat];
    shot.prompt = [profile.prompts.style_block, block, `Shot length: ${shot.duration}s.`].join(' ');
    // Sticky command card: once an option is named it stays on screen for the
    // whole explanation, not only for the sentence that introduces it.
    if (shot.beat === 'dilemma' && beats.dilemma.options) {
      const named = beats.dilemma.options.find(o => shot.text.includes(`${o.label}:`));
      if (named) activeOption = named;
      if (activeOption) shot.overlay = {kind: 'command', label: activeOption.label, command: activeOption.command, verdict: activeOption.verdict};
    }
    if (shot.beat === 'countdown') {
      const tick = TICK[shot.text.trim().replace(/\.$/, '').toLowerCase()];
      if (tick) shot.overlay = {kind: 'countdown', digit: tick};
    }
    // Sticky state machine: neutral until the reveal, and once the reveal reaches
    // the winning option it never falls back to the failure.
    if (shot.beat === 'reveal') {
      const save = (beats.dilemma.options || []).find(o => o.verdict === 'save');
      if (save && shot.text.includes(`${save.label}:`)) revealState = 'reveal_win';
      shot.color_state = revealState;
    } else {
      shot.color_state = ['dilemma', 'countdown'].includes(shot.beat) ? 'neutral' : 'alert';
    }
  }

  const lang = script.lang || profile.language.default;
  if (!profile.language.allowed.includes(lang)) errors.push(`Language "${lang}" not allowed; use ${profile.language.allowed.join(', ')}`);
  const voice = profile.voice.by_lang[lang];
  if (!voice) errors.push(`No voice configured for "${lang}"`);

  // Dilemma contract.
  const dilemma = beats.dilemma || {};
  const options = Array.isArray(dilemma.options) ? dilemma.options : [];
  if (options.length !== profile.dilemma.options) {
    errors.push(`Dilemma needs exactly ${profile.dilemma.options} options, got ${options.length}`);
  } else {
    const verdicts = options.map(o => o.verdict).sort();
    if (verdicts.join(',') !== 'save,trap') errors.push(`Dilemma verdicts must be one trap and one save, got ${verdicts.join(',')}`);
    for (const o of options) {
      for (const field of ['label', 'command', 'appeal']) {
        if (!o[field]) errors.push(`Option ${o.label || '?'} missing "${field}"`);
      }
      if (o.verdict === 'trap' && !o.failure_mode) errors.push(`Trap option ${o.label || '?'} missing "failure_mode"`);
      if (o.verdict === 'save' && !o.why_it_works) errors.push(`Save option ${o.label || '?'} missing "why_it_works"`);
    }
  }

  // Countdown beat: its own segment between the dilemma and the reveal.
  const count = beats.countdown || {};
  if (!count.countdown) errors.push('The countdown beat is missing its countdown block');
  else {
    const from = Number(count.countdown.from);
    if (from !== profile.countdown.from) errors.push(`Countdown must start at ${profile.countdown.from}, got ${count.countdown.from}`);
    const ticks = shots.filter(s => s.beat === 'countdown' && s.overlay && s.overlay.kind === 'countdown').length;
    if (ticks !== profile.countdown.from) errors.push(`Countdown needs ${profile.countdown.from} spoken ticks, found ${ticks}`);
  }

  // Reveal beat: the only place allowed to name an outcome.
  const reveal = beats.reveal || {};
  if (!reveal.consequence) errors.push('Reveal is missing "consequence" (the brutal result of the wrong choice)');
  if (!reveal.why_right) errors.push('Reveal is missing "why_right" (the mechanism that saves production)');
  if (!reveal.cta) errors.push('Reveal is missing "cta" (the closing line that invites the comment)');

  // Narration hygiene: commands and digits never enter the voice track.
  for (const shot of shots) {
    const tokens = shellTokens(shot.text);
    if (tokens.length) errors.push(`Narration in beat "${shot.beat}" contains shell tokens (${tokens.join(', ')}): "${shot.text}"`);
    if (/\d/.test(shot.text)) errors.push(`Narration in beat "${shot.beat}" contains digits: "${shot.text}"`);
  }

  // Voice hygiene: acronyms and symbol tokens are read badly or not at all.
  const spoken = profile.narration.spoken || {};
  for (const shot of shots) {
    for (const raw of shot.text.split(/[\s,;:]+/)) {
      const token = raw.replace(/[.,!?¡¿"']/g, '');
      if (!token) continue;
      if (/^[A-ZÁÉÍÓÚÑ]{2,}$/.test(token) && !spoken[token]) {
        errors.push(`Narration says "${token}" and the TTS will spell it wrong; rewrite the line or add it to narration.spoken`);
      }
      if (/[\\/_#$%&*@|<>~^\`]/.test(token)) {
        errors.push(`Narration contains the symbol token "${token}"; symbols belong in on_screen_text, not in the voice`);
      }
    }
  }

  // Anti-spoiler: nothing before the countdown may name an outcome.
  for (const shot of shots.filter(s => ['hook', 'pressure', 'dilemma'].includes(s.beat))) {
    const hit = (profile.narration.spoiler_words || []).find(w => new RegExp(`\\b${w}\\b`, 'i').test(shot.text));
    if (hit) errors.push(`Beat "${shot.beat}" spoils the dilemma with "${hit}": "${shot.text}"`);
  }

  // Pre-render QA checklist.
  let won = false;
  for (const shot of shots.filter(s => s.beat === 'reveal')) {
    if (shot.color_state === 'reveal_win') won = true;
    else if (won) errors.push(`Reveal falls back to the failure state after the win on "${shot.text}"`);
  }
  for (const option of (beats.dilemma.options || [])) {
    const held = shots.filter(s => s.overlay && s.overlay.kind === 'command' && s.overlay.label === option.label).length;
    if (held < 2) errors.push(`Option ${option.label} keeps its command card on ${held} shot(s); it must hold for the whole explanation`);
  }
  const band = profile.visual.safe_area?.caption_band || [];
  if (!(band[0] >= 0.6 && band[1] <= 0.75)) errors.push('visual.safe_area.caption_band must sit between 0.60 and 0.75 of the height');

  if (script.profile && script.profile !== profile.id) errors.push(`Script targets profile "${script.profile}", not "${profile.id}"`);

  const tts = voice ? {
    profile: profile.id,
    lang,
    voice: voice.name,
    rate: voice.rate,
    leadSec: profile.voice.lead_sec,
    tailSec: profile.voice.tail_sec,
    lines: shots.map(s => ({shot: s.index, text: s.text, caption: s.caption})),
  } : null;

  return {ok: errors.length === 0, errors, warnings, shots, timeline, total_s: total, tts, lang, voice};
}

export function planArtifacts(script, profile) {
  const result = plan(script, profile);
  const scenes = {
    profile: profile.id,
    compatible_with: 'project.json (partial; picture_motion/opening are authored by the director)',
    style: profile.visual.preferred_style,
    ratio: profile.format.ratio,
    width: profile.format.width,
    height: profile.format.height,
    fps: profile.format.fps,
    total_s: result.total_s,
    palette: profile.visual.palette,
    shots: result.shots.map(s => ({
      index: s.index, beat: s.beat, start: s.start, end: s.end, duration: s.duration,
      caption: s.caption, camera: s.camera, overlay: s.overlay, prompt: s.prompt,
    })),
  };
  return {result, scenes};
}

export function scaffold(topic, profile, lang) {
  const target = profile.format.duration_s.target;
  return {
    profile: profile.id,
    lang: lang || profile.language.default,
    topic,
    facts: [],
    beats: Object.fromEntries(profile.timeline.beats.map(beat => {
      const band = bandFor(beat, target);
      const budget = round((band.end - band.start) * profile.narration.wps.planning);
      const skeleton = {
        target_words: budget,
        window_s: band,
        goal: beat.goal,
        narration: [`<${beat.id}: about ${budget} words in short sentences>`],
        visual: profile.prompts.beat_blocks[beat.id],
      };
      if (beat.id === 'dilemma') {
        skeleton.options = [
          {label: 'A', command: '<the tempting command>', verdict: 'trap', appeal: '<why it looks right>', failure_mode: '<what it breaks>'},
          {label: 'B', command: '<the safe command>', verdict: 'save', appeal: '<why it looks slower or uglier>', why_it_works: '<the mechanism>'},
        ];
      }
      if (beat.id === 'countdown') {
        skeleton.countdown = {from: profile.countdown.from};
        skeleton.narration = ['Tienes tres segundos.', 'Tres.', 'Dos.', 'Uno.'];
      }
      if (beat.id === 'reveal') {
        skeleton.consequence = '<what the trap costs>';
        skeleton.why_right = '<why the save works>';
        skeleton.cta = '<the closing line that asks the viewer to comment>';
      }
      return [beat.id, skeleton];
    })),
  };
}

export function writeArtifacts(outDir, script, profile) {
  const {result, scenes} = planArtifacts(script, profile);
  if (!result.ok) return {result, written: []};
  fs.mkdirSync(outDir, {recursive: true});
  const files = {
    'plan.json': {profile: profile.id, topic: script.topic, lang: result.lang, total_s: result.total_s, timeline: result.timeline, shots: result.shots, warnings: result.warnings},
    'script.tts.json': result.tts,
    'scenes.json': scenes,
  };
  const written = [];
  for (const [name, body] of Object.entries(files)) {
    const file = path.join(outDir, name);
    fs.writeFileSync(file, `${JSON.stringify(body, null, 2)}\n`);
    written.push(file);
  }
  return {result, written};
}
