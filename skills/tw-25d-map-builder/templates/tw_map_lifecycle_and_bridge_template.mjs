/**
 * TW map runtime reference module. No network, telemetry, host API or persistent
 * client configuration is accessed here. The caller owns rendering and adapters.
 */
const clamp = (value, min, max) => Math.min(Math.max(value, min), max);

export class TWMapLifecycleGuard {
  constructor({ onPause = null, onResume = null, rootElement = null, windowTarget = globalThis.window,
    documentTarget = globalThis.document, raf = windowTarget?.requestAnimationFrame ?? globalThis.requestAnimationFrame,
    cancelRaf = windowTarget?.cancelAnimationFrame ?? globalThis.cancelAnimationFrame,
    now = () => globalThis.performance?.now() ?? Date.now(),
    intersectionObserverFactory = globalThis.IntersectionObserver } = {}) {
    this.onPause = onPause;
    this.onResume = onResume;
    // Browser RAF methods require their Window receiver (Illegal invocation otherwise).
    this.raf = typeof raf === 'function' ? (callback) => raf.call(windowTarget ?? globalThis, callback) : null;
    this.cancelRaf = typeof cancelRaf === 'function' ? (id) => cancelRaf.call(windowTarget ?? globalThis, id) : null;
    this.now = now;
    this.abortController = new AbortController();
    this.observers = new Set();
    this.rafIds = new Set();
    this.timers = new Set();
    this.canvases = new Set();
    this.blobUrls = new Set();
    this.cleanups = new Set();
    this.destroyed = false;
    this.documentHidden = Boolean(documentTarget?.hidden);
    this.outsideViewport = false;
    this.manualPaused = false;
    this.paused = this.documentHidden;
    this.pendingDraw = null;
    this.longFramesOver65ms = [];
    if (windowTarget?.addEventListener) {
      for (const event of ['pagehide', 'beforeunload', 'st-oce:teardown']) {
        windowTarget.addEventListener(event, () => this.destroy(event), { signal: this.signal });
      }
    }
    documentTarget?.addEventListener?.('visibilitychange', () => {
      this.documentHidden = Boolean(documentTarget.hidden);
      this._syncPause(this.documentHidden ? 'document-hidden' : 'document-visible');
    }, { signal: this.signal });
    if (rootElement && typeof intersectionObserverFactory === 'function') {
      const observer = new intersectionObserverFactory((entries) => {
        this.outsideViewport = !entries[0]?.isIntersecting;
        this._syncPause(this.outsideViewport ? 'out-of-viewport' : 'in-viewport');
      });
      observer.observe(rootElement);
      this.registerObserver(observer);
    }
  }

  get signal() { return this.abortController.signal; }
  registerObserver(observer) { if (this.destroyed) observer?.disconnect?.(); else if (observer) this.observers.add(observer); return observer; }
  registerCanvas(canvas) { if (this.destroyed) throw new Error('Map lifecycle already destroyed'); if (canvas) this.canvases.add(canvas); return canvas; }
  registerBlobUrl(url) { if (this.destroyed) { URL.revokeObjectURL(url); return url; } if (url?.startsWith?.('blob:')) this.blobUrls.add(url); return url; }
  registerCleanup(cleanup) { if (this.destroyed) cleanup(); else this.cleanups.add(cleanup); return cleanup; }

  requestFrame(callback) {
    if (this.destroyed || this.paused) return null;
    if (typeof this.raf !== 'function' || typeof this.cancelRaf !== 'function') throw new Error('requestAnimationFrame adapter required');
    const requestedAt = this.now();
    const id = this.raf((ts) => {
      this.rafIds.delete(id);
      if (this.destroyed || this.paused) return;
      const scheduledMs = this.now() - requestedAt;
      if (scheduledMs > 65) this._recordLongFrame(scheduledMs, 'scheduling-delay');
      const startedAt = this.now();
      try { callback(ts); }
      finally {
        const durationMs = this.now() - startedAt;
        if (durationMs > 65) this._recordLongFrame(durationMs, 'callback-duration');
      }
    });
    this.rafIds.add(id);
    return id;
  }

