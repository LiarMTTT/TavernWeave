import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { startOceConsole, safeLifecycle, safeSnapshot, readSavedSnapshot } from '../skills/sillytavern-runtime-debug/scripts/oce-console.mjs';

const root = process.env.OCE_TEST_ROOT || path.join(os.tmpdir(), 'tw-oce-console-tests');
fs.mkdirSync(root, { recursive: true });

test('生命周期合同区分静态声明与运行时观测，快照无 PIN', () => {
  const input = { schemaVersion: 1, sampledAt: '2026-12-15T00:00:00.000Z', durationMs: 1200,
    totals: { frames: 2, observed: 1, unavailable: 0, flagged: 1 },
    rows: [{ floor: 3, frame: 1, access: 'static', state: 'detached', intervals: 0, rafLoops: 0, timeouts: 0,
      minPeriodMs: null, calls: 0, maxTaskMs: null, cleanup: 'unknown',
      declared: { intervals: 1, rafLoops: 0, timeouts: 0, minPeriodMs: 20, hasCleanup: false },
      flags: ['declared-short', 'bad-flag'], secret: 'remove-me' }] };
  const actual = safeLifecycle(input);
  assert.equal(actual.rows[0].declared.minPeriodMs, 20);
  assert.equal(actual.rows[0].calls, 0);
  assert.deepEqual(actual.rows[0].flags, ['declared-short']);
  assert.equal(JSON.stringify(actual).includes('remove-me'), false);
  assert.equal(JSON.stringify(safeSnapshot({ pin: '123456', perfMetrics: { lifecycle: input, fps: 57, secret: 'hidden' } })).includes('123456'), false);
  assert.equal(JSON.stringify(safeSnapshot({ perfMetrics: { lifecycle: input, secret: 'hidden' } })).includes('hidden'), false);
  const malformed = { ...input, sampledAt: 'private-fixture', rows: [null, {}, ...Array(40).fill(input.rows[0])] };
  const filtered = safeLifecycle(malformed);
  assert.equal(filtered.sampledAt, null);
  assert.equal(filtered.rows.length, 30);
  assert.equal(safeLifecycle({ ...input, rows: Array(80).fill(input.rows[0]) }).rows.length, 32);
  assert.equal(safeSnapshot({ updatedAt: '2026-02-31T00:00:00.000Z' }).updatedAt, null);
  assert.equal(safeSnapshot({ perfMetrics: { fps: -1 } }).performance.fps, null);
});

