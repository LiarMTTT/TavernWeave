import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
import { runInNewContext, constants } from 'node:vm';
import { runCases } from '../skills/sillytavern-render-regex-pipeline/scripts/run-regex-fixtures.mjs';

const base = new URL('../skills/sillytavern-card-pipeline/assets/kits/', import.meta.url);
const runtime = readFileSync(new URL('mvu-runtime/runtime.js', base), 'utf8');
const json = path => JSON.parse(readFileSync(new URL(path, base), 'utf8'));
const sortByOrder = items => [...items].sort((a, b) => (a.order ?? 50) - (b.order ?? 50));

test('kit descriptors address the actual enabled native components across all 4 kits', () => {
  const ids = new Set();
  for (const id of ['mvu-runtime', 'mvu-regex', 'mvu-fold', 'mvu-hide']) {
    const kit = JSON.parse(readFileSync(new URL(id + '/kit.json', base)));
    assert.equal(kit.id, id);
    assert.equal(kit.version, '1.0.0');
    for (const part of kit.components) {
      const native = JSON.parse(readFileSync(new URL(id + '/' + part.file, base)));
      assert.equal(part.required, true);
      assert.equal(part.enabled, true);
      assert.equal(part.id, native.id);
      assert(!ids.has(part.id));
      ids.add(part.id);
      if (part.kind === 'script') {
        assert(readFileSync(new URL(id + '/' + native.contentFile, base), 'utf8').length > 0);
      } else {
        assert.equal(native.disabled, false);
      }
    }
  }
});

test('mvu-regex, mvu-fold, and mvu-hide handle depth-0 Continue/group-chat prompts, hyphenated tags, and display modes', () => {
  const baseKit = json('mvu-regex/kit.json');
  const foldKit = json('mvu-fold/kit.json');
  const hideKit = json('mvu-hide/kit.json');
  const foldRules = sortByOrder([
    ...baseKit.components.map(p => ({ ...p, rule: json('mvu-regex/' + p.file) })),
    ...foldKit.components.map(p => ({ ...p, rule: json('mvu-fold/' + p.file) })),
  ]).map(x => x.rule);
  const hideRules = sortByOrder([
    ...baseKit.components.map(p => ({ ...p, rule: json('mvu-regex/' + p.file) })),
    ...hideKit.components.map(p => ({ ...p, rule: json('mvu-hide/' + p.file) })),
  ]).map(x => x.rule);
  const baseOnlyRules = sortByOrder(
    baseKit.components.map(p => ({ ...p, rule: json('mvu-regex/' + p.file) })),
  ).map(x => x.rule);

  const operations = JSON.stringify([
    { op: 'replace', path: '/one', value: { data: [false, 0] } },
    { op: 'delta', path: '/score', value: 2 },
    { op: 'insert', path: '/map/k', value: 'v' },
    { op: 'remove', path: '/two' },
  ], null, 2);
  const patch = '<UpdateVariable><Analysis>internal</Analysis><JSONPatch>' + operations + '</JSONPatch></UpdateVariable>';
  const placeholder = '<StatusPlaceHolderImpl/>';
  const full = '前文' + patch + '后文' + placeholder;
  const safe = '<details style="margin:.45em 0 0;padding:.25em .65em;border:1px solid rgba(128,128,128,.28);border-radius:6px;font-size:.84em;line-height:1.45;opacity:.88"><summary style="cursor:pointer;user-select:none">状态变更</summary><pre style="margin:.4em 0 .15em;padding:.45em .6em;border-radius:4px;background:rgba(128,128,128,.1);overflow-x:auto;font-size:.92em"><code>' + operations + '</code></pre></details>';
  const other = '<details style="margin:.45em 0 0;padding:.25em .65em;border:1px solid rgba(128,128,128,.28);border-radius:6px;font-size:.84em;line-height:1.45;opacity:.88"><summary style="cursor:pointer;user-select:none">状态变更</summary><div style="margin:.35em 0 .1em;opacity:.8">请在消息原文中查看完整内容。</div></details>';
  const pending = '<details style="margin:.45em 0 0;padding:.25em .65em;border:1px dashed rgba(128,128,128,.32);border-radius:6px;font-size:.84em;line-height:1.45;opacity:.78"><summary style="cursor:pointer;user-select:none">正在更新状态…</summary><div style="margin:.35em 0 .1em;opacity:.8">等待本轮输出结束。</div></details>';

  const probes = [
    ['raw', 2, full, full],
    // Closed blocks at depth 0 (Continue / group-chat next speaker) are stripped from prompt!
    ['prompt', 0, full, '前文后文'],
    // Unclosed truncated block at depth 0 is preserved for Continue, stripped at depth 1+!
    ['prompt', 0, '未完正文<UpdateVariable>[', '未完正文<UpdateVariable>['],
    ['prompt', 1, '历史截断<UpdateVariable>[', '历史截断'],
    ['prompt', 2, full, '前文后文'],
    ['prompt', 1, '前<Analysis>说明</Analysis>后', '前后'],
    // Hyphenated lookalike tags must never swallow surrounding prose!
    ['prompt', 1, '前文<Analysis-note>作者注</Analysis-note>后文', '前文<Analysis-note>作者注</Analysis-note>后文'],
    ['display', 0, '前文<UpdateVariable-example>教学示例</UpdateVariable-example>后文', '前文<UpdateVariable-example>教学示例</UpdateVariable-example>后文'],
    ['display', 1, full, '前文' + safe + '后文'],
    ['display', 0, patch + '旁白' + '<UpdateVariable>[', safe + '旁白' + pending],
    ['display', 1, '<UpdateVariable><JSONPatch>[{"value":"{{macro}}"}]</JSONPatch></UpdateVariable>', other],
    ['display', 1, '<UpdateVariable><JSONPatch>[{"value":"<b>text</b>"}]</JSONPatch></UpdateVariable>', other],
    // Blank line inside JSONPatch must fall back to fold-other to prevent Markdown <details> breakout.
    ['display', 1, '<UpdateVariable><JSONPatch>[{"op":"replace","path":"/a","value":"x"}\n\n]</JSONPatch></UpdateVariable>', other],
    ['prompt', 1, '提到 UpdateVariable 这个名字', '提到 UpdateVariable 这个名字'],
  ];
  const foldResult = runCases(foldRules, {
    schemaVersion: 1,
    cases: probes.map(([destination, depth, input, expected], i) => ({
      id: 'fold-' + i, destination, depth, input, expected, placement: 2,
    })),
  });
  assert.deepEqual(foldResult.errors, []);
  for (const item of foldResult.results) assert.equal(item.output, item.expected, item.id);

  // mvu-hide silently removes both completed and streaming <UpdateVariable> in display!
  const hideResult = runCases(hideRules, {
    schemaVersion: 1,
    cases: [
      { id: 'hide-done', destination: 'display', depth: 1, input: full, expected: '前文后文', placement: 2 },
      { id: 'hide-stream', destination: 'display', depth: 0, input: '正文<UpdateVariable>[', expected: '正文', placement: 2 },
    ],
  });
  assert.deepEqual(hideResult.errors, []);
  for (const item of hideResult.results) assert.equal(item.output, item.expected, item.id);

  // Base mvu-regex alone strips placeholder but leaves <UpdateVariable> visible until styled/hidden.
  const baseOnlyResult = runCases(baseOnlyRules, {
    schemaVersion: 1,
    cases: [
      { id: 'base-display', destination: 'display', depth: 1, input: full, expected: '前文' + patch + '后文', placement: 2 },
    ],
  });
  assert.equal(baseOnlyResult.results[0].output, '前文' + patch + '后文');
});

