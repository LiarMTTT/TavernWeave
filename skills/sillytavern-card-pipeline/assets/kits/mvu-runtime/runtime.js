(() => {
  'use strict';

  /* TW:SCHEMA */

  const host = window.parent;
  const sharedKey = Symbol.for('tavernweave.mvu-runtime.v1');
  const shared = host[sharedKey] ??= { flight: null, schemas: new Map(), provider: null };
  const mirrors = ['testingcf.jsdelivr.net', 'cdn.jsdelivr.net'];
  const runtimePath = '/gh/MagicalAstrogy/MagVarUpdate/artifact/bundle.js';
  const adapterPath = '/gh/StageDog/tavern_resource/dist/util/mvu_zod.js';
  const timeoutMs = 15000;
  const initialProbeDelaysMs = [250, 900, 1800];
  const initialGraceMs = 3000;
  const postCommitDelaysMs = [80, 300, 900];
  const uniqueCheckKey = 'th_unique_check.MVU变量框架';
  const events = [];
  const boundMvuEvents = new Set();
  const scriptId = getScriptId();
  let active;
  let ownerCard;
  let schemaKey;
  let closed = false;
  let registered = false;
  let stateSchema;
  let toast;

  function compatible(provider) {
    return typeof provider?.getMvuData === 'function' && typeof provider?.parseMessage === 'function'
      && typeof provider?.events?.VARIABLE_UPDATE_ENDED === 'string'
      && typeof provider?.events?.COMMAND_PARSED === 'string';
  }

  function isDeadWindow(win) {
    if (!win || win === window) return false;
    try {
      return Boolean(win.closed) || win.parent !== host;
    } catch {
      return true;
    }
  }

  function releaseProvider(expectedOwner) {
    const current = shared.provider;
    if (!current || (expectedOwner && current.owner !== expectedOwner)) return;
    shared.provider = null;
    try {
      if (host.Mvu === current.instance) delete host.Mvu;
    } catch {
      try { if (host.Mvu === current.instance) host.Mvu = undefined; } catch {}
    }
    try {
      const unique = host[uniqueCheckKey];
      if (typeof unique?.delete === 'function' && current.scriptId) unique.delete(current.scriptId);
    } catch {}
  }

  function context() {
    const ctx = host.SillyTavern.getContext();
    const isGroup = Boolean(ctx.groupId && ctx.characterId === undefined);
    const card = ctx.characters?.[ctx.characterId]?.avatar ?? (isGroup ? `group:${ctx.groupId}` : undefined);
    return { card, chat: ctx.chatId, isGroup };
  }

  function hasFirstMessage() {
    try {
      const ctx = host.SillyTavern.getContext();
      if (Array.isArray(ctx?.chat)) return ctx.chat.length > 0;
    } catch {}
    return true;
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

  function clearSessionTimers(session) {
    if (!session?.timers) return;
    for (const id of session.timers) clearTimeout(id);
    session.timers.clear();
  }

  function scheduleTimer(session, delay, callback) {
    const id = setTimeout(() => {
      session.timers.delete(id);
      if (belongs(session)) callback();
    }, delay);
    session.timers.add(id);
    return id;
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

  // Both entry modules use absolute dependency imports. Fetch before executing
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
    const existing = shared.schemas.get(key);
    if (existing && existing !== window && !isDeadWindow(existing)) {
      throw new Error('另一个脚本实例正在为此卡注册结构。');
    }
    shared.schemas.set(key, window);
    schemaKey = key;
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
      // The mvu_zod adapter rebuilds ZodObject from .shape. A pipe preserves the
      // original root's refinements, transforms and unknown-key policy.
      registerFn(z.unknown().pipe(schema));
      stateSchema = schema;
      registered = true;
    } finally {
      if (!registered && active === session && shared.schemas.get(key) === window) {
        shared.schemas.delete(key);
        if (schemaKey === key) schemaKey = undefined;
      }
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
        shared.provider = { owner: window, instance: host.Mvu, scriptId };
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

  function bindMvuEvent(name, handler) {
    if (typeof name !== 'string' || !name || boundMvuEvents.has(name)) return;
    boundMvuEvents.add(name);
    events.push(eventOn(name, handler));
  }

  async function obtain(session) {
    if (shared.provider && isDeadWindow(shared.provider.owner)) {
      releaseProvider(shared.provider.owner);
    }
    if (shared.flight?.owner && isDeadWindow(shared.flight.owner)) {
      shared.flight = null;
    }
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
    const mvu = compatible(window.Mvu) ? window.Mvu : (compatible(host.Mvu) ? host.Mvu : null);
    if (!mvu) throw new Error('当前窗口未取得兼容的 Mvu。');
    const onMvuEvent = payload => handleMvuEvent(payload);
    bindMvuEvent(mvu.events?.VARIABLE_INITIALIZED, onMvuEvent);
    bindMvuEvent('mag_variable_initialized', onMvuEvent);
    bindMvuEvent('mag_variable_initiailized', onMvuEvent);
    bindMvuEvent(mvu.events.VARIABLE_UPDATE_ENDED, onMvuEvent);
  }

  function clearToast() {
    if (toast) toastr.clear(toast);
    toast = undefined;
  }

  function report(session, message, retry, options = {}) {
    if (!belongs(session)) return;
    clearToast();
    const autoDismiss = Boolean(options.autoDismiss);
    const current = toastr.warning(message, 'MVU 变量', {
      escapeHtml: true,
      closeButton: true,
      timeOut: autoDismiss ? 15000 : 0,
      extendedTimeOut: autoDismiss ? 5000 : 0,
      onHidden: () => { if (toast === current) toast = undefined; },
      onclick: () => { if (toast === current && belongs(session)) retry(); },
    });
    toast = current;
  }

  function isValidState(state) {
    if (state === null || typeof state !== 'object' || Array.isArray(state)) return false;
    try {
      return Boolean(stateSchema?.safeParse(state)?.success);
    } catch {
      // A custom refinement may reject malformed historical data by throwing.
      return false;
    }
  }

  function readInitialStatus() {
    let first;
    try {
      first = getVariables({ type: 'message', message_id: 0 });
    } catch {
      // The first message may not have been created yet.
    }
    const state = first?.stat_data;
    const ready = state !== null && typeof state === 'object' && !Array.isArray(state);
    const empty = first && typeof first === 'object' && !Array.isArray(first) && !Object.keys(first).length;
    return { ready, valid: ready && isValidState(state), empty };
  }

  function primaryBook() {
    try {
      return getCharWorldbookNames('current').primary;
    } catch { return undefined; }
  }

  function listed(book) {
    try { return Boolean(book && getWorldbookNames().includes(book)); }
    catch { return false; }
  }

  function unusedGreeting() {
    const ctx = host.SillyTavern.getContext();
    const first = ctx.chat?.[0];
    if (ctx.groupId || ctx.chatMetadata?.tainted || ctx.chat?.length !== 1 || !first?.mes
        || first.is_user || first.is_system || first.gen_started || first.gen_finished) return;
    return first;
  }

  // ST can publish the binding (and WORLDINFO_UPDATED) before refreshing world_names.
  // Give the bundled provider a chance to run its own full init, including alternate greetings.
  function waitForImport(session, retry) {
    const book = primaryBook();
    if (!book || typeof getWorldbookNames !== 'function' || listed(book) || !unusedGreeting()) return false;
    session.importUntil ??= performance.now() + 5000;
    if (performance.now() >= session.importUntil) return false;
    session.pendingWarn = true;
    scheduleTimer(session, 500, () => retry(session));
    return true;
  }

  // An already-running MVU can miss the import. Only reconstruct TW's single disabled JSON
  // [InitVar] on an untouched, empty opening. Leave custom init blocks and swipes to MVU.
  async function recoverOpening(session, attempt) {
    const { first } = attempt;
    const book = primaryBook();
    const mvu = host.Mvu;
    const text = first.mes;
    if (typeof getWorldbook !== 'function' || typeof setChatMessages !== 'function'
        || !compatible(mvu) || /<initvar\b/i.test(text)) return;
    const current = () => {
      if (attempt.stale || session.recovering !== attempt || !belongs(session)
          || host.Mvu !== mvu || unusedGreeting() !== first) return false;
      const ctx = host.SillyTavern.getContext();
      if (first.variables && (!Array.isArray(first.variables) || first.variables.length > 1)) return false;
      return !first.swipe_id && (first.swipes?.length ?? 1) === 1 && first.mes === text
        && ctx.characters[ctx.characterId]?.first_mes === text && primaryBook() === book
        && listed(book) && readInitialStatus().empty;
    };
    if (!current()) return;
    const { signal } = session.controller;
    const entries = await bounded(getWorldbook(book), signal, '读取世界书超时', timeoutMs);
    const init = entries.filter(e => e.name?.toLowerCase().includes('[initvar]'));
    if (!current() || init.length !== 1 || init[0].enabled !== false
        || init[0].name.toLowerCase() !== '[initvar]' || init[0].content.includes('{{')) return;
    const raw = JSON.parse(init[0].content);
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return;
    const parsed = stateSchema.safeParse(raw);
    if (!parsed.success) return;
    const seed = {
      stat_data: { ...raw, ...parsed.data },
      initialized_lorebooks: { [book]: [] },
      schema: { type: 'object', properties: {} },
    };
    const data = await bounded(mvu.parseMessage(text, seed), signal, '解析开场白超时', timeoutMs);
    if (!isValidState(data?.stat_data) || !current()) return;
    await setChatMessages([{ message_id: 0, data }]);
  }

  function buildInitialWarning(ready) {
    if (ready) {
      return '首楼变量与本卡结构不符。请检查本卡世界书版本并开启新聊天，或点击此提示重新检查。';
    }
    if (primaryBook() === null) {
      return '首楼还没有变量（未检测到已关联的角色世界书）。请导入并关联本卡世界书，开启新聊天，或点击此提示重新检查。';
    }
    return '首楼还没有变量。请确认已导入并关联本卡世界书且 MVU 已启用，点击此提示重新检查并尝试补全空白开场，或开启新聊天。';
  }

  function markInitialVerified(session) {
    session.awaitingInitial = false;
    session.graceActive = false;
    session.pendingWarn = false;
    clearSessionTimers(session);
    clearToast();
  }

  async function inspectInitial(session) {
    if (!belongs(session) || session.recovering) return;
    let status = readInitialStatus();
    if (status.valid) return markInitialVerified(session);
    if (!hasFirstMessage()) return;
    session.awaitingInitial = true;
    session.graceActive = false;
    session.pendingWarn = false;
    const first = unusedGreeting();
    if (first && status.empty) {
      if (waitForImport(session, inspectInitial)) return;
      const attempt = { first, stale: false };
      session.recovering = attempt;
      try {
        await recoverOpening(session, attempt);
      } catch {
        // A missing book, invalid JSON or failed parse must never install defaults.
      } finally {
        if (session.recovering === attempt) session.recovering = null;
      }
      if (!belongs(session) || unusedGreeting() !== first) return;
      if (attempt.stale) return onBookChanged();
      status = readInitialStatus();
      if (status.valid) return markInitialVerified(session);
    }
    report(session, buildInitialWarning(status.ready), () => {
      clearToast();
      inspectInitial(session);
    }, { autoDismiss: true });
  }

  function schedulePostCommitVerify(session, warnOnFinalFailure) {
    clearSessionTimers(session);
    session.graceActive = false;
    session.pendingWarn = Boolean(session.pendingWarn || warnOnFinalFailure);
    const lastIndex = postCommitDelaysMs.length - 1;
    postCommitDelaysMs.forEach((delay, index) => {
      const wait = index === lastIndex ? Math.max(delay, session.graceUntil - performance.now()) : delay;
      scheduleTimer(session, wait, () => {
        if (readInitialStatus().valid) {
          markInitialVerified(session);
        } else if (index === lastIndex && session.pendingWarn) {
          inspectInitial(session);
        }
      });
    });
  }

  function startInitialWatch(session) {
    if (!belongs(session)) return;
    clearToast();
    session.first = host.SillyTavern.getContext().chat?.[0];
    session.recovering = null;
    session.graceUntil = performance.now() + initialGraceMs;
    if (readInitialStatus().valid) {
      markInitialVerified(session);
      return;
    }
    clearSessionTimers(session);
    session.awaitingInitial = true;
    session.graceActive = true;
    session.pendingWarn = true;
    for (const delay of initialProbeDelaysMs) {
      scheduleTimer(session, delay, () => {
        if (readInitialStatus().valid) markInitialVerified(session);
      });
    }
    scheduleTimer(session, initialGraceMs, () => {
      session.graceActive = false;
      inspectInitial(session);
    });
  }

  function handleMvuEvent(payload) {
    if (!active?.ready || !belongs(active) || active.recovering) return;
    const session = active;
    if (readInitialStatus().valid) {
      markInitialVerified(session);
      return;
    }
    // MagVarUpdate emits VARIABLE_INITIALIZED inside Promise.all *before* setChatMessages
    // writes swipes_data to message 0. Never flash a false warning synchronously here.
    const incomingValid = isValidState(payload?.stat_data);
    if (incomingValid) clearToast();
    if (incomingValid || session.awaitingInitial || toast) {
      schedulePostCommitVerify(session, incomingValid || session.graceActive || session.pendingWarn);
    }
  }

  function onMessageActivity(id, type) {
    if (!active?.ready || !belongs(active)) return;
    const session = active;
    // Saving the character can replace an unused greeting without a CHAT_CHANGED event.
    const greeting = id === 0 && type === 'first_message' && unusedGreeting();
    if (greeting && greeting !== session.first) {
      startInitialWatch(session);
      return;
    }
    if (!session.awaitingInitial && !toast) return;
    if (readInitialStatus().valid) {
      markInitialVerified(session);
      return;
    }
    if (!session.graceActive && session.timers.size === 0) {
      schedulePostCommitVerify(session, false);
    }
  }

  function onBookChanged(name) {
    const session = active;
    if (!session?.ready || !session.awaitingInitial || !belongs(session) || !unusedGreeting()
        || (typeof name === 'string' && name !== primaryBook()) || !readInitialStatus().empty) return;
    // A reimport can replace a book without changing its name. Discard the in-flight seed.
    if (session.recovering) {
      session.recovering.stale = true;
      return;
    }
    if (session.timers.size) return;
    session.pendingWarn = true;
    session.importUntil = undefined;
    scheduleTimer(session, 300, () => inspectInitial(session));
  }

  function run(session) {
    if (!belongs(session) || session.busy) return;
    if (!host.Mvu && waitForImport(session, run)) return;
    session.busy = true;
    session.deadline = performance.now() + timeoutMs;
    clearSessionTimers(session);
    clearToast();
    (async () => {
      await register(session);
      if (!belongs(session)) return;
      await obtain(session);
      if (!belongs(session)) return;
      session.ready = true;
      startInitialWatch(session);
    })().catch(error => {
      if (belongs(session)) report(session, String(error.message) + ' 点击重试。', () => run(session));
    }).finally(() => { session.busy = false; });
  }

  function enter() {
    if (closed) return;
    const { card, chat, isGroup } = context();
    if (!ownerCard && card && !isGroup) ownerCard = card;
    if (active && active.card === card && active.chat === chat) return;
    clearSessionTimers(active);
    active?.controller.abort();
    clearToast();
    active = undefined;
    if (!card || (!isGroup && ownerCard && card !== ownerCard) || !chat) return;
    active = {
      card,
      chat,
      controller: new AbortController(),
      ready: false,
      busy: false,
      awaitingInitial: false,
      graceActive: false,
      pendingWarn: false,
      timers: new Set(),
    };
    run(active);
  }

  events.push(eventOn(tavern_events.CHAT_CHANGED, enter));
  events.push(eventOn(tavern_events.CHARACTER_MESSAGE_RENDERED, onMessageActivity));
  for (const name of [tavern_events.WORLDINFO_UPDATED, tavern_events.CHARACTER_EDITED]) {
    if (typeof name === 'string') events.push(eventOn(name, onBookChanged));
  }
  if (typeof tavern_events.MESSAGE_SWIPED === 'string') {
    events.push(eventOn(tavern_events.MESSAGE_SWIPED, onMessageActivity));
  }
  if (typeof iframe_events !== 'undefined' && typeof iframe_events?.MESSAGE_IFRAME_RENDER_ENDED === 'string') {
    events.push(eventOn(iframe_events.MESSAGE_IFRAME_RENDER_ENDED, onMessageActivity));
  }
  window.addEventListener('pagehide', () => {
    closed = true;
    clearSessionTimers(active);
    active?.controller.abort();
    clearToast();
    for (const listener of events) listener.stop();
    if (schemaKey && shared.schemas.get(schemaKey) === window) shared.schemas.delete(schemaKey);
    if (shared.flight?.owner === window) shared.flight = null;
    releaseProvider(window);
  }, { once: true });
  enter();
})();
