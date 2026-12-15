import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { compareClients, inspectClient } from '../skills/consult-tavernweave-library/scripts/check-client.mjs';

const repo = fileURLToPath(new URL('../', import.meta.url));
const source = JSON.parse(fs.readFileSync(path.join(repo, 'tavernweave-install-manifest.json'), 'utf8'));
const library = 'skills/consult-tavernweave-library/references/';
const write = (dir, key, value) => {
  const target = path.join(dir, key);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.writeFileSync(target, typeof value === 'string' ? value : JSON.stringify(value));
  return target;
};
function fixture(t) {
  const root = fs.mkdtempSync(path.join(process.env.TW_TEST_ROOT || os.tmpdir(), 'tw-client-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  return root;
}

test('the shipped inventory, guides and version labels agree without a host claim', () => {
  const report = compareClients();
  assert.equal(report.hostVerified, false);
  assert.equal(report.reference.version, source.version);
  assert.equal(report.reference.skillCount, source.skillCount);
  assert.equal(report.reference.formalGuides, 31);
  assert.equal(report.roots[0].skillsFound, 24);
  assert.deepEqual(report.roots[0].missingMapTools, []);
  assert.deepEqual(report.roots[0].missingOceTools, []);
  assert.deepEqual(report.roots[0].issues, []);
  assert.deepEqual(report.roots[0], inspectClient(repo));
  assert.equal(report.multipleCopies, false);
  assert.equal(compareClients([repo, path.join(repo, 'skills')]).multipleCopies, false);
});

test('a standalone legacy copy has no inferred version and no unrelated Skill counts', t => {
  const root = fixture(t);
  write(root, 'skills/consult-tavernweave-library/SKILL.md', 'old');
  write(root, 'skills/another-vendor/SKILL.md', 'unrelated');
  const global = write(root, 'AGENTS.md', [
    'private user prose',
    '<!-- tavernweave-host-front-door:begin version=1.8.0 -->',
    'a private preference',
    '<!-- tavernweave-host-front-door:end -->',
  ].join('\r\n'));
  const report = compareClients([repo, path.join(root, 'skills')], [global]);
  const row = report.roots[1];
  assert.equal(row.version, null);
  assert.equal(row.skillsFound, 1);
  assert.ok(row.missingSkills.includes('worldbook-design-and-writing'));
  assert.ok(row.missingPipeline.includes('scripts/tw_card.py'));
  assert.ok(row.missingMapTools.includes('templates/tw_map_exploration.mjs'));
  assert.ok(row.missingOceTools.includes('scripts/oce-console.cmd'));
  assert.ok(row.missingOceTools.includes('scripts/oce-console.html'));
  assert.ok(row.issues.includes('missing-oce-tools'));
  assert.equal(report.multipleCopies, true);
  assert.equal(report.versionsDiffer, true);
  assert.deepEqual(report.frontDoors, ['1.8.0']);
  assert.doesNotMatch(JSON.stringify(report), /private user prose|a private preference|tw-client-/u);
  assert.equal(fs.existsSync(path.join(root, '.tavernweave-language.json')), false);
});

test('package manifests, host rules and language receipts are independent version evidence', t => {
  const root = fixture(t);
  const v = '2.2.0';
  write(root, 'plugin.json', { name: source.package, version: source.version,
    $schema: 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json' });
  write(root, '.codex-plugin/plugin.json', { name: source.package, version: v });
  write(root, '.tavernweave-language.json', { schemaVersion: 1, version: source.version, language: 'zh-CN' });
  assert.ok(inspectClient(root).issues.includes('conflicting-file-versions'));
  assert.equal(inspectClient(root).codexManifestVersion, source.version);
  assert.equal(compareClients([root]).versionsDiffer, true);
  assert.equal(inspectClient(root).version, null);
  const agy = path.join(root, 'agy');
  write(agy, 'plugin.json', { name: source.package, version: source.version });
  write(agy, 'rules/AGENTS.md', fs.readFileSync(path.join(repo, source.hostFrontDoor.managedBlock), 'utf8'));
  assert.equal(inspectClient(agy).versions.rules, source.version);
  const dsh = path.join(root, 'dsh');
  write(dsh, 'package.json', { name: source.dshPlugin.package, version: source.version });
  assert.equal(inspectClient(dsh).versions.dsh, source.version);
});

test('translation, revised source and content drift are three different checks', t => {
  const root = fixture(t);
  const manifest = JSON.parse(fs.readFileSync(path.join(repo, library, 'library-manifest.json'), 'utf8'));
  const guides = manifest.documents.filter(row => row.type === 'st-guide' && row.status === 'formal');
  for (const row of guides) {
    const name = 'skills/consult-tavernweave-library/' + row.path;
    write(root, name, fs.readFileSync(path.join(repo, name), 'utf8'));
  }
  const [translated, changed, damaged] = guides;
  const digest = text => createHash('sha256').update(text).digest('hex');
  translated.translatedFromHash = translated.targetHash;
  translated.targetHash = digest('localization\n');
  write(root, 'skills/consult-tavernweave-library/' + translated.path, 'localization\r\n');
  changed.targetHash = digest('other revision');
  write(root, 'skills/consult-tavernweave-library/' + changed.path, 'other revision');
  write(root, 'skills/consult-tavernweave-library/' + damaged.path, 'unrecorded change');
  write(root, library + 'library-manifest.json', manifest);
  const result = inspectClient(root);
  assert.deepEqual(result.guideDifferences, [changed.id]);
  assert.deepEqual(result.damagedGuides, [damaged.id]);
});