function signalBus() {
  const handlers = new Map();
  return {
    on(name, handler) {
      if (!handlers.has(name)) handlers.set(name, new Set());
      const listeners = handlers.get(name);
      listeners.add(handler);
      return { stop: () => listeners.delete(handler) };
    },
    emit(name, ...args) { for (const handler of handlers.get(name) ?? []) handler(...args); },
  };
}

function fastTimers() {
  return {
    setTimeout: (callback, delay) => setTimeout(callback, Math.min(delay, 10)),
    clearTimeout,
  };
}

function mockFrame(options = {}) {
  const bus = options.bus ?? signalBus();
  const frame = new EventTarget();
  const ctx = options.ctx ?? { chatId: 'a', characters: [{ avatar: 'one.png' }], characterId: 0 };
  const external = options.legacyMvu
    ? { getMvuData() {}, parseMessage() {}, events: { VARIABLE_UPDATE_ENDED: 'end' } }
    : { getMvuData() {}, parseMessage() {}, events: { VARIABLE_INITIALIZED: 'init', VARIABLE_UPDATE_ENDED: 'end', COMMAND_PARSED: 'cmd' } };
  const parent = options.parent ?? { SillyTavern: { getContext: () => ctx } };
  if (options.ctx && options.parent) parent.SillyTavern = { getContext: () => ctx };
  if (options.external) parent.Mvu = external;
  const registered = [];
  if (options.hostRegister) {
    parent.registerMvuSchema = s => { registered.push(s); };
  }
  frame.parent = parent;
  const notices = [];
  const imports = [];
  const requests = [];
  const blobs = [];
  const scriptId = options.scriptId ?? 'script-1';
  const key = 'twRuntimeTest' + randomUUID().replaceAll('-', '');
  globalThis[key] = {
    async loaded() {
      imports.push('runtime');
      if (options.failEvaluate?.(imports.length)) throw new Error('sub-import 503');
      if (options.executionGate) await options.executionGate;
      const instance = options.freshExternal ? {
        getMvuData() {}, parseMessage() {},
        events: { VARIABLE_INITIALIZED: 'init', VARIABLE_UPDATE_ENDED: 'end', COMMAND_PARSED: 'cmd' },
      } : external;
      parent.Mvu = instance;
      if (options.registerUniqueCheck) {
        const uniqueKey = 'th_unique_check.MVU变量框架';
        if (!(parent[uniqueKey] instanceof Set)) parent[uniqueKey] = new Set();
        parent[uniqueKey].add(scriptId);
      }
    },
    bind(schema) { registered.push(schema); },
  };
  const fetch = async (url, init) => {
    requests.push(url);
    await options.beforeFetch?.(url, init);
    if (options.fail?.(url)) throw new Error('mirror offline');
    const code = url.includes('mvu_zod')
      ? '// dep: https://testingcf.jsdelivr.net/sub.js\nexport function registerMvuSchema(s){globalThis.' + key + '.bind(s)}'
      : '// dep: https://testingcf.jsdelivr.net/core.js\nawait globalThis.' + key + '.loaded()';
    return { ok: true, arrayBuffer: async () => Buffer.from(code) };
  };
  const z = { unknown: () => ({ pipe: schema => ({ safeParse: value => schema.safeParse(value) }) }) };
  const sandbox = {
    window: frame, fetch, z, console, DOMException, AbortController, TextDecoder, TextEncoder,
    getScriptId: () => scriptId,
    getVariables: () => (options.getState ? options.getState() : (options.hasState ? { stat_data: {} } : {})),
    eventOn: bus.on,
    tavern_events: { CHAT_CHANGED: 'chat', CHARACTER_MESSAGE_RENDERED: 'render', MESSAGE_SWIPED: 'swipe' },
    iframe_events: { MESSAGE_IFRAME_RENDER_ENDED: 'iframe-render' },
    toastr: {
      clear(item) { if (options.cleared) options.cleared.push(item); },
      warning(message, title, settings) { const t = { message, title, ...settings }; notices.push(t); return t; },
    },
    waitGlobalInitialized: async () => { if (!parent.Mvu) throw Error('not ready'); frame.Mvu = parent.Mvu; },
    setTimeout: options.setTimeout ?? setTimeout, clearTimeout: options.clearTimeout ?? clearTimeout,
    performance: options.performance ?? performance,
    Blob: class { constructor(parts) { this.content = Buffer.concat(parts.map(p => Buffer.from(p))); blobs.push(this.content.toString('utf8')); } },
    URL: {
      createObjectURL: b => 'data:text/javascript;base64,' + b.content.toString('base64') + '#' + randomUUID(),
      revokeObjectURL() {},
    },
  };
  if (options.getCharWorldbookNames) {
    sandbox.getCharWorldbookNames = options.getCharWorldbookNames;
  }
  const schema = 'const createSchema = (() => {\nconst host = "isolated";\nfunction createSchema() {return {safeParse: v => ({success:v.lower <= v.upper})}}\nreturn createSchema;\n})();';
  const start = () => runInNewContext(runtime.replace('/* TW:SCHEMA */', schema), sandbox, {
    importModuleDynamically: constants.USE_MAIN_CONTEXT_DEFAULT_LOADER,
  });
  return {
    bus, ctx, frame, parent, notices, requests, imports, registered, blobs, start, sandbox,
    close() { frame.dispatchEvent(new Event('pagehide')); delete globalThis[key]; },
  };
}