test('本机窗口默认不启 Hub，控制跨源拦截，主动启动后复用原 Hub ingest', async () => {
  const outputDir = fs.mkdtempSync(path.join(root, 'receiver-'));
  const app = await startOceConsole({ port: 0, open: false, outputDir, receiverHost: '127.0.0.1', receiverPort: 0 });
  try {
    assert.equal(app.getHub(), null);
    const page = await (await fetch(app.url)).text();
    assert.match(page, /电脑诊断台/);
    const token = page.match(/const TOKEN = '([a-f0-9]+)'/)?.[1];
    assert.ok(token);
    const endpoint = new URL(app.url);
    const request = (route, body = {}, origin = endpoint.origin, control = token) => fetch(new URL(route, app.url), {
      method: 'POST', headers: { Origin: origin, 'X-OCE-Control': control, 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    assert.equal((await request('api/state', {}, 'http://evil.invalid')).status, 403);
    assert.equal((await request('api/state', {}, endpoint.origin, 'wrong')).status, 403);
    const initial = await (await request('api/state')).json();
    assert.equal(initial.receiver, 'stopped');
    assert.equal(initial.pin, null);
    assert.equal((await request('api/start', { mode: 'local' })).status, 200);
    const hub = app.getHub();
    assert.ok(hub);
    assert.equal(hub.mode, 'local');
    assert.equal(fs.existsSync(path.join(outputDir, 'active-hub-session.json')), false);
    const hello = await (await fetch('http://127.0.0.1:' + hub.port + '/oce-hub/hello', { headers: { 'X-OCE-Pin': hub.pin } })).json();
    assert.equal(hello.statsOnly, true);
    assert.equal((await fetch('http://127.0.0.1:' + hub.port + '/oce-hub/command', { method: 'POST', headers: { 'X-OCE-Pin': hub.pin, 'Content-Type': 'application/json' }, body: '{}' })).status, 403);
    const state = await (await request('api/state')).json();
    assert.equal(state.pin, hub.pin);
    const lifecycle = { schemaVersion: 1, sampledAt: new Date().toISOString(), durationMs: 100,
      totals: { frames: 1, observed: 1, unavailable: 0, flagged: 0 },
      rows: [{ floor: 7, frame: 0, access: 'observed', state: 'active', intervals: 1, rafLoops: 0,
        timeouts: 0, minPeriodMs: 100, calls: 1, maxTaskMs: 5, cleanup: 'observed', flags: [] }] };
    const ingest = await fetch('http://127.0.0.1:' + hub.port + '/oce-hub/ingest', {
      method: 'POST', headers: { 'X-OCE-Pin': hub.pin, 'Content-Type': 'application/json' },
      body: JSON.stringify({ environment: { chat: 'private' }, events: [{ text: 'private' }], perfMetrics: { fps: 58, lifecycle, secret: 'private' } }),
    });
    assert.equal(ingest.status, 200);
    const received = await (await request('api/state')).json();
    assert.equal(received.performance.fps, 58);
    assert.equal(received.lifecycle.rows[0].floor, 7);
    assert.equal(JSON.stringify(received).includes('private'), false);
    assert.equal(hub.state.logs.length, 0);
    assert.deepEqual(hub.state.environment, {});
    const heartbeat = await fetch('http://127.0.0.1:' + hub.port + '/oce-hub/ingest', {
      method: 'POST', headers: { 'X-OCE-Pin': hub.pin, 'Content-Type': 'application/json' },
      body: JSON.stringify({ perfMetrics: { fps: 59, secret: 'still-private' }, events: [{ text: 'still-private' }] }),
    });
    assert.equal(heartbeat.status, 200);
    const afterHeartbeat = await (await request('api/state')).json();
    assert.equal(afterHeartbeat.performance.fps, 59);
    assert.equal(afterHeartbeat.lifecycle.rows[0].floor, 7);
    const lifecycleOnly = await fetch('http://127.0.0.1:' + hub.port + '/oce-hub/ingest', {
      method: 'POST', headers: { 'X-OCE-Pin': hub.pin, 'Content-Type': 'application/json' },
      body: JSON.stringify({ perfMetrics: { lifecycle: { ...lifecycle, sampledAt: new Date().toISOString() } } }),
    });
    assert.equal(lifecycleOnly.status, 200);
    const afterLifecycleOnly = await (await request('api/state')).json();
    assert.equal(afterLifecycleOnly.performance.fps, 59);
    assert.ok(afterHeartbeat.fpsAt);
    assert.equal(afterLifecycleOnly.fpsAt, afterHeartbeat.fpsAt);
    assert.equal(afterLifecycleOnly.lifecycle.rows[0].floor, 7);
    const onDisk = JSON.parse(fs.readFileSync(path.join(outputDir, 'latest-telemetry.json'), 'utf8'));
    assert.deepEqual(Object.keys(onDisk).sort(), ['perfMetrics', 'updatedAt']);
    assert.equal(onDisk.perfMetrics.lifecycle.rows[0].floor, 7);
    assert.equal(JSON.stringify(onDisk).includes('private'), false);
    assert.equal(JSON.stringify(onDisk).includes(hub.pin), false);
    const exported = await (await request('api/export')).text();
    const savedExport = path.join(outputDir, 'oce-lifecycle-snapshot.json');
    fs.writeFileSync(savedExport, exported);
    assert.deepEqual(readSavedSnapshot(savedExport), readSavedSnapshot(path.join(outputDir, 'latest-telemetry.json')));
    assert.equal(exported.includes(hub.pin), false);
    assert.equal(exported.includes('"floor": 7'), true);
    assert.equal((await request('api/stop')).status, 200);
    assert.equal(app.getHub(), null);
    const stopped = await (await request('api/state')).json();
    assert.equal(stopped.pin, null);
    assert.equal(stopped.lifecycle.rows[0].floor, 7);
    assert.equal(stopped.receiver, 'stopped');
    assert.equal((await request('api/start', { mode: 'local' })).status, 200);
    const fresh = await (await request('api/state')).json();
    assert.equal(fresh.updatedAt, null);
    assert.equal(fresh.lifecycle, null);
    assert.equal(fresh.performance.fps, null);
    assert.equal(fresh.advanced, null);
    assert.equal((await request('api/stop')).status, 200);

    // The ordinary view cannot silently change into a log receiver.
    assert.equal((await request('api/start', { profile: 'advanced' })).status, 400);
    assert.equal(app.getHub(), null);
    assert.equal((await request('api/start', { profile: 'advanced', confirmLogs: true })).status, 200);
    const debug = app.getHub();
    assert.equal(debug.mode, 'local');
    assert.equal(path.dirname(debug.outDir), outputDir);
    assert.match(path.basename(debug.outDir), /^advanced-/);
    assert.ok(!fs.existsSync(path.join(debug.outDir, 'active-hub-session.json')));
    const post = (route, body) => fetch('http://127.0.0.1:' + debug.port + '/oce-hub/' + route, {
      method: 'POST', headers: { 'X-OCE-Pin': debug.pin, 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    const receivedLog = await post('ingest', { events: [{ level: 'INFO', message: 'demo-only' }], perfMetrics: { fps: 48 } });
    assert.deepEqual((await receivedLog.json()).commands, []);
    assert.equal((await post('command', {})).status, 403);
    assert.equal((await post('artifact', { kind: 'screenshot', payload: { layoutMap: { checks: { visibleMesCount: 4 } } } })).status, 200);
    assert.equal((await post('artifact', { kind: 'ab-report', payload: {
      oceOn: { avgFps: 54, liveIframes: 2, note: 'demo-only' },
      nativeOff: { avgFps: 33, liveIframes: 4 },
    } })).status, 200);
    const data = await (await request('api/state')).json();
    assert.equal(data.advanced.logCount, 1);
    assert.ok(data.advanced.layoutAt);
    assert.equal(data.advanced.screenshotAt, null);
    assert.ok(data.advanced.reportAt);
    assert.equal(data.advanced.comparison.oceOn.avgFps, 54);
    assert.equal(data.advanced.comparison.nativeOff.thermalLoadScore, null);
    assert.ok(!JSON.stringify(data).includes('demo-only'));
    const stats = await (await request('api/export')).json();
    assert.equal(stats.performance.fps, 48);
    assert.equal(stats.advanced, undefined);
    assert.ok(!JSON.stringify(stats).includes('demo-only'));
    assert.equal(readSavedSnapshot(path.join(outputDir, 'latest-telemetry.json')).performance.fps, 59);
    await request('api/stop');
    assert.equal((await request('api/start', { profile: 'advanced' })).status, 400);
    await request('api/start', {});
    const again = await (await request('api/state')).json();
    assert.equal(again.advanced, null);
    assert.equal(again.updatedAt, null);
  } finally {
    await app.close();
  }
});

test('Agent reads disk or exported statistics and rejects unrelated or undated files', () => {
  const file = path.join(fs.mkdtempSync(path.join(root, 'reader-')), 'input.json');
  const updatedAt = '2026-12-15T10:00:00.000Z';
  for (const data of [{}, { updatedAt, performance: {} }, { updatedAt, notes: 'unrelated' }, { perfMetrics: { fps: 20 } }]) {
    fs.writeFileSync(file, JSON.stringify(data));
    assert.throws(() => readSavedSnapshot(file), /Missing OCE/);
  }
  fs.writeFileSync(file, '\uFEFF' + JSON.stringify({ updatedAt, performance: { fps: 0 }, recentLogs: ['omitted'] }));
  const saved = readSavedSnapshot(file);
  assert.equal(saved.performance.fps, 0);
  assert.equal(saved.receiver, 'offline');
  assert.equal(saved.recentLogs, undefined);
});
