import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {loadProfile, listProfiles, plan, scaffold, sentences} from '../scripts/niche-profile-core.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = rel => fs.readFileSync(path.join(root, rel), 'utf8');
const readJson = rel => JSON.parse(read(rel));
const PROFILE = 'dev-horror-ab';
const EXAMPLE = `profiles/${PROFILE}/examples/disk-full-payments.json`;
const clone = value => JSON.parse(JSON.stringify(value));

test('the dev-horror profile is discoverable and Spanish-first', () => {
  assert.ok(listProfiles().includes(PROFILE), 'profiles/ must list dev-horror-ab');
  const profile = loadProfile(PROFILE);
  assert.equal(profile.id, PROFILE);
  assert.equal(profile.language.default, 'es-ES');
  assert.ok(profile.language.allowed.includes('es-ES'));
  assert.equal(profile.docs_language, 'en');
  assert.deepEqual(profile.format, {ratio: '9:16', width: 720, height: 1280, fps: 30, duration_s: {min: 45, max: 60, target: 52}});
  assert.ok(fs.existsSync(path.join(root, `profiles/${PROFILE}/README.md`)), 'profile needs a README');
});

test('the narrative clock reproduces the 0-3 / 3-20 / 20-45 / 45-60 brief at 60 s', () => {
  const profile = loadProfile(PROFILE);
  const ids = profile.timeline.beats.map(b => b.id);
  assert.deepEqual(ids, ['hook', 'pressure', 'dilemma', 'countdown', 'reveal']);
  const at = t => profile.timeline.beats.map(b => [Math.round(b.share[0] * t), Math.round(b.share[1] * t)]);
  assert.deepEqual(at(60), [[0, 3], [3, 15], [15, 35], [35, 39], [39, 60]]);
  assert.equal(profile.timeline.beats[0].hard_max_s, 3);
  assert.equal(profile.visual.max_shot_s, 3);
  assert.equal(profile.countdown.from, 3);
});

test('word limits stay inside the measured speaking rate and the 3 s shot gate', () => {
  const profile = loadProfile(PROFILE);
  const wps = profile.narration.wps;
  assert.ok(wps.planning >= wps.min && wps.planning <= wps.max, 'planning rate must sit inside the measured band');
  assert.ok(profile.narration.wps_source.includes('measured'), 'the planning rate must record how it was measured');
  const longestShot = profile.narration.max_words_per_sentence / wps.planning;
  assert.ok(longestShot <= profile.visual.max_shot_s, `a ${profile.narration.max_words_per_sentence}-word sentence would run ${longestShot.toFixed(2)}s, over the ${profile.visual.max_shot_s}s shot gate`);
  const longestLine = profile.narration.max_words_per_line / wps.planning;
  assert.ok(longestLine <= profile.format.duration_s.max / 4, 'a line must fit a quarter of the runtime');
});