async function until(check) {
  for (let n = 0; n < 150; n++) {
    if (check()) return;
    await new Promise(resolve => setTimeout(resolve, 5));
  }
  assert.fail('expected observable callback did not arrive');
}

test('zero-network offline startup when host provides compatible Mvu and registerMvuSchema', async () => {
  const f = mockFrame({ external: true, hostRegister: true, fail: () => true, ...fastTimers() });
  try {
    f.start();
    await until(() => f.notices.some(t => t.message.includes('首楼')));
    assert.equal(f.requests.length, 0);
    assert.equal(f.registered.length, 1);
  } finally { f.close(); }
});

test('rejects legacy host Mvu missing COMMAND_PARSED Zod lifecycle support', async () => {
  const f = mockFrame({ external: true, legacyMvu: true, hostRegister: true });
  try {
    f.start();
    await until(() => f.notices.some(t => t.message.includes('不兼容或过旧')));
    assert.equal(f.imports.length, 0);
  } finally { f.close(); }
});

test('reuses compatible external MVU, registers root policy once, and warns on a missing first floor', async () => {
  const f = mockFrame({ external: true, ...fastTimers() });
  try {
    f.start();
    await until(() => f.notices.some(t => t.message.includes('首楼')));
    assert.equal(f.requests.length, 1);
    assert.equal(f.imports.length, 0);
    assert.equal(f.registered.length, 1);
    assert.equal(f.registered[0].safeParse({ lower: 5, upper: 0 }).success, false);
    f.ctx.chatId = 'b';
    f.bus.emit('chat');
    await until(() => f.notices.length === 2);
    assert.equal(f.registered.length, 1);
  } finally { f.close(); }
});

test('backup mirror rewrites internal testingcf.jsdelivr.net imports before execution', async () => {
  const f = mockFrame({ fail: url => url.includes('testingcf.'), ...fastTimers() });
  try {
    f.start();
    await until(() => f.notices.length);
    assert.equal(f.imports.length, 1);
    assert.equal(f.registered.length, 1);
    assert.deepEqual(f.requests, [
      'https://testingcf.jsdelivr.net/gh/StageDog/tavern_resource/dist/util/mvu_zod.js',
      'https://cdn.jsdelivr.net/gh/StageDog/tavern_resource/dist/util/mvu_zod.js',
      'https://testingcf.jsdelivr.net/gh/MagicalAstrogy/MagVarUpdate/artifact/bundle.js',
      'https://cdn.jsdelivr.net/gh/MagicalAstrogy/MagVarUpdate/artifact/bundle.js',
    ]);
    assert(f.blobs.every(src => src.includes('https://cdn.jsdelivr.net/') && !src.includes('https://testingcf.jsdelivr.net/')));
  } finally { f.close(); }
});

