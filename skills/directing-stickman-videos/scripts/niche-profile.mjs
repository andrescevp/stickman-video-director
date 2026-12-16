#!/usr/bin/env node
// CLI for the niche profile planner. Loads a profile under profiles/<id>/,
// validates a niche script against it and expands it into shot/timing/TTS
// artifacts. Script-only: no image, video or TTS provider is called.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {listProfiles, loadProfile, plan, scaffold, writeArtifacts} from './niche-profile-core.mjs';

const args = process.argv.slice(2);
const command = args[0];
const option = (flag, fallback) => (args.includes(flag) ? args[args.indexOf(flag) + 1] : fallback);
const positional = args.slice(1).filter(a => !a.startsWith('--'));
const readJson = file => JSON.parse(fs.readFileSync(file, 'utf8'));

function main() {
  if (!command || command === 'list') {
    for (const id of listProfiles()) {
      const p = loadProfile(id);
      console.log(`${id}\t${p.title}\t${p.format.ratio} ${p.format.duration_s.min}-${p.format.duration_s.max}s\tlang ${p.language.default}`);
    }
    return;
  }
  if (command === 'show') {
    console.log(JSON.stringify(loadProfile(option('--profile', 'dev-horror-ab')), null, 2));
    return;
  }
  if (command === 'scaffold') {
    const topic = option('--topic');
    if (!topic) throw new Error('scaffold requires --topic "..."');
    const profile = loadProfile(option('--profile', 'dev-horror-ab'));
    const body = scaffold(topic, profile, option('--lang'));
    const out = option('--out');
    if (!out) {
      console.log(JSON.stringify(body, null, 2));
      return;
    }
    fs.mkdirSync(out, {recursive: true});
    const file = path.join(out, 'script.json');
    fs.writeFileSync(file, `${JSON.stringify(body, null, 2)}\n`);
    console.log(file);
    return;
  }
  if (command === 'validate' || command === 'plan') {
    const file = positional[0];
    if (!file) throw new Error(`${command} requires a script JSON path`);
    const script = readJson(path.resolve(file));
    const profile = loadProfile(option('--profile', script.profile || 'dev-horror-ab'));
    if (command === 'validate') {
      const result = plan(script, profile);
      console.log(JSON.stringify({ok: result.ok, total_s: result.total_s, shots: result.shots.length, timeline: result.timeline, errors: result.errors, warnings: result.warnings}, null, 2));
      if (!result.ok) process.exitCode = 1;
      return;
    }
    const out = path.resolve(option('--out', path.join(path.dirname(path.resolve(file)), 'out')));
    const {result, written} = writeArtifacts(out, script, profile);
    if (!result.ok) {
      console.log(JSON.stringify({ok: false, errors: result.errors, warnings: result.warnings}, null, 2));
      process.exitCode = 1;
      return;
    }
    console.log(JSON.stringify({ok: true, total_s: result.total_s, shots: result.shots.length, timeline: result.timeline, warnings: result.warnings, written}, null, 2));
    return;
  }
  throw new Error(`Unknown command "${command}"; use list, show, scaffold, validate or plan`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    main();
  } catch (error) {
    console.error(`niche-profile: ${error.message}`);
    process.exitCode = 1;
  }
}