test('voice, palette and prompt blocks are complete for every allowed language', () => {
  const profile = loadProfile(PROFILE);
  for (const lang of profile.language.allowed) {
    const voice = profile.voice.by_lang[lang];
    assert.ok(voice && voice.name && voice.rate, `missing voice for ${lang}`);
  }
  assert.match(profile.voice.multilingual_override.name, /MultilingualNeural$/, 'English terms need a code-switching voice option');
  assert.match(profile.voice.multilingual_override.when, /English technical terms/);
  for (const key of ['background', 'hoodie', 'mask', 'alert_red', 'warning_amber', 'success_green']) assert.match(profile.visual.palette[key], /^#[0-9A-F]{6}$/i);
  for (const beat of ['hook', 'pressure', 'dilemma', 'countdown', 'reveal']) assert.ok(profile.prompts.beat_blocks[beat].length > 80, `thin prompt block for ${beat}`);
  assert.match(profile.prompts.style_block, /pale featureless mask/);
  assert.match(profile.prompts.style_block, /Readable text, letters, digits/);
  assert.match(profile.visual.text_policy, /composited in post/);
});

test('the worked example validates inside 45-60 s with the countdown and both verdicts', () => {
  const result = plan(readJson(EXAMPLE), loadProfile(PROFILE));
  assert.deepEqual(result.errors, []);
  assert.equal(result.ok, true);
  assert.ok(result.total_s >= 45 && result.total_s <= 60, `total ${result.total_s}s outside range`);
  const hook = result.timeline.find(b => b.id === 'hook');
  assert.ok(hook.duration <= 3, `hook is ${hook.duration}s, hard max 3`);
  assert.equal(result.shots.filter(s => s.overlay && s.overlay.kind === 'countdown').length, 3);
  assert.deepEqual(result.shots.filter(s => s.overlay && s.overlay.kind === 'countdown').map(s => s.overlay.digit), ['3', '2', '1']);
  const commands = result.shots.filter(s => s.overlay && s.overlay.kind === 'command').map(s => s.overlay);
  assert.deepEqual([...new Set(commands.map(c => c.verdict))], ['trap', 'save'], 'both verdicts appear');
  assert.ok(commands.filter(c => c.verdict === 'trap').length >= 2, 'the trap card holds for its whole explanation');
  assert.ok(commands.filter(c => c.verdict === 'save').length >= 2, 'the save card holds for its whole explanation');
  assert.ok(commands.every(c => c.command && c.label));
  assert.equal(result.tts.voice, 'es-ES-AlvaroNeural');
  assert.equal(result.tts.lines.length, result.shots.length);
  assert.ok(result.shots.every(s => s.duration <= 3), 'no shot may exceed the 3 s dwell gate');
});

test('scaffold produces a fillable four-beat skeleton with budgets and prompts', () => {
  const profile = loadProfile(PROFILE);
  const skeleton = scaffold('git rebase vs merge on a shared release branch', profile);
  assert.equal(skeleton.lang, 'es-ES');
  assert.deepEqual(Object.keys(skeleton.beats), ['hook', 'pressure', 'dilemma', 'countdown', 'reveal']);
  assert.deepEqual(skeleton.beats.dilemma.options.map(o => o.verdict), ['trap', 'save']);
  assert.equal(skeleton.beats.countdown.countdown.from, 3);
  assert.ok(skeleton.beats.pressure.target_words > 18);
  assert.ok(skeleton.beats.hook.target_words <= 9, 'the hook budget must fit three seconds');
  assert.ok(skeleton.beats.hook.window_s.end <= 3);
});

test('the planner rejects the ways this niche goes wrong', () => {
  const profile = loadProfile(PROFILE);
  const base = readJson(EXAMPLE);
  const cases = {
    'shell command in the voice track': s => { s.beats.dilemma.narration[1] = 'Opción A: rm -f payments.log.'; },
    'digits in the voice track': s => { s.beats.pressure.narration[0] = 'El disco está al 100 por cien.'; },
    'missing countdown': s => { delete s.beats.countdown.countdown; },
    'two traps': s => { s.beats.dilemma.options[1].verdict = 'trap'; },
    'single option': s => { s.beats.dilemma.options.pop(); },
    'trap without failure mode': s => { delete s.beats.dilemma.options[0].failure_mode; },
    'save without mechanism': s => { delete s.beats.dilemma.options[1].why_it_works; },
    'missing beat': s => { delete s.beats.pressure; },
    'runtime below the floor': s => { s.beats.pressure.narration = ['Cae producción.']; s.beats.dilemma.narration = ['Elige.']; },
    'runtime above the ceiling': s => { s.beats.pressure.narration = new Array(30).fill('Cada minuto caído son clientes que no vuelven.'); },
    'long sentence breaking the 3 s shot gate': s => { s.beats.dilemma.narration[0] = 'Tienes dos comandos delante y solo uno de los dos te salva de verdad esta noche.'; },
    'unsupported language': s => { s.lang = 'fr-FR'; },
    'wrong profile id': s => { s.profile = 'cozy-storybook'; },
  };
  for (const [name, mutate] of Object.entries(cases)) {
    const script = clone(base);
    mutate(script);
    const result = plan(script, profile);
    assert.equal(result.ok, false, `expected a rejection for: ${name}`);
    assert.ok(result.errors.length > 0, `expected an error message for: ${name}`);
  }
});

test('the CLI validates the example and writes the three artifacts without a provider', () => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), 'niche-profile-'));
  const cli = path.join(root, 'scripts/niche-profile.mjs');
  const stdout = execFileSync(process.execPath, [cli, 'plan', path.join(root, EXAMPLE), '--out', out], {encoding: 'utf8'});
  const summary = JSON.parse(stdout);
  assert.equal(summary.ok, true);
  assert.equal(summary.written.length, 3);
  const scenes = JSON.parse(fs.readFileSync(path.join(out, 'scenes.json'), 'utf8'));
  const tts = JSON.parse(fs.readFileSync(path.join(out, 'script.tts.json'), 'utf8'));
  const planJson = JSON.parse(fs.readFileSync(path.join(out, 'plan.json'), 'utf8'));
  assert.equal(scenes.style, 'B4');
  assert.deepEqual([scenes.width, scenes.height], [720, 1280]);
  assert.equal(scenes.shots.length, summary.shots);
  assert.equal(tts.lines.length, summary.shots);
  assert.equal(planJson.timeline.length, 5);
  assert.ok(scenes.shots.every(s => s.prompt && s.prompt.includes('Shot length') && s.caption));
  fs.rmSync(out, {recursive: true, force: true});
});

test('sentence splitting keeps one shot per sentence', () => {
  assert.deepEqual(sentences('Tienes dos comandos. Solo uno te salva.'), ['Tienes dos comandos.', 'Solo uno te salva.']);
  assert.deepEqual(sentences('  Tres.  '), ['Tres.']);
  assert.deepEqual(sentences(''), []);
});