test('failed mirrors expose a clickable retry; a second click cannot start a second copy', async () => {
  let offline = true;
  const f = mockFrame({ fail: () => offline });
  try {
    f.start();
    await until(() => f.notices.some(n => n.message.includes('点击重试')));
    offline = false;
    f.notices[0].onclick();
    f.notices[0].onclick();
    await until(() => f.imports.length === 1);
    assert.equal(f.registered.length, 1);
  } finally { f.close(); }
});

test('chat switch aborts pending downloads and suppresses stale warnings or registrations', async () => {
  let first = true;
  let signal;
  const f = mockFrame({ ...fastTimers(), beforeFetch(url, init) {
    if (first) {
      first = false;
      signal = init.signal;
      return new Promise((_, reject) => signal.addEventListener('abort', () => reject(new Error('aborted')), { once: true }));
    }
  } });
  try {
    f.start();
    await until(() => signal !== undefined);
    f.ctx.chatId = 'b';
    f.bus.emit('chat');
    assert.equal(signal.aborted, true);
    await until(() => f.notices.some(n => n.message.includes('首楼')));
    assert.equal(f.registered.length, 1);
    assert.equal(f.imports.length, 1);
    assert(!f.notices.some(n => n.message.includes('重试')));
  } finally { f.close(); }
});

test('a new chat can restart the provider transfer after Schema is already registered', async () => {
  let stalled;
  const f = mockFrame({ ...fastTimers(), beforeFetch(url, init) {
    if (!url.includes('bundle.js') || stalled) return;
    stalled = init.signal;
    return new Promise((_, reject) => init.signal.addEventListener('abort',
      () => reject(new Error('old provider transfer cancelled')), { once: true }));
  } });
  try {
    f.start();
    await until(() => stalled);
    f.ctx.chatId = 'new chat';
    f.bus.emit('chat');
    await until(() => f.imports.length && f.notices.some(n => n.message.includes('首楼')));
    assert(stalled.aborted);
    assert.equal(f.registered.length, 1);
    assert.equal(f.imports.length, 1);
    assert(!f.notices.some(n => n.message.includes('点击重试')));
  } finally { f.close(); }
});

function virtualClock() {
  let now = 0;
  let id = 0;
  const timers = new Map();
  const flush = () => new Promise(resolve => setImmediate(resolve));
  return {
    performance: { now: () => now },
    setTimeout(callback, delay) {
      const key = ++id;
      timers.set(key, { at: now + delay, callback });
      return key;
    },
    clearTimeout(key) { timers.delete(key); },
    async advance(to) {
      await flush();
      for (;;) {
        const next = [...timers.entries()].sort((a, b) => a[1].at - b[1].at)[0];
        if (!next || next[1].at > to) break;
        const [key, timer] = next;
        now = timer.at;
        timers.delete(key);
        timer.callback();
        await flush();
      }
      now = to;
      await flush();
    },
  };
}

function stall(signal) {
  return new Promise((_, reject) => {
    signal.addEventListener('abort', () => reject(new Error('download stopped')), { once: true });
  });
}

test('two unresponsive mirrors show a retry alert at 15000 ms from first activation', async () => {
  const clock = virtualClock();
  const calls = [];
  const f = mockFrame({ ...clock, beforeFetch(url, init) {
    calls.push([new URL(url).hostname, clock.performance.now(), init.signal]);
    return stall(init.signal);
  } });
  try {
    f.start();
    await clock.advance(7499);
    assert.equal(calls.length, 1);
    await clock.advance(7500);
    assert.equal(calls.length, 2);
    assert.deepEqual(calls.map(([host, time]) => [host, time]), [
      ['testingcf.jsdelivr.net', 0], ['cdn.jsdelivr.net', 7500],
    ]);
    await clock.advance(14999);
    assert.equal(f.notices.length, 0);
    await clock.advance(15000);
    assert.equal(f.notices.length, 1);
    assert.match(f.notices[0].message, /两个镜像.*点击重试/);
    assert.equal(typeof f.notices[0].onclick, 'function');
    assert(calls.every(([, , signal]) => signal.aborted));
    assert.equal(f.imports.length, 0);
  } finally { f.close(); }
});

