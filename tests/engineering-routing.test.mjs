import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import { queryLibrary } from '../skills/consult-tavernweave-library/scripts/query-library.mjs';

const documents = (result) => result.documents.map(({ id }) => id);
const fitReference = '../orchestrate-project-blueprint/references/frontend-fit.md';
const qualityReference = 'references/frontend-design-quality.md';

test('same-floor frontend terms reach C5 without spreading to unrelated guides', () => {
  for (const intent of ['同层前端', '同层式前端', '单楼层前端', '同层UI', 'same-floor frontend', 'single floor frontend', 'same-floor UI']) {
    const result = queryLibrary({ intent, catalogLimit: 0 });
    assert.deepEqual(result.routeIds, ['sillytavern-embedded-ui'], intent);
    assert.deepEqual(documents(result), ['ST-C5'], intent);
    assert.deepEqual(result.workflowReferences, [fitReference, qualityReference], intent);
    assert.equal(result.snapshotVersion, '2026-08-18');
    assert.equal(result.routeMapVersion, '2026-12-15');
  }
  const explicit = queryLibrary({ skill: 'sillytavern-embedded-ui', intent: 'same floor frontend', catalogLimit: 0 });
  assert.deepEqual(documents(explicit), ['ST-C5']);
  const docs = fs.readFileSync(new URL('../skills/consult-tavernweave-library/references/library-usage.md', import.meta.url), 'utf8');
  const receipt = JSON.parse(docs.match(/```json\s+([\s\S]*?)```/u)[1]);
  assert.deepEqual(receipt, explicit);
});

test('standalone frontend terms reach C6 through the existing fit decision', () => {
  for (const intent of ['独立前端', '角色卡独立应用', 'standalone frontend', 'independent frontend', 'standalone UI', 'rolecard standalone app']) {
    const result = queryLibrary({ intent, catalogLimit: 0 });
    assert.deepEqual(result.routeIds, ['orchestrate-project-blueprint'], intent);
    assert.deepEqual(documents(result), ['ST-C6'], intent);
    assert.deepEqual(result.workflowReferences, [fitReference, qualityReference], intent);
  }
  const explicit = queryLibrary({ skill: 'orchestrate-project-blueprint', intent: '独立前端', catalogLimit: 0 });
  assert.deepEqual(documents(explicit), ['ST-C6']);
  assert.deepEqual(queryLibrary({ intent: '角色卡独立前端状态栏', catalogLimit: 0 }).routeIds, ['orchestrate-project-blueprint']);
});

test('precise routes coexist when comparing surfaces and do not change ordinary tasks', () => {
  const comparison = queryLibrary({ intent: '比较同层前端和独立前端', catalogLimit: 0 });
  assert.deepEqual(comparison.routeIds, ['sillytavern-embedded-ui', 'orchestrate-project-blueprint']);
  assert.deepEqual(documents(comparison), ['ST-C5', 'ST-C6']);
  for (const intent of ['状态栏', '设计角色卡', '前端沙盒', 'same floor', 'independent']) {
    const result = queryLibrary({ intent, catalogLimit: 0 });
    assert.ok(!documents(result).includes('ST-C5'), intent);
    assert.ok(!documents(result).includes('ST-C6'), intent);
  }
});

test('database-compatible same-floor research keeps C8 experimental', () => {
  const query = { intent: '数据库兼容同层前端', catalogLimit: 0 };
  const stable = queryLibrary(query);
  assert.deepEqual(stable.routeIds, ['sillytavern-database-rolecards']);
  assert.deepEqual(documents(stable), ['ST-C4', 'ST-C7']);
  const experimental = queryLibrary({ ...query, includeExperimental: true });
  assert.deepEqual(documents(experimental), ['ST-C4', 'ST-C7', 'ST-C8']);
  assert.ok(!documents(experimental).includes('ST-C5'));
});

test('every formal ST guide is addressable by a route or focused topic', () => {
  const root = new URL('../skills/consult-tavernweave-library/references/', import.meta.url);
  const routeMap = JSON.parse(fs.readFileSync(new URL('route-map.json', root), 'utf8'));
  const manifest = JSON.parse(fs.readFileSync(new URL('library-manifest.json', root), 'utf8'));
  const reachable = new Set([
    ...routeMap.routes.flatMap((route) => [...route.guides || [], ...route.experimentalGuides || []]),
    ...routeMap.guideTopics.flatMap((topic) => topic.guides),
  ]);
  const missing = manifest.documents.filter((record) => record.type === 'st-guide' && record.status === 'formal' && !reachable.has(record.id));
  assert.deepEqual(missing.map((record) => record.id), []);
  const review = JSON.parse(fs.readFileSync(new URL('engineering-review.json', root), 'utf8'));
  const formal = manifest.documents.filter((r) => r.type === 'st-guide' && r.status === 'formal');
  assert.equal(formal.length, 31);
  assert.deepEqual(Object.keys(review.guides).sort(), formal.map((r) => r.id).sort());
  assert.equal(review.sourceSnapshot, manifest.snapshotVersion);
  assert.equal(review.hostVerified, false);
});

test('review notes stay scoped to returned formal guides, apart from the original snapshot', () => {
  const result = queryLibrary({ intent: '数据库兼容同层前端', includeExperimental: true, write: true });
  assert.deepEqual(documents(result), ['ST-A0', 'ST-C4', 'ST-C7', 'ST-C8']);
  const review = result.engineeringReview;
  assert.equal(review.scope, 'targeted-source-review');
  assert.equal(review.hostVerified, false);
  assert.ok(review.reviewedAt > result.snapshotVersion);
  assert.deepEqual(review.guides.map(({ id }) => id), ['ST-C4', 'ST-C7']);
  assert.ok(review.guides.every(row => row.check.includes('SQLite') && row.sources.length));
  assert.equal(queryLibrary({ skill: 'build-work-library', write: true }).engineeringReview, null);
});
