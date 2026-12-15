import test from 'node:test';
import assert from 'node:assert/strict';
import { TWMapLifecycleGuard, TWPixelHitTester, TWLeaderLineOverlay,
  TWMapStateBridge, TWMapAssetCache } from '../skills/tw-25d-map-builder/templates/tw_map_lifecycle_and_bridge_template.mjs';

test('pixel hit maps displayed scale to intrinsic source and passes transparent pixels', () => {
  const image = { width: 2, height: 2, alpha: [0, 255, 0, 0] };
  const back = { width: 2, height: 2, alpha: [255, 255, 255, 255] };
  const hit = new TWPixelHitTester(null, { sampleAlpha: (img, x, y) => img.alpha[y * img.width + x] });
  const layers = [
    { id: 'back', x: 0, y: 0, width: 200, height: 200, zIndex: 0, image: back },
    { id: 'front', x: 0, y: 0, width: 200, height: 200, zIndex: 1, image },
  ];
  assert.equal(hit.hitTest(150, 25, layers), 'front');
  assert.equal(hit.hitTest(25, 25, layers), 'back');
  assert.equal(hit.hitTest(250, 25, layers), null);
  const atlas = { width: 4, height: 2, alpha: [0, 0, 0, 0, 0, 0, 255, 0] };
  assert.equal(hit.hitTest(50, 150, [{ id: 'atlas', x: 0, y: 0, width: 200, height: 200,
    image: atlas, sourceRect: { x: 2, y: 0, width: 2, height: 2 } }]), 'atlas');
});

test('leader cards stay inside safe viewport and report unavoidable occupancy', () => {
  const overlay = new TWLeaderLineOverlay();
  const camera = { scale: 1, tx: 0, ty: 0 };
  for (const [x, y] of [[5, 5], [315, 5], [5, 475], [315, 475]]) {
    const [layout] = overlay.computeLayout([{ worldX: x, worldY: y }], camera, 320, 480,
      { safeArea: { bottom: 20 } });
    assert.ok(layout.cardRect.x >= 16 && layout.cardRect.y >= 16);
    assert.ok(layout.cardRect.x + layout.cardRect.width <= 304);
    assert.ok(layout.cardRect.y + layout.cardRect.height <= 444);
  }
  const [blocked] = overlay.computeLayout([{ worldX: 160, worldY: 240 }], camera, 320, 480,
    { reservedRects: [{ x: 0, y: 0, width: 320, height: 480 }] });
  assert.equal(blocked.overlapsReserved, true);
  const clustered = overlay.computeLayout([0, 15, 30].map((x) => ({ worldX: x, worldY: 100 })), camera, 320, 480);
  assert.equal(clustered.length, 1);
  const [tiny] = overlay.computeLayout([{ worldX: 20, worldY: 20 }], camera, 50, 50);
  assert.equal(tiny.hidden, true);
});

test('lifecycle coalesces idle redraws and tears down owned resources', () => {
  const frames = new Map();
  let nextId = 0;
  const doc = new EventTarget();
  doc.hidden = false;
  const win = new EventTarget();
  const guard = new TWMapLifecycleGuard({ documentTarget: doc, windowTarget: win,
    raf: (fn) => { frames.set(++nextId, fn); return nextId; },
    cancelRaf: (id) => frames.delete(id) });
  const calls = [];
  guard.invalidate(() => calls.push('old'));
  guard.invalidate(() => calls.push('new'));
  assert.equal(frames.size, 1);
  const [id, cb] = [...frames][0]; frames.delete(id); cb(10);
  assert.deepEqual(calls, ['new']);
  assert.equal(frames.size, 0);
  const canvas = { width: 100, height: 100 };
  let disconnected = 0;
  guard.registerCanvas(canvas);
  guard.registerObserver({ disconnect: () => disconnected++ });
  guard.invalidate(() => calls.push('paused'));
  guard.pause();
  assert.equal(frames.size, 0);
  guard.resume();
  assert.equal(frames.size, 1);
  guard.destroy(); guard.destroy();
  assert.equal(canvas.width, 0);
  assert.equal(disconnected, 1);
  assert.equal(frames.size, 0);
  assert.equal(guard.getDiagnosticsSnapshot().destroyed, true);
});

test('native-style RAF and cancel methods receive their Window owner', () => {
  const win = new EventTarget();
  const doc = new EventTarget();
  doc.hidden = false;
  const frames = new Map();
  let nextId = 0;
  win.requestAnimationFrame = function (callback) {
    assert.equal(this, win);
    frames.set(++nextId, callback);
    return nextId;
  };
  win.cancelAnimationFrame = function (id) {
    assert.equal(this, win);
    frames.delete(id);
  };
  const guard = new TWMapLifecycleGuard({ windowTarget: win, documentTarget: doc });
  guard.invalidate(() => {});
  assert.equal(frames.size, 1);
  guard.pause();
  assert.equal(frames.size, 0);
  guard.resume();
  assert.equal(frames.size, 1);
  guard.destroy();
  assert.equal(frames.size, 0);
});