test('primary mirror stalls on both modules and both backups finish inside one 15-second budget', async () => {
  const clock = virtualClock();
  const attempts = [];
  const f = mockFrame({
    ...clock,
    beforeFetch(url, init) {
      if (url.includes('testingcf.')) {
        attempts.push(init.signal);
        return stall(init.signal);
      }
    },
  });
  try {
    f.start();
    await clock.advance(7500);
    await until(() => attempts.length === 2);
    await clock.advance(11250);
    await until(() => f.imports.length === 1);
    assert.equal(f.notices.length, 0, 'must not flash premature first-floor warning right after module load');
    await clock.advance(14250);
    await until(() => f.notices.some(t => t.message.includes('首楼')));
    assert(clock.performance.now() < 15000);
    assert.equal(attempts.length, 2);
    assert(attempts.every(signal => signal.aborted));
    assert.equal(f.imports.length, 1);
  } finally { f.close(); }
});

test('clicking retry after execution timed out awaits the original module exactly once', async () => {
  let complete;
  const executionGate = new Promise(resolve => { complete = resolve; });
  const f = mockFrame({
    executionGate,
    setTimeout: (callback, delay) => setTimeout(callback, Math.min(delay, 60)),
  });
  try {
    f.start();
    await until(() => f.notices.some(t => t.message.includes('尚未就绪')));
    const toast = f.notices.at(-1);
    assert.equal(f.imports.length, 1);
    toast.onclick();
    complete();
    await until(() => f.notices.some(t => t.message.includes('首楼')));
    assert.equal(f.requests.filter(url => url.includes('bundle.js')).length, 1);
    assert.equal(f.imports.length, 1);
  } finally { complete(); f.close(); }
});

test('evaluation failure falls back to secondary mirror and clears shared.flight for Retry', async () => {
  let attempts = 0;
  const f = mockFrame({
    ...fastTimers(),
    failEvaluate: () => { attempts += 1; return attempts <= 2; },
  });
  try {
    f.start();
    await until(() => f.notices.some(n => n.message.includes('点击重试')));
    assert.equal(attempts, 2, 'should have tried both mirrors before failing');
    f.notices.at(-1).onclick();
    await until(() => f.notices.some(n => n.message.includes('首楼')));
    assert.equal(attempts, 3, 'Retry must start a fresh load instead of rethrowing poisoned flight');
  } finally { f.close(); }
});

test('group chat activates runtime without characterId and VARIABLE_INITIALIZED clears initial warning', async () => {
  let stateReady = false;
  const cleared = [];
  const f = mockFrame({
    external: true,
    hostRegister: true,
    ...fastTimers(),
    ctx: { chatId: 'grp-chat-1', groupId: 'group-42', characters: [], characterId: undefined },
    getState: () => (stateReady ? { stat_data: { lower: 1, upper: 5 } } : {}),
    cleared,
  });
  try {
    f.start();
    await until(() => f.notices.some(n => n.message.includes('首楼')));
    assert.equal(f.registered.length, 1, 'schema must register in group chats');
    stateReady = true;
    f.bus.emit('init');
    assert.ok(cleared.length > 0, 'VARIABLE_INITIALIZED must clear transient cold-start warning');
  } finally { f.close(); }
});

test('real MagVarUpdate order: VARIABLE_INITIALIZED fires before setChatMessages commits across cold start and new chats without false warnings', async () => {
  const clock = virtualClock();
  let stateReady = false;
  const f = mockFrame({
    ...clock,
    external: true,
    hostRegister: true,
    getState: () => (stateReady ? { stat_data: { lower: 1, upper: 5 } } : {}),
  });
  try {
    f.start();
    await clock.advance(200);
    assert.equal(f.notices.length, 0, 'no premature warning while bundle.js is still reading worldbook');
    // MagVarUpdate emits VARIABLE_INITIALIZED inside Promise.all *before* setChatMessages writes message 0.
    f.bus.emit('init', { stat_data: { lower: 1, upper: 5 } }, 0);
    assert.equal(f.notices.length, 0, 'must not flash warning synchronously before setChatMessages commits');
    await clock.advance(260);
    stateReady = true; // setChatMessages commits 60ms after eventEmit, emitting no further MVU event.
    await clock.advance(5000);
    assert.equal(f.notices.length, 0, 'post-commit verify must confirm floor 0 cleanly with zero warnings');

    // Opening a brand-new chat triggers CHAT_CHANGED while host.Mvu already exists.
    stateReady = false;
    f.ctx.chatId = 'chat-new-2';
    f.bus.emit('chat');
    await clock.advance(5400);
    assert.equal(f.notices.length, 0, 'new chat must wait inside grace window before warning');
    // Even if VARIABLE_INITIALIZED carries no payload yet (or needs greeting patch), never flash error.
    f.bus.emit('init');
    assert.equal(f.notices.length, 0);
    await clock.advance(5450);
    stateReady = true;
    await clock.advance(10000);
    assert.equal(f.notices.length, 0, 'repeated new chats must never emit false first-floor warnings');
  } finally { f.close(); }
});

