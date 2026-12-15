#!/usr/bin/env node
// Read only known TW files. The order of the supplied roots says nothing about host precedence.
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const script = fileURLToPath(import.meta.url);
const ownSkills = path.resolve(path.dirname(script), '../..');
const library = 'consult-tavernweave-library';
const plugin = 'tavernweave-agent-skills';
const read = filename => fs.readFileSync(filename, 'utf8').replace(/^\uFEFF/u, '');
const reference = name => JSON.parse(read(path.join(ownSkills, library, 'references', name)));
const inventory = reference('route-map.json').routes.map(route => route.id).sort();
const formal = reference('library-manifest.json').documents.filter(row => row.type === 'st-guide' && row.status === 'formal');
const reviewDate = reference('engineering-review.json').reviewedAt;
const routeDate = reference('route-map.json').snapshotVersion;
const core = ['scripts/tw_card.py', 'assets/kits/mvu-runtime/kit.json', 'assets/kits/mvu-worldbook/03-update-format.md'];
const oceFiles = ['scripts/oce-console.mjs', 'scripts/oce-console.html', 'scripts/oce-console.cmd',
  'scripts/oce-lan-bridge.mjs', 'references/oce-lan-pin-debug.md'];
const mapFiles = ['scripts/audit_map_cutouts.py', 'scripts/slice_and_blend_4k_tiles.py', 'scripts/compile_tw_card_and_map.py',
  'templates/tw_map_exploration.mjs', 'templates/tw_map_lifecycle_and_bridge_template.mjs'];
const versionPattern = /^\d+\.\d+\.\d+(?:[-+][a-zA-Z0-9.-]+)?$/u;
const date = value => /^\d{4}-\d{2}-\d{2}$/u.test(value) ? value : null;

function file(filename) {
  try { return fs.statSync(filename).isFile(); } catch { return false; }
}

function marker(filename) {
  if (!file(filename)) return null;
  try {
    const text = read(filename);
    const matches = [...text.matchAll(/^<!-- tavernweave-host-front-door:begin version=([^\s]+) -->\s*$/gmu)];
    if (!matches.length && !text.includes('tavernweave-host-front-door:')) return null;
    if (matches.length === 1 && versionPattern.test(matches[0][1]) &&
        text.split('<!-- tavernweave-host-front-door:end -->').length === 2 &&
        text.indexOf('<!-- tavernweave-host-front-door:end -->') > matches[0].index) return matches[0][1];
  } catch { /* Keep file names, paths and instruction contents out of diagnostics. */ }
  return 'invalid';
}

function skillsDirectory(directory) {
  const input = path.resolve(directory);
  if (file(path.join(input, library, 'SKILL.md'))) return input;
  if (file(path.join(input, 'skills', library, 'SKILL.md'))) return path.join(input, 'skills');
  return path.basename(input).toLowerCase() === 'skills' ? input : path.join(input, 'skills');
}

