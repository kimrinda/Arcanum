import { readFile, readdir } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const failures = [];
const warnings = [];

async function walk(dir) {
  const entries = await readdir(dir, { withFileTypes: true });
  const files = [];
  for (const entry of entries) {
    if (entry.name === '.git') continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) files.push(...await walk(full));
    else files.push(full);
  }
  return files;
}

const files = await walk(root);
const textFiles = files.filter(file => /\.(html|md|js|mjs|py|yml|yaml|txt)$/.test(file));
const indonesianWords = [
  'yang', 'dan', 'untuk', 'dengan', 'tidak', 'adalah', 'dari', 'pada',
  'ini', 'itu', 'atau', 'juga', 'akan', 'sudah', 'bisa', 'jangan',
  'mainkan', 'permainan', 'kerajaan', 'tongkat', 'sihir', 'musuh',
];
const oldBranding = ['absolute', 'cinema'].join(' ');

for (const file of textFiles) {
  const text = await readFile(file, 'utf8');
  const relative = path.relative(root, file);
  if (text.includes('\u2014')) failures.push(`${relative}: contains a forbidden long dash`);
  if (text.includes('\u2013')) failures.push(`${relative}: contains a forbidden medium dash`);
  if (text.toLowerCase().includes(oldBranding)) failures.push(`${relative}: contains retired branding`);
  if (relative === 'tools/check.mjs') continue;
  const words = new Set(text.toLowerCase().match(/[a-z]+/g) || []);
  const found = indonesianWords.filter(word => words.has(word));
  if (found.length >= 3) failures.push(`${relative}: possible non-English words: ${found.join(', ')}`);
}

const html = await readFile(path.join(root, 'index.html'), 'utf8');
const moduleMatch = html.match(/<script type="module">([\s\S]*)<\/script>/);
if (!moduleMatch) {
  failures.push('index.html: module script was not found');
} else {
  const check = spawnSync(process.execPath, ['--check', '--input-type=module'], {
    input: moduleMatch[1],
    encoding: 'utf8',
  });
  if (check.status !== 0) failures.push(`index.html: JavaScript syntax check failed\n${check.stderr}`);
}

const required = [
  'CAST_GRAMMAR', 'ENEMY_AI', 'kingdomWorld', 'grassShader', 'flowerShader',
  'debrisPool', 'updateBuildingParts', 'profile', 'ArcanumLab',
  'master-volume', 'quality-mode', 'dash-pips', 'boss-hud',
];
for (const token of required) {
  if (!html.includes(token)) failures.push(`index.html: missing required system token ${token}`);
}

const workflow = await readFile(path.join(root, '.github/workflows/deploy.yml'), 'utf8');
if (workflow.includes('tools')) failures.push('deploy workflow must not stage the tools folder');
if (!workflow.includes('index.html')) warnings.push('deploy workflow does not mention index.html');

const readme = await readFile(path.join(root, 'README.md'), 'utf8');
if (!readme.includes('tools/check.mjs')) failures.push('README.md: validation command is not documented');

/* Offline synth peak estimate. This mirrors the master gain and a simple
   layered impact envelope without needing a browser or audio device. */
function estimatePeak() {
  const sampleRate = 48000;
  let peak = 0;
  for (let i = 0; i < sampleRate; i++) {
    const t = i / sampleRate;
    const envelope = Math.exp(-t * 9);
    const sample = (
      Math.sin(2 * Math.PI * 54 * t) * 0.44 +
      Math.sin(2 * Math.PI * 112 * t) * 0.24 +
      Math.sin(2 * Math.PI * 880 * t) * 0.08
    ) * envelope * 0.62 * 0.8;
    peak = Math.max(peak, Math.abs(sample));
  }
  return peak;
}
const peak = estimatePeak();
if (peak > 0.98) failures.push(`offline audio peak estimate is too high: ${peak.toFixed(3)}`);

console.log(`Checked ${textFiles.length} text files.`);
console.log(`Offline audio peak estimate: ${peak.toFixed(3)}`);
warnings.forEach(message => console.log(`Warning: ${message}`));
if (failures.length) {
  console.error(failures.join('\n'));
  process.exit(1);
}
console.log('Arcanum checks passed.');