function openingFrame(external = true) {
  const clock = virtualClock();
  const ctx = { chatId: 'a', characterId: 0, characters: [{ avatar: 'one.png', first_mes: 'hello' }],
    chat: [{ mes: 'hello', is_user: false, is_system: false }], chatMetadata: {} };
  const book = { name: 'A', listed: false };
  const cleared = [];
  const calls = [];
  const f = mockFrame({ ...clock, ctx, external, hostRegister: true, cleared,
    getState: () => ctx.chat[0]?.variables?.[0] ?? {},
    getCharWorldbookNames: () => ({ primary: book.name, additional: [] }) });
  f.sandbox.tavern_events.WORLDINFO_UPDATED = 'book';
  f.sandbox.getWorldbookNames = () => book.listed ? [book.name] : [];
  // Offer a usable seed so a premature fallback cannot pass by missing a host API.
  f.sandbox.getWorldbook = async () => {
    calls.push('getWorldbook');
    return [{ name: '[InitVar]', enabled: false, content: '{"lower":1,"upper":5}' }];
  };
  if (external) f.parent.Mvu.parseMessage = async (_, data) => { calls.push('parseMessage'); return data; };
  f.sandbox.setChatMessages = async () => { calls.push('setChatMessages'); };
  return { ...f, clock, book, cleared, calls };
}

test('an early init event does not shorten the 3s grace period to the 900ms post-commit probe', async () => {
  const f = openingFrame();
  try {
    f.book.listed = true;
    f.start();
    await f.clock.advance(200);
    const payload = { stat_data: { lower: 1, upper: 5 } };
    f.bus.emit('init', payload, 0);
    await f.clock.advance(1400);
    f.ctx.chat[0].variables = [payload]; // No render event after the write.
    await f.clock.advance(5000);
    assert.equal(f.notices.length, 0);
    assert.deepEqual(f.calls, []);
  } finally { f.close(); }
});

test('cold start waits for the primary book to be listed, including after a dead provider', async () => {
  for (const stale of [false, true]) {
    const f = openingFrame(false);
    const old = stale && mockFrame({ parent: f.parent, ctx: f.ctx, ...f.clock });
    try {
      if (old) {
        old.start();
        await until(() => old.imports.length === 1 && old.frame.Mvu);
        old.frame.closed = true; // Abrupt teardown without pagehide.
      }
      f.start();
      await f.clock.advance(3968);
      assert.equal(f.registered.length, stale ? 2 : 1, 'each frame must register before waiting');
      assert.equal(f.parent.Mvu, undefined);
      assert.equal(f.requests.length, 0);
      f.book.listed = true;
      await f.clock.advance(4468);
      await until(() => f.imports.length === 1);
      assert.equal(f.notices.length, 0);
    } finally { f.close(); if (old) old.close(); }
  }
});

test('an external MVU appearing during import wins even with a macro-expanded greeting', async () => {
  const f = openingFrame(false);
  try {
    f.ctx.characters[0].first_mes = 'hello {{user}}';
    f.ctx.chat[0].mes = 'hello Alice';
    f.start();
    await f.clock.advance(750);
    assert.equal(f.registered.length, 1);
    assert.equal(f.requests.length, 0);
    const native = {
      getMvuData() {}, parseMessage() { f.calls.push('parseMessage'); },
      events: { VARIABLE_INITIALIZED: 'init', VARIABLE_UPDATE_ENDED: 'end', COMMAND_PARSED: 'cmd' },
    };
    f.parent.Mvu = native;
    await f.clock.advance(1250);
    assert.equal(f.frame.Mvu, native);
    f.book.listed = true;
    f.ctx.chat[0].variables = [{ stat_data: { lower: 4, upper: 5 } }];
    await f.clock.advance(10000);
    assert.equal(f.requests.length, 0);
    assert.equal(f.notices.length, 0);
    assert.deepEqual(f.calls, []);
  } finally { f.close(); }
});

test('a missing book delays native startup for at most 5s and only on an unused greeting', async () => {
  for (const used of [false, true]) {
    const f = openingFrame(false);
    try {
      if (used) f.ctx.chat.push({ is_user: true, mes: 'hi' });
      f.start();
      if (!used) {
        await f.clock.advance(4999);
        assert.equal(f.requests.length, 0);
      }
      await f.clock.advance(used ? 0 : 5000);
      await until(() => f.imports.length === 1);
      assert.equal(f.notices.length, 0);
    } finally { f.close(); }
  }
});

test('the import wait and both unresponsive mirrors share one 15s activation budget', async () => {
  const f = openingFrame(false);
  const attempts = [];
  f.sandbox.fetch = (_, { signal }) => {
    attempts.push(f.clock.performance.now());
    return stall(signal);
  };
  try {
    f.start();
    await f.clock.advance(14999);
    assert.deepEqual(attempts, [5000, 10000]);
    assert.equal(f.notices.length, 0);
    await f.clock.advance(15000);
    assert.equal(f.notices.length, 1);
    assert.match(f.notices[0].message, /两个镜像.*点击重试/);
  } finally { f.close(); }
});

test('aborting a provider download on chat switch does not bypass the new greeting’s import wait', async () => {
  const f = openingFrame(false);
  const fetch = f.sandbox.fetch;
  let prior;
  f.sandbox.fetch = (url, init) => {
    if (prior) return fetch(url, init);
    prior = init.signal;
    return stall(prior);
  };
  try {
    f.book.listed = true;
    f.start();
    await f.clock.advance(100);
    f.ctx.chatId = 'b';
    f.ctx.chat = [{ mes: 'new greeting' }];
    f.book.listed = false;
    f.bus.emit('chat');
    assert.equal(prior.aborted, true);
    await f.clock.advance(2000);
    assert.equal(f.requests.length, 0);
    f.book.listed = true;
    await f.clock.advance(2500);
    await until(() => f.imports.length === 1);
    assert.equal(f.requests.length, 1);
    assert.equal(f.notices.length, 0);
  } finally { f.close(); }
});