  /** Coalesces redraw requests. Static scenes leave no running RAF loop. */
  invalidate(draw) {
    if (this.destroyed) return;
    this.pendingDraw = draw;
    if (this.paused || this.drawScheduled) return;
    this.drawScheduled = true;
    this.requestFrame((ts) => {
      this.drawScheduled = false;
      const callback = this.pendingDraw;
      this.pendingDraw = null;
      callback?.(ts);
    });
  }

  setManagedTimeout(fn, ms) {
    if (this.destroyed) return null;
    const timer = { type: 'timeout', id: null };
    timer.id = setTimeout(() => { this.timers.delete(timer); if (!this.destroyed && !this.paused) fn(); }, ms);
    this.timers.add(timer);
    return timer.id;
  }
  setManagedInterval(fn, ms) {
    if (this.destroyed) return null;
    const timer = { type: 'interval', id: setInterval(() => { if (!this.destroyed && !this.paused) fn(); }, ms) };
    this.timers.add(timer);
    return timer.id;
  }
  pause(reason = 'manual') {
    if (this.destroyed) return;
    this.manualPaused = true;
    this._syncPause(reason);
  }
  resume(reason = 'manual') {
    if (this.destroyed) return;
    this.manualPaused = false;
    this._syncPause(reason);
  }
  _syncPause(reason) {
    if (this.destroyed) return;
    const shouldPause = this.documentHidden || this.outsideViewport || this.manualPaused;
    if (shouldPause === this.paused) return;
    this.paused = shouldPause;
    if (shouldPause) {
      for (const id of this.rafIds) this.cancelRaf(id);
      this.rafIds.clear();
      this.drawScheduled = false;
      this.onPause?.(reason);
    } else {
      this.onResume?.(reason);
      if (this.pendingDraw) this.invalidate(this.pendingDraw);
    }
  }
  _recordLongFrame(durationMs, kind) {
    this.longFramesOver65ms.push({ durationMs, kind });
    if (this.longFramesOver65ms.length > 60) this.longFramesOver65ms.shift();
  }
  destroy(reason = 'manual') {
    if (this.destroyed) return;
    this.destroyed = true;
    this.paused = true;
    this.abortController.abort(reason);
    for (const observer of this.observers) observer.disconnect?.();
    this.observers.clear();
    for (const id of this.rafIds) this.cancelRaf(id);
    this.rafIds.clear();
    for (const timer of this.timers) (timer.type === 'interval' ? clearInterval : clearTimeout)(timer.id);
    this.timers.clear();
    for (const canvas of this.canvases) { try { canvas.width = 0; canvas.height = 0; } catch { /* detached canvas */ } }
    this.canvases.clear();
    for (const url of this.blobUrls) URL.revokeObjectURL(url);
    this.blobUrls.clear();
    for (const cleanup of this.cleanups) { try { cleanup(); } catch { /* continue teardown */ } }
    this.cleanups.clear();
    this.pendingDraw = null;
  }
  getDiagnosticsSnapshot() {
    return { destroyed: this.destroyed, paused: this.paused, activeObservers: this.observers.size,
      activeRafs: this.rafIds.size, activeTimers: this.timers.size, trackedCanvases: this.canvases.size,
      trackedBlobUrls: this.blobUrls.size, longFramesOver65ms: this.longFramesOver65ms.slice(-20) };
  }
}

