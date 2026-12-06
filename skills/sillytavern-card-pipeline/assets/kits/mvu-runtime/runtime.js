(() => {
  'use strict';

  /* TW:SCHEMA */

  const host = window.parent;
  const sharedKey = Symbol.for('tavernweave.mvu-runtime.v1');
  const shared = host[sharedKey] ??= { flight: null, schemas: new Map() };
  const mirrors = ['testingcf.jsdelivr.net', 'cdn.jsdelivr.net'];
  const runtimePath = '/gh/MagicalAstrogy/MagVarUpdate@571f5d6439fc66415effb6fc45547cec88ab4062/artifact/bundle.js';
  const adapterPath = '/gh/StageDog/tavern_resource@a796a5da2cc5993182d2ed44ddefac156e11af1c/dist/util/mvu_zod.js';
  const timeoutMs = 15000;
  const events = [];
  const scriptId = getScriptId();
  let active;
  let ownerCard;
  let closed = false;
  let registered = false;
  let mvuEventsBound = false;
  let stateSchema;
  let toast;

  function compatible(provider) {
    return typeof provider?.getMvuData === 'function' && typeof provider?.parseMessage === 'function'
      && typeof provider?.events?.VARIABLE_UPDATE_ENDED === 'string'
      && typeof provider?.events?.COMMAND_PARSED === 'string';
  }

  function context() {
    const ctx = host.SillyTavern.getContext();
    const isGroup = Boolean(ctx.groupId && ctx.characterId === undefined);
    const card = ctx.characters?.[ctx.characterId]?.avatar ?? (isGroup ? `group:${ctx.groupId}` : undefined);
    return { card, chat: ctx.chatId, isGroup };
  }

  function belongs(session) {
    const here = context();
    return !closed && active === session && !session.controller.signal.aborted
      && session.card === here.card && session.chat === here.chat;
  }

  function cancelled() {
    return new DOMException('聊天已切换', 'AbortError');
  }

  // Stop waiting without pretending an already-evaluating ES module was cancelled.
  function remaining(session) {
    return Math.max(0, session.deadline - performance.now());
  }

  function bounded(promise, signal, message, budget) {
    if (signal.aborted) return Promise.reject(cancelled());
    return new Promise((resolve, reject) => {
      const abort = () => finish(reject, cancelled());
      const timer = setTimeout(() => finish(reject, new Error(typeof message === 'function' ? message() : message)), budget);
      function finish(callback, value) {
        clearTimeout(timer);
        signal.removeEventListener('abort', abort);
        callback(value);
      }
      signal.addEventListener('abort', abort, { once: true });
      promise.then(value => finish(resolve, value), error => finish(reject, error));
    });
  }

  // Both pinned entry modules use absolute dependency imports. Fetch before executing
  // and rewrite hardcoded primary-mirror imports when falling back to a secondary mirror.
  async function fetchMirrorBlob(path, mirror, budget, session) {
    const attempt = new AbortController();
    const abort = () => attempt.abort();
    const signal = session.controller.signal;
    signal.addEventListener('abort', abort, { once: true });
    try {
      const download = async () => {
        const response = await fetch('https://' + mirror + path, {
          signal: attempt.signal, credentials: 'omit', redirect: 'error', mode: 'cors',
        });
        if (!response.ok) throw new Error('HTTP ' + response.status);
        const buffer = await response.arrayBuffer();
        if (mirror !== 'testingcf.jsdelivr.net' && typeof TextDecoder === 'function' && typeof TextEncoder === 'function') {
          const rewritten = new TextDecoder('utf-8').decode(buffer)
            .replaceAll('https://testingcf.jsdelivr.net/', 'https://' + mirror + '/');
          return new Blob([new TextEncoder().encode(rewritten)], { type: 'text/javascript' });
        }
        return new Blob([buffer], { type: 'text/javascript' });
      };
      return await bounded(download(), signal, mirror + ' 下载超时', budget);
    } finally {
      signal.removeEventListener('abort', abort);
      attempt.abort();
    }
  }

  async function sourceBlob(path, session) {
    let cause;
    for (const [index, mirror] of mirrors.entries()) {
      if (!belongs(session)) throw cancelled();
      const timeLeft = remaining(session);
      if (timeLeft <= 0) break;
      const budget = timeLeft / (mirrors.length - index);
      try {
        return await fetchMirrorBlob(path, mirror, budget, session);
      } catch (error) {
        if (!belongs(session)) throw cancelled();
        cause = error;
      }
    }
    throw new Error('两个镜像均无法下载模块。' + String(cause?.message ?? ''));
  }

  async function evaluateBlob(blob) {
    const url = URL.createObjectURL(blob);
    try {
      return await import(url);
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  async function register(session) {
    if (registered) return;
    const key = JSON.stringify([session.card, scriptId]);
    if (shared.schemas.get(key) && shared.schemas.get(key) !== window) {
      throw new Error('另一个脚本实例正在为此卡注册结构。');
    }
    shared.schemas.set(key, window);
    try {
      let registerFn = typeof window.registerMvuSchema === 'function'
        ? window.registerMvuSchema
        : (typeof host.registerMvuSchema === 'function' ? host.registerMvuSchema : null);
      if (!registerFn) {
        const blob = await sourceBlob(adapterPath, session);
        if (!belongs(session)) throw cancelled();
        const adapter = await bounded(evaluateBlob(blob), session.controller.signal, '结构适配器加载超时', remaining(session));
        if (!belongs(session)) throw cancelled();
        registerFn = adapter.registerMvuSchema;
      }
      const schema = createSchema(z);
      if (typeof schema?.safeParse !== 'function') throw new Error('createSchema(z) 未返回可校验的结构。');
      // The pinned adapter rebuilds ZodObject from .shape. A pipe preserves the
      // original root's refinements, transforms and unknown-key policy.
      registerFn(z.unknown().pipe(schema));
      stateSchema = schema;
      registered = true;
    } finally {
      if (!registered && active === session && shared.schemas.get(key) === window) shared.schemas.delete(key);
    }
  }

  async function provide(session, flight) {
    let cause;
    for (const [index, mirror] of mirrors.entries()) {
      if (!belongs(session)) throw cancelled();
      if (host.Mvu !== undefined) {
        if (!compatible(host.Mvu)) throw new Error('宿主已有不兼容的 Mvu，无法复用。');
        return;
      }
      const timeLeft = remaining(session);
      if (timeLeft <= 0) break;
      const budget = timeLeft / (mirrors.length - index);
      let blob;
      try {
        blob = await fetchMirrorBlob(runtimePath, mirror, budget, session);
      } catch (error) {
        if (!belongs(session)) throw cancelled();
        cause = error;
        continue;
      }
      if (!belongs(session)) throw cancelled();
      if (host.Mvu !== undefined) {
        if (!compatible(host.Mvu)) throw new Error('宿主已有不兼容的 Mvu，无法复用。');
        return;
      }
      flight.started = true;
      try {
        await evaluateBlob(blob);
        await waitGlobalInitialized('Mvu');
        if (!compatible(host.Mvu)) throw new Error('MVU 已启动但接口不匹配。');
        return;
      } catch (error) {
        if (host.Mvu !== undefined) throw error;
        // Evaluation failed before host.Mvu initialized (e.g., transitive sub-import failure); allow mirror fallback.
        flight.started = false;
        cause = error;
      }
    }
    throw new Error('两个镜像均无法下载模块。' + String(cause?.message ?? ''));
  }

  async function obtain(session) {
    if (host.Mvu !== undefined && !compatible(host.Mvu)) {
      throw new Error('宿主已有不兼容或过旧的 Mvu，请检查其版本和开关。');
    }
    if (!host.Mvu) {
      if (shared.flight?.signal.aborted && !shared.flight.started) shared.flight = null;
      if (!shared.flight) {
        const flight = { owner: window, signal: session.controller.signal, started: false, promise: null };
        shared.flight = flight;
        flight.promise = provide(session, flight).then(
          () => { if (shared.flight === flight) shared.flight = null; },
          error => {
            // Always clear settled rejected flights so Retry can start a fresh attempt.
            if (shared.flight === flight) shared.flight = null;
            if (flight.started) throw new Error('模块执行结果未确认，请重新载入此卡再试。' + String(error.message));
            throw error;
          },
        );
      }
      const pending = shared.flight;
      await bounded(pending.promise, session.controller.signal, () => pending.started
        ? 'MVU 尚未就绪，可点击重新检查。' : '两个镜像均未及时返回变量模块。', remaining(session));
    }
    if (!belongs(session)) throw cancelled();
    await bounded(waitGlobalInitialized('Mvu'), session.controller.signal, '等待当前窗口绑定 Mvu 超时。', remaining(session));
    if (!belongs(session)) throw cancelled();
    if (!compatible(window.Mvu)) throw new Error('当前窗口未取得兼容的 Mvu。');
    if (!mvuEventsBound) {
      mvuEventsBound = true;
      const recheck = () => { if (active?.ready && belongs(active) && toast) inspectInitial(active); };
      if (typeof window.Mvu.events?.VARIABLE_INITIALIZED === 'string') {
        events.push(eventOn(window.Mvu.events.VARIABLE_INITIALIZED, recheck));
      }
      events.push(eventOn(window.Mvu.events.VARIABLE_UPDATE_ENDED, recheck));
    }
  }

  function clearToast() {
    if (toast) toastr.clear(toast);
    toast = undefined;
  }

  function report(session, message, retry) {
    if (!belongs(session)) return;
    clearToast();
    toast = toastr.warning(message, 'MVU 变量', {
      escapeHtml: true, closeButton: true, timeOut: 0, extendedTimeOut: 0,
      onclick: () => { if (belongs(session)) retry(); },
    });
  }

  function inspectInitial(session) {
    let first;
    try {
      first = getVariables({ type: 'message', message_id: 0 });
    } catch {
      // The first message may not have been created yet.
    }
    const state = first?.stat_data;
    const ready = state !== null && typeof state === 'object' && !Array.isArray(state);
    let valid = false;
    try {
      valid = ready && stateSchema.safeParse(state).success;
    } catch {
      // A custom refinement may reject malformed historical data by throwing.
    }
    if (!valid) {
      const reason = ready ? '首楼变量与本卡结构不符。' : '首楼还没有变量。';
      report(session, reason + '请导入并关联本卡世界书，开启新聊天，或点击此提示重新检查。', () => {
        clearToast();
        inspectInitial(session);
      });
    } else {
      clearToast();
    }
  }

  function run(session) {
    if (!belongs(session) || session.busy) return;
    session.busy = true;
    session.deadline = performance.now() + timeoutMs;
    clearToast();
    (async () => {
      await register(session);
      if (!belongs(session)) return;
      await obtain(session);
      if (!belongs(session)) return;
      session.ready = true;
      inspectInitial(session);
    })().catch(error => {
      if (belongs(session)) report(session, String(error.message) + ' 点击重试。', () => run(session));
    }).finally(() => { session.busy = false; });
  }

  function enter() {
    if (closed) return;
    const { card, chat, isGroup } = context();
    if (!ownerCard && card && !isGroup) ownerCard = card;
    if (active && active.card === card && active.chat === chat) return;
    active?.controller.abort();
    clearToast();
    active = undefined;
    if (!card || (!isGroup && ownerCard && card !== ownerCard) || !chat) return;
    active = { card, chat, controller: new AbortController(), ready: false, busy: false };
    run(active);
  }

  events.push(eventOn(tavern_events.CHAT_CHANGED, enter));
  events.push(eventOn(tavern_events.CHARACTER_MESSAGE_RENDERED, () => {
    if (active?.ready && belongs(active) && toast) inspectInitial(active);
  }));
  window.addEventListener('pagehide', () => {
    closed = true;
    active?.controller.abort();
    clearToast();
    for (const listener of events) listener.stop();
    const key = JSON.stringify([ownerCard, scriptId]);
    if (shared.schemas.get(key) === window) shared.schemas.delete(key);
    if (shared.flight?.owner === window) shared.flight = null;
  }, { once: true });
  enter();
})();