test('visibility, intersection, and manual pause keep independent gates', () => {
  const frames = new Map();
  let nextId = 0, observer;
  const doc = new EventTarget();
  doc.hidden = false;
  const transitions = [];
  class MockIntersectionObserver {
    constructor(callback) { this.callback = callback; observer = this; }
    observe() {}
    disconnect() {}
    emit(isIntersecting) { this.callback([{ isIntersecting }]); }
  }
  const guard = new TWMapLifecycleGuard({ documentTarget: doc, windowTarget: new EventTarget(),
    rootElement: {}, intersectionObserverFactory: MockIntersectionObserver,
    raf: (callback) => { frames.set(++nextId, callback); return nextId; },
    cancelRaf: (id) => frames.delete(id),
    onPause: (reason) => transitions.push(`pause:${reason}`),
    onResume: (reason) => transitions.push(`resume:${reason}`) });
  doc.hidden = true;
  doc.dispatchEvent(new Event('visibilitychange'));
  guard.invalidate(() => {});
  observer.emit(true);
  assert.equal(guard.paused, true);
  assert.equal(frames.size, 0);
  observer.emit(false);
  doc.hidden = false;
  doc.dispatchEvent(new Event('visibilitychange'));
  assert.equal(guard.paused, true);
  assert.equal(frames.size, 0);
  observer.emit(true);
  assert.equal(guard.paused, false);
  assert.equal(frames.size, 1);
  guard.pause();
  observer.emit(false);
  observer.emit(true);
  assert.equal(guard.paused, true);
  assert.equal(frames.size, 0);
  guard.resume();
  assert.equal(guard.paused, false);
  assert.deepEqual(transitions, ['pause:document-hidden', 'resume:in-viewport',
    'pause:manual', 'resume:manual']);
  guard.destroy();
  observer.emit(false);
  observer.emit(true);
  assert.equal(guard.paused, true);
  assert.equal(frames.size, 0);
  assert.equal(transitions.length, 4);
});

test('long frame diagnostics exclude idle time and measure scheduled work', () => {
  let clock = 0, nextId = 0;
  const frames = new Map();
  const guard = new TWMapLifecycleGuard({ windowTarget: new EventTarget(), documentTarget: new EventTarget(),
    now: () => clock,
    raf: (callback) => { frames.set(++nextId, callback); return nextId; },
    cancelRaf: (id) => frames.delete(id) });
  const fire = () => { const [id, callback] = [...frames][0]; frames.delete(id); callback(clock); };
  guard.invalidate(() => {});
  clock = 16; fire();
  clock = 10000;
  guard.invalidate(() => {});
  clock = 10016; fire();
  assert.deepEqual(guard.getDiagnosticsSnapshot().longFramesOver65ms, []);
  guard.requestFrame(() => {});
  clock = 10100; fire();
  guard.requestFrame(() => { clock += 80; });
  clock = 10116; fire();
  assert.deepEqual(guard.getDiagnosticsSnapshot().longFramesOver65ms.map((item) => item.kind),
    ['scheduling-delay', 'callback-duration']);
  guard.destroy();
});

test('state bridge swaps occupied slots, preserves records, saves before publication', async () => {
  let saved = null;
  const order = [];
  const storage = { load: () => saved, save: (value) => { saved = structuredClone(value); order.push('save'); } };
  const bridge = new TWMapStateBridge({ storage, events: { publish: () => order.push('publish') },
    initialProperties: { a: { slotId: 0, operationMode: 'public_shop' },
      b: { slotId: 2, operationMode: 'private_stronghold' } } });
  await bridge.ready;
  await bridge.assignPropertyToSlot('a', 2);
  assert.equal(bridge.getProperty('b').slotId, 0);
  assert.deepEqual(order, ['save', 'publish']);
  await assert.rejects(bridge.assignPropertyToSlot('c', 2), /occupied/);
  assert.equal(bridge.getProperty('a').slotId, 2);
  assert.equal(bridge.getProperty('b').slotId, 0);
  await bridge.toggleOperationMode('a');
  assert.equal(bridge.getProperty('a').operationMode, 'private_stronghold');
  await bridge.setPropertyVariant('a', 'renovated');
  assert.equal(bridge.getProperty('a').variant, 'renovated');
  const restored = new TWMapStateBridge({ storage });
  await restored.ready;
  assert.equal(restored.getProperty('b').slotId, 0);
});

test('asset cache is local, versioned, and reuses object URL', async () => {
  const stored = new Map();
  const revoked = [];
  let created = 0, loaded = 0;
  const cache = new TWMapAssetCache({ namespace: 'card-1', storage: {
    get: (key) => stored.get(key), put: (key, blob) => stored.set(key, blob),
  }, blobUrlApi: { createObjectURL: () => `blob:test-${++created}`,
    revokeObjectURL: (url) => revoked.push(url) } });
  const loader = () => { loaded++; return { bytes: 'synthetic-image' }; };
  const first = await cache.getOrCacheTextureBlobUrl('night', loader, { version: 'v1' });
  assert.equal(await cache.getOrCacheTextureBlobUrl('night', loader, { version: 'v1' }), first);
  assert.equal(loaded, 1);
  assert.notEqual(await cache.getOrCacheTextureBlobUrl('night', loader, { version: 'v2' }), first);
  assert.equal(loaded, 2);
  cache.destroy();
  assert.equal(revoked.length, 2);
  await assert.rejects(cache.getOrCacheTextureBlobUrl('day', loader), /destroyed/);
});

test('parallel asset requests share one local load', async () => {
  let calls = 0;
  const cache = new TWMapAssetCache({ blobUrlApi: { createObjectURL: () => 'blob:parallel', revokeObjectURL() {} } });
  const loader = async () => { calls++; await Promise.resolve(); return { pixels: [255] }; };
  const result = await Promise.all([cache.getOrCacheTextureBlobUrl('x', loader),
    cache.getOrCacheTextureBlobUrl('x', loader)]);
  assert.deepEqual(result, ['blob:parallel', 'blob:parallel']);
  assert.equal(calls, 1);
  cache.destroy();
});