export class TWPixelHitTester {
  constructor(lifecycleGuard = null, { alphaThreshold = 24, canvasFactory = () => document.createElement('canvas'), sampleAlpha = null } = {}) {
    this.alphaThreshold = alphaThreshold;
    this.sampleAlpha = sampleAlpha;
    if (!sampleAlpha) {
      this.hitCanvas = canvasFactory();
      this.hitCanvas.width = this.hitCanvas.height = 1;
      this.hitCtx = this.hitCanvas.getContext('2d', { willReadFrequently: true });
      if (!this.hitCtx) throw new Error('2D hit-testing context unavailable');
      lifecycleGuard?.registerCanvas(this.hitCanvas);
    }
  }
  hitTest(worldX, worldY, layers) {
    if (!Number.isFinite(worldX) || !Number.isFinite(worldY)) return null;
    for (const layer of [...layers].sort((a, b) => (b.zIndex ?? 0) - (a.zIndex ?? 0))) {
      if (!layer.image || !(layer.width > 0 && layer.height > 0)) continue;
      const lx = worldX - layer.x;
      const ly = worldY - layer.y;
      if (lx < 0 || ly < 0 || lx >= layer.width || ly >= layer.height) continue;
      const image = layer.image;
      const rect = layer.sourceRect ?? { x: 0, y: 0, width: image.naturalWidth ?? image.videoWidth ?? image.width,
        height: image.naturalHeight ?? image.videoHeight ?? image.height };
      if (!(rect.width > 0 && rect.height > 0)) continue;
      const sx = Math.floor(rect.x + lx / layer.width * rect.width);
      const sy = Math.floor(rect.y + ly / layer.height * rect.height);
      let alpha;
      if (this.sampleAlpha) alpha = this.sampleAlpha(image, sx, sy, layer);
      else {
        this.hitCtx.clearRect(0, 0, 1, 1);
        // Source coordinates are in intrinsic image pixels, even if the layer is scaled.
        this.hitCtx.drawImage(image, sx, sy, 1, 1, 0, 0, 1, 1);
        alpha = this.hitCtx.getImageData(0, 0, 1, 1).data[3];
      }
      if (alpha >= this.alphaThreshold) return layer.id;
    }
    return null;
  }
}

const overlapArea = (a, b) => Math.max(0, Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x)) *
  Math.max(0, Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y));

export class TWLeaderLineOverlay {
  constructor({ clusterRadiusPx = 18, diagDx = 26, diagDy = 34, baseShelfPx = 46,
    avatarStepPx = 30, cardHeightPx = 38, marginPx = 16 } = {}) {
    Object.assign(this, { clusterRadiusPx, diagDx, diagDy, baseShelfPx, avatarStepPx, cardHeightPx, marginPx });
  }
  computeLayout(pins, camera, viewportWidth, viewportHeight, { safeArea = {}, reservedRects = [] } = {}) {
    const projected = pins.map((pin) => ({ ...pin, sx: pin.worldX * camera.scale + camera.tx,
      sy: pin.worldY * camera.scale + camera.ty }));
    // Connected components make clustering independent of input order.
    const groups = [];
    const visited = new Set();
    for (let i = 0; i < projected.length; i++) {
      if (visited.has(i)) continue;
      const queue = [i], members = [];
      visited.add(i);
      while (queue.length) {
        const index = queue.shift();
        members.push(projected[index]);
        for (let j = 0; j < projected.length; j++) {
          if (!visited.has(j) && Math.hypot(projected[index].sx - projected[j].sx,
            projected[index].sy - projected[j].sy) < this.clusterRadiusPx) { visited.add(j); queue.push(j); }
        }
      }
      groups.push(members);
    }
    const left = this.marginPx + (safeArea.left ?? 0), top = this.marginPx + (safeArea.top ?? 0);
    const right = viewportWidth - this.marginPx - (safeArea.right ?? 0);
    const bottom = viewportHeight - this.marginPx - (safeArea.bottom ?? 0);
    const occupied = [...reservedRects];
    return groups.map((members) => {
      const anchor = { x: members.reduce((sum, p) => sum + p.sx, 0) / members.length,
        y: members.reduce((sum, p) => sum + p.sy, 0) / members.length };
      const maxWidth = Math.max(0, right - left);
      if (maxWidth < this.baseShelfPx || bottom - top < this.cardHeightPx) {
        return { anchor, hidden: true, reason: 'insufficient-viewport', visibleMembers: [], overflowCount: members.length };
      }
      const visibleCount = Math.min(4, members.length, 1 + Math.floor((maxWidth - this.baseShelfPx) / this.avatarStepPx));
      const overflowCount = members.length - visibleCount;
      const badgeWidth = overflowCount > 0 && maxWidth >= this.baseShelfPx + (visibleCount - 1) * this.avatarStepPx + 24 ? 24 : 0;
      const shelfWidth = this.baseShelfPx + (visibleCount - 1) * this.avatarStepPx + badgeWidth;
      const options = [];
      for (const dirX of [1, -1]) for (const dirY of [-1, 1]) {
        const wantedX = anchor.x + dirX * this.diagDx;
        const wantedY = anchor.y + dirY * this.diagDy;
        const elbowX = dirX === 1 ? clamp(wantedX, left, right - shelfWidth) : clamp(wantedX, left + shelfWidth, right);
        const elbowY = dirY === -1 ? clamp(wantedY, top + this.cardHeightPx, bottom) :
          clamp(wantedY, top, bottom - this.cardHeightPx);
        const card = { x: dirX === 1 ? elbowX : elbowX - shelfWidth,
          y: dirY === -1 ? elbowY - this.cardHeightPx : elbowY,
          width: shelfWidth, height: this.cardHeightPx };
        const displaced = Math.abs(elbowX - wantedX) + Math.abs(elbowY - wantedY);
        const collisions = occupied.reduce((sum, box) => sum + overlapArea(card, box), 0);
        options.push({ dirX, dirY, elbowX, elbowY, card, score: collisions * 100 + displaced });
      }
      options.sort((a, b) => a.score - b.score);
      const best = options[0];
      const overlapsReserved = occupied.some((rect) => overlapArea(best.card, rect) > 0);
      occupied.push(best.card);
      const elbow = { x: best.elbowX, y: best.elbowY };
      const shelfEnd = { x: best.elbowX + best.dirX * shelfWidth, y: best.elbowY };
      return { anchor, elbow, shelfEnd, cardRect: best.card, dirX: best.dirX, dirY: best.dirY,
        svgPoints: `${anchor.x.toFixed(1)},${anchor.y.toFixed(1)} ${elbow.x.toFixed(1)},${elbow.y.toFixed(1)} ${shelfEnd.x.toFixed(1)},${shelfEnd.y.toFixed(1)}`,
        visibleMembers: members.slice(0, visibleCount), overflowCount,
        overlapsReserved };
    });
  }
}