export function inspectClient(directory) {
  const skills = skillsDirectory(directory);
  const base = path.dirname(skills);
  const issues = [];
  const versions = {};
  const json = (rel, required = false) => {
    const target = path.join(base, rel);
    if (!required && !file(target)) return null;
    try { return JSON.parse(read(target)); } catch { issues.push('unreadable:' + rel); return null; }
  };
  const missingSkills = inventory.filter(name => !file(path.join(skills, name, 'SKILL.md')));
  const missingPipeline = core.filter(name => !file(path.join(skills, 'sillytavern-card-pipeline', name)));
  const missingOceTools = oceFiles.filter(name => !file(path.join(skills, 'sillytavern-runtime-debug', name)));
  if (missingOceTools.length) issues.push('missing-oce-tools');
  const missingMapTools = mapFiles.filter(name => !file(path.join(skills, 'tw-25d-map-builder', name)));
  if (missingMapTools.length) issues.push('missing-map-tools');
  if (missingSkills.length) issues.push('missing-skills');
  if (missingPipeline.length) issues.push('missing-pipeline-files');
  const lib = path.join(skills, library);
  const prefix = path.join(path.basename(skills), library, 'references');
  const data = json(path.join(prefix, 'library-manifest.json'), true);
  const routes = json(path.join(prefix, 'route-map.json'), true);
  const review = json(path.join(prefix, 'engineering-review.json'));
  if (routes?.snapshotVersion !== routeDate) issues.push('route-map-version-differs');
  const reviewedAt = date(review?.reviewedAt);
  if (reviewedAt !== reviewDate || review?.sourceSnapshot !== data?.snapshotVersion ||
      !formal.every(row => review?.guides?.[row.id]?.check)) issues.push('different-or-missing-review');
  const guideDifferences = [];
  const damagedGuides = [];
  const docs = new Map((Array.isArray(data?.documents) ? data.documents : []).map(row => [row?.id, row]));
  for (const expected of formal) {
    const row = docs.get(expected.id);
    // Localized copies record the source digest separately. Never follow a path supplied by the inspected copy.
    if ((row?.translatedFromHash ?? row?.targetHash) !== (expected.translatedFromHash ?? expected.targetHash)) {
      guideDifferences.push(expected.id);
    }
    try {
      const text = read(path.join(lib, expected.path)).replace(/\r\n?/gu, '\n');
      if (createHash('sha256').update(text).digest('hex') !== row?.targetHash) damagedGuides.push(expected.id);
    } catch { damagedGuides.push(expected.id); }
  }
  if (guideDifferences.length) issues.push('guide-revisions-differ');
  if (damagedGuides.length) issues.push('guide-files-do-not-match-own-manifest');

  const manifests = [
    ['install', 'tavernweave-install-manifest.json', 'package', plugin],
    ['codex', '.codex-plugin/plugin.json', 'name', plugin],
    ['claude', '.claude-plugin/plugin.json', 'name', plugin],
    ['zcode', '.zcode-plugin/plugin.json', 'name', plugin],
    ['antigravity', '.antigravity-plugin/plugin.json', 'name', plugin],
    ['root', 'plugin.json', 'name', plugin],
    ['dsh', 'package.json', 'name', 'liarmttt-tavernweave-dsh'],
  ];
  let portable = false;
  for (const [key, rel, field, identity] of manifests) {
    const obj = json(rel);
    if (!obj || obj[field] !== identity) continue;
    if (key === 'root') portable = obj.$schema === 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json';
    if (versionPattern.test(obj.version)) versions[key] = obj.version;
    else issues.push('invalid-version:' + key);
  }
  const language = json('.tavernweave-language.json');
  if (language) {
    if (language.schemaVersion === 1 && versionPattern.test(language.version) && ['zh-CN', 'en'].includes(language.language)) {
      versions.languageRecord = language.version;
    } else issues.push('invalid-language-record');
  }
  for (const [key, rel] of [['frontDoor', 'host-adapters/tavernweave-front-door.md'],
    ['rules', 'rules/AGENTS.md'], ['prompt', 'assets/front-door.md']]) {
    const found = marker(path.join(base, rel));
    if (found === 'invalid') issues.push('invalid-marker:' + key);
    else if (found) versions[key] = found;
  }
  const distinct = [...new Set(Object.values(versions))];
  if (distinct.length > 1) issues.push('conflicting-file-versions');
  if (!distinct.length) issues.push('unknown-version');
  return {
    versions, version: distinct.length === 1 ? distinct[0] : null,
    codexManifestVersion: (portable ? versions.root : versions.codex) ?? null,
    skillsFound: inventory.length - missingSkills.length, missingSkills, missingPipeline, missingMapTools, missingOceTools,
    sourceSnapshot: date(data?.snapshotVersion), routeMapVersion: date(routes?.snapshotVersion), reviewedAt,
    guideDifferences, damagedGuides, issues,
  };
}

export function compareClients(directories = [], instructions = []) {
  const referenceCopy = inspectClient(ownSkills);
  const roots = directories.length ? directories.map(item => inspectClient(item)) : [referenceCopy];
  const versions = new Set([referenceCopy, ...roots].flatMap(row => Object.values(row.versions)));
  const locations = new Set();
  directories.forEach((dir, index) => {
    if (!roots[index].skillsFound) return;
    const resolved = fs.realpathSync.native(skillsDirectory(dir));
    locations.add(process.platform === 'win32' ? resolved.toLowerCase() : resolved);
  });
  const frontDoors = instructions.map(item => marker(path.resolve(item)));
  for (const entry of frontDoors) if (entry && entry !== 'invalid') versions.add(entry);
  return {
    schemaVersion: 1, evidence: 'local-files-only', hostVerified: false,
    reference: { version: referenceCopy.version, reviewedAt: reviewDate, skillCount: inventory.length, formalGuides: formal.length },
    roots, frontDoors, versionsDiffer: versions.size > 1, multipleCopies: locations.size > 1,
  };
}

if (process.argv[1] && path.resolve(process.argv[1]) === script) {
  const args = process.argv.slice(2);
  const usage = 'node check-client.mjs [--root <package-or-skills-directory>]... [--instructions <file>]...';
  if (args.includes('--help')) console.log(usage);
  else {
    const roots = [], instructions = [];
    for (let i = 0; i < args.length; i += 2) {
      if (!['--root', '--instructions'].includes(args[i]) || !args[i + 1] || args[i + 1].startsWith('--')) {
        console.error(usage);
        process.exit(2);
      }
      (args[i] === '--root' ? roots : instructions).push(args[i + 1]);
    }
    console.log(JSON.stringify(compareClients(roots, instructions), null, 2));
  }
}