test('chat switch restarts the import wait and pagehide cancels it', async () => {
  for (const unload of [false, true]) {
    const f = openingFrame(false);
    try {
      f.start();
      await f.clock.advance(1000);
      f.ctx.chatId = 'b';
      f.ctx.chat = [{ mes: 'hello' }];
      f.bus.emit('chat');
      await f.clock.advance(5999); // The old chat's deadline must not start this chat's provider.
      assert.equal(f.requests.length, 0);
      if (unload) {
        f.frame.dispatchEvent(new Event('pagehide'));
        f.book.listed = true;
        await f.clock.advance(12000);
        assert.equal(f.requests.length, 0);
      } else {
        await f.clock.advance(6000);
        await until(() => f.imports.length === 1);
      }
      assert.equal(f.notices.length, 0);
    } finally { f.close(); }
  }
});

test('live MVU is reused immediately and remains the sole writer during retry and late native init', async () => {
  const f = openingFrame();
  try {
    const native = f.parent.Mvu;
    f.start();
    await f.clock.advance(0);
    assert.equal(f.frame.Mvu, native);
    assert.equal(f.requests.length, 0);
    await f.clock.advance(2999);
    assert.equal(f.notices.length, 0);
    await f.clock.advance(3000);
    assert.equal(f.notices.length, 1);
    f.book.listed = true;
    f.notices[0].onclick();
    await f.clock.advance(3100);
    const payload = { stat_data: { lower: 4, upper: 5 } };
    f.bus.emit('init', payload, 0);
    await f.clock.advance(3200);
    assert.equal(f.ctx.chat[0].variables, undefined);
    f.ctx.chat[0].variables = [payload];
    const count = f.notices.length;
    await f.clock.advance(10000);
    assert.equal(f.notices.length, count);
    assert.equal(f.cleared.at(-1), f.notices.at(-1));
    assert.deepEqual(f.calls, []);
  } finally { f.close(); }
});

test('a rebuilt first_message gets its own grace period and invalidates the old notice', async () => {
  const f = openingFrame();
  try {
    f.book.listed = true;
    f.start();
    await f.clock.advance(4000);
    const old = f.notices[0];
    f.ctx.chat[0] = { mes: 'hello' };
    f.bus.emit('render', 0, 'first_message');
    assert.deepEqual(f.cleared, [old]);
    old.onclick();
    await f.clock.advance(6999);
    assert.equal(f.notices.length, 1);
    await f.clock.advance(7000);
    assert.equal(f.notices.length, 2);
    old.onclick();
    assert.equal(f.notices.length, 2);
    assert.deepEqual(f.cleared, [old]);
    assert.deepEqual(f.calls, []);
  } finally { f.close(); }
});

test('a render probe cannot swallow WORLDINFO_UPDATED before a delayed list refresh and silent native write', async () => {
  const f = openingFrame();
  try {
    f.start();
    await f.clock.advance(10000);
    assert.equal(f.notices.length, 1);
    f.bus.emit('render', 0);
    await f.clock.advance(10100);
    f.bus.emit('book', 'A');
    await f.clock.advance(11300);
    f.book.listed = true;
    await f.clock.advance(12000);
    assert.equal(f.cleared.length, 0, 'book visibility alone is not a valid first floor');
    f.ctx.chat[0].variables = [{ stat_data: { lower: 4, upper: 5 } }];
    await f.clock.advance(15100);
    assert.deepEqual(f.cleared, [f.notices[0]]);
    assert.equal(f.notices.length, 1);
    assert.deepEqual(f.calls, []);
  } finally { f.close(); }
});

test('late VARIABLE_INITIALIZED before setChatMessages clears an already-shown warning instead of re-flashing it', async () => {
  const clock = virtualClock();
  let stateReady = false;
  const cleared = [];
  const f = mockFrame({
    ...clock,
    external: true,
    hostRegister: true,
    getState: () => (stateReady ? { stat_data: { lower: 1, upper: 5 } } : {}),
    cleared,
  });
  try {
    f.start();
    await clock.advance(2999);
    assert.equal(f.notices.length, 0, 'grace window holds until 3000 ms');
    await clock.advance(3000);
    assert.equal(f.notices.length, 1);
    assert.equal(f.notices[0].timeOut, 15000, 'first-floor warning must auto-dismiss instead of sticking forever');

    // Event arrives before setChatMessages writes to floor 0.
    f.bus.emit('init');
    assert.equal(f.notices.length, 1, 'must not re-pop a duplicate warning before commit');
    await clock.advance(3050);
    stateReady = true;
    await clock.advance(3100);
    assert.ok(cleared.length > 0, 'post-commit verification must clear the warning once floor 0 lands');
    assert.equal(f.notices.length, 1);
  } finally { f.close(); }
});