function cloneProperties(properties) { return Object.fromEntries(Object.entries(properties).map(([id, value]) => [id, { ...value }])); }
function validateProperties(properties) {
  const slots = new Set();
  for (const [id, value] of Object.entries(properties)) {
    if (!id || !value || typeof value !== 'object' || value.slotId == null) throw new Error('Invalid property entry');
    if (!['string', 'number'].includes(typeof value.slotId) || value.slotId === '' ||
      (typeof value.slotId === 'number' && !Number.isFinite(value.slotId))) throw new Error('Invalid property slot');
    if (slots.has(value.slotId)) throw new Error('Duplicate property slot');
    slots.add(value.slotId);
  }
}

/** Local state bridge. storage: {load, save}; events: {publish}. No host API is assumed. */
export class TWMapStateBridge {
  constructor({ storage = null, events = null, initialProperties = {} } = {}) {
    this.storage = storage;
    this.events = events;
    this.properties = cloneProperties(initialProperties);
    validateProperties(this.properties);
    this.ready = Promise.resolve(storage?.load?.()).then((saved) => {
      if (saved != null) { validateProperties(saved.properties ?? saved); this.properties = cloneProperties(saved.properties ?? saved); }
    });
    this.queue = Promise.resolve();
  }
  snapshot() { return { properties: cloneProperties(this.properties) }; }
  getProperty(buildingId) { const entry = this.properties[buildingId]; return entry ? { ...entry } : null; }
  _commit(action, payload, next) {
    const operation = this.queue.then(async () => {
      await this.ready;
      const before = this.properties;
      const candidate = cloneProperties(before);
      const result = next(candidate);
      validateProperties(candidate);
      await this.storage?.save?.({ properties: cloneProperties(candidate) });
      this.properties = candidate;
      try { this.events?.publish?.(action, { ...payload, ...result }); }
      catch (error) { this.lastEventError = error; }
      return result;
    });
    this.queue = operation.catch(() => {});
    return operation;
  }
  assignPropertyToSlot(buildingId, targetSlotId, operationMode = 'public_shop') {
    if (!buildingId || targetSlotId == null) return Promise.reject(new Error('Building and slot are required'));
    return this._commit('property-slot-updated', { buildingId }, (state) => {
      const previous = state[buildingId];
      const occupantId = Object.keys(state).find((id) => id !== buildingId && state[id].slotId === targetSlotId);
      if (occupantId) {
        if (previous?.slotId == null) throw new Error('Target slot occupied; cannot swap without a previous slot');
        state[occupantId] = { ...state[occupantId], slotId: previous.slotId };
      }
      const mode = operationMode === 'private_stronghold' ? 'private_stronghold' : 'public_shop';
      state[buildingId] = { ...previous, slotId: targetSlotId, operationMode: mode,
        doorRule: mode === 'private_stronghold' ? 'invitation_required' : 'public_entry',
        variant: previous?.variant ?? 'standard' };
      return { ...state[buildingId] };
    });
  }
  toggleOperationMode(buildingId) {
    return this._commit('property-mode-toggled', { buildingId }, (state) => {
      if (!state[buildingId]) throw new Error('Unknown building');
      const mode = state[buildingId].operationMode === 'private_stronghold' ? 'public_shop' : 'private_stronghold';
      state[buildingId] = { ...state[buildingId], operationMode: mode,
        doorRule: mode === 'private_stronghold' ? 'invitation_required' : 'public_entry' };
      return { ...state[buildingId] };
    });
  }
  setPropertyVariant(buildingId, variant) {
    if (typeof variant !== 'string' || !variant) return Promise.reject(new Error('Variant is required'));
    return this._commit('property-variant-updated', { buildingId }, (state) => {
      if (!state[buildingId]) throw new Error('Unknown building');
      state[buildingId] = { ...state[buildingId], variant };
      return { ...state[buildingId] };
    });
  }
  replaceProperties(properties) {
    validateProperties(properties);
    return this._commit('properties-replaced', {}, (state) => {
      for (const key of Object.keys(state)) delete state[key];
      Object.assign(state, cloneProperties(properties));
      return { properties: cloneProperties(state) };
    });
  }
}

/** Local blob cache; caller supplies the loader and optional persistent storage. */
export class TWMapAssetCache {
  constructor({ namespace = 'tw-map', storage = null, blobUrlApi = globalThis.URL, lifecycleGuard = null } = {}) {
    this.namespace = namespace;
    this.storage = storage;
    this.blobUrlApi = blobUrlApi;
    this.lifecycleGuard = lifecycleGuard;
    this.blobs = new Map();
    this.urls = new Map();
    this.inFlight = new Map();
    this.destroyed = false;
    lifecycleGuard?.registerCleanup(() => this.destroy());
  }
  async getOrCacheTextureBlobUrl(assetKey, loader, { version = '1' } = {}) {
    if (this.destroyed || this.lifecycleGuard?.destroyed) throw new Error('Map asset cache already destroyed');
    if (!assetKey || typeof loader !== 'function') throw new Error('Asset key and loader are required');
    const key = `${this.namespace}:${version}:${assetKey}`;
    if (this.urls.has(key)) return this.urls.get(key);
    if (this.inFlight.has(key)) return this.inFlight.get(key);
    const pending = (async () => {
      let blob = this.blobs.get(key) ?? await this.storage?.get?.(key);
      if (!blob) {
        blob = await loader();
        if (!blob) throw new Error('Asset loader returned no blob');
        await this.storage?.put?.(key, blob);
        this.blobs.set(key, blob);
      }
      if (this.destroyed || this.lifecycleGuard?.destroyed) throw new Error('Map asset cache already destroyed');
      const url = this.blobUrlApi.createObjectURL(blob);
      this.urls.set(key, url);
      return url;
    })();
    this.inFlight.set(key, pending);
    try { return await pending; } finally { this.inFlight.delete(key); }
  }
  destroy() {
    if (this.destroyed) return;
    this.destroyed = true;
    for (const url of this.urls.values()) this.blobUrlApi.revokeObjectURL(url);
    this.urls.clear();
    this.blobs.clear();
    this.inFlight.clear();
  }
}