test('pagehide synchronously releases card-owned host.Mvu and th_unique_check so the next card never inherits a zombie provider', async () => {
  const sharedParent = { SillyTavern: { getContext: () => ({ chatId: 'c1', characters: [{ avatar: 'card-a.png' }], characterId: 0 }) } };
  const cardA = mockFrame({
    parent: sharedParent,
    scriptId: 'script-card-a',
    freshExternal: true,
    registerUniqueCheck: true,
    hasState: false,
    getState: () => ({ stat_data: { lower: 1, upper: 5 } }),
  });
  try {
    cardA.start();
    await until(() => cardA.imports.length === 1);
    assert.ok(sharedParent.Mvu, 'Card A installed host.Mvu');
    assert.ok(sharedParent['th_unique_check.MVU变量框架'].has('script-card-a'));
  } finally {
    cardA.close();
  }
  // Synchronous pagehide must clear card-owned host.Mvu and unique-check entry even if bundle.js async pagehide never ran.
  assert.equal(sharedParent.Mvu, undefined, 'unloaded card provider must be removed synchronously from window.parent');
  assert.equal(sharedParent['th_unique_check.MVU变量框架'].has('script-card-a'), false);

  const cardB = mockFrame({
    parent: sharedParent,
    ctx: { chatId: 'c2', characters: [{ avatar: 'card-b.png' }], characterId: 0 },
    scriptId: 'script-card-b',
    freshExternal: true,
    registerUniqueCheck: true,
    getState: () => ({ stat_data: { lower: 1, upper: 5 } }),
  });
  try {
    cardB.start();
    await until(() => cardB.imports.length === 1);
    assert.ok(sharedParent.Mvu, 'Card B must load a fresh live MVU runtime');
    assert.equal(cardB.notices.length, 0);
  } finally {
    cardB.close();
  }

  // External global host.Mvu not loaded by runtime.js must remain untouched on pagehide.
  const globalMvu = {
    getMvuData() {}, parseMessage() {},
    events: { VARIABLE_INITIALIZED: 'init', VARIABLE_UPDATE_ENDED: 'end', COMMAND_PARSED: 'cmd' },
  };
  sharedParent.Mvu = globalMvu;
  const cardC = mockFrame({
    parent: sharedParent,
    ctx: { chatId: 'c3', characters: [{ avatar: 'card-c.png' }], characterId: 0 },
    scriptId: 'script-card-c',
    hostRegister: true,
    getState: () => ({ stat_data: { lower: 1, upper: 5 } }),
  });
  try {
    cardC.start();
    await until(() => cardC.registered.length === 1);
    assert.equal(cardC.imports.length, 0);
  } finally {
    cardC.close();
  }
  assert.equal(sharedParent.Mvu, globalMvu, 'global host.Mvu must never be deleted on card pagehide');
});

test('dead owner window fallback and group chat schema cleanup prevent stale registration errors', async () => {
  const sharedParent = { SillyTavern: { getContext: () => ({ chatId: 'g1', groupId: 'grp-9', characters: [], characterId: undefined }) } };
  const first = mockFrame({
    parent: sharedParent,
    ctx: { chatId: 'g1', groupId: 'grp-9', characters: [], characterId: undefined },
    scriptId: 'group-script',
    freshExternal: true,
    getState: () => ({ stat_data: { lower: 1, upper: 5 } }),
  });
  first.start();
  await until(() => first.imports.length === 1);
  // Simulate an abrupt iframe teardown without pagehide firing.
  first.frame.closed = true;

  const second = mockFrame({
    parent: sharedParent,
    ctx: { chatId: 'g1', groupId: 'grp-9', characters: [], characterId: undefined },
    scriptId: 'group-script',
    freshExternal: true,
    getState: () => ({ stat_data: { lower: 1, upper: 5 } }),
  });
  try {
    second.start();
    await until(() => second.imports.length === 1);
    assert.equal(second.registered.length, 1, 'must reclaim schema lock from dead iframe instead of throwing');
    assert.equal(second.notices.length, 0);
  } finally {
    second.close();
    first.close();
  }
});

test('empty welcome chat stays quiet and missing primary worldbook reports an accurate hint after grace period', async () => {
  const clock = virtualClock();
  const ctx = { chatId: 'empty-1', characters: [{ avatar: 'one.png' }], characterId: 0, chat: [] };
  const f = mockFrame({
    ...clock,
    external: true,
    hostRegister: true,
    ctx,
    getCharWorldbookNames: () => ({ primary: null, additional: [] }),
  });
  try {
    f.start();
    await clock.advance(5000);
    assert.equal(f.notices.length, 0, 'empty chat without message 0 must not show false first-floor warning');

    // Now message 0 arrives in a new chat, still missing a bound worldbook.
    ctx.chat = [{ mes: 'hello' }];
    ctx.chatId = 'real-1';
    f.bus.emit('chat');
    await clock.advance(7999);
    assert.equal(f.notices.length, 0);
    await clock.advance(8000);
    assert.equal(f.notices.length, 1);
    assert.match(f.notices[0].message, /未检测到已关联的角色世界书/);
  } finally { f.close(); }
});
