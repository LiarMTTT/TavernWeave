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
    emit(name) { for (const handler of handlers.get(name) ?? []) handler(); },
  };
}

function mockFrame(options = {}) {
  const bus = signalBus();
  const frame = new EventTarget();
  const ctx = options.ctx ?? { chatId: 'a', characters: [{ avatar: 'one.png' }], characterId: 0 };
  const external = options.legacyMvu
    ? { getMvuData() {}, parseMessage() {}, events: { VARIABLE_UPDATE_ENDED: 'end' } }
    : { getMvuData() {}, parseMessage() {}, events: { VARIABLE_INITIALIZED: 'init', VARIABLE_UPDATE_ENDED: 'end', COMMAND_PARSED: 'cmd' } };
  const parent = { SillyTavern: { getContext: () => ctx } };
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
  const key = 'twRuntimeTest' + randomUUID().replaceAll('-', '');
  globalThis[key] = {
    async loaded() {
      imports.push('runtime');
      if (options.failEvaluate?.(imports.length)) throw new Error('sub-import 503');
      if (options.executionGate) await options.executionGate;
      parent.Mvu = external;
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
    getScriptId: () => 'script-1',
    getVariables: () => (options.getState ? options.getState() : (options.hasState ? { stat_data: {} } : {})),
    eventOn: bus.on, tavern_events: { CHAT_CHANGED: 'chat', CHARACTER_MESSAGE_RENDERED: 'render' },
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
  const schema = 'const createSchema = (() => {\nconst host = "isolated";\nfunction createSchema() {return {safeParse: v => ({success:v.lower <= v.upper})}}\nreturn createSchema;\n})();';
  const start = () => runInNewContext(runtime.replace('/* TW:SCHEMA */', schema), sandbox, {
    importModuleDynamically: constants.USE_MAIN_CONTEXT_DEFAULT_LOADER,
  });
  return {
    bus, ctx, notices, requests, imports, registered, blobs, start, sandbox,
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
  const f = mockFrame({ external: true, hostRegister: true, fail: () => true });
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
  const f = mockFrame({ external: true });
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
  const f = mockFrame({ fail: url => url.includes('testingcf.') });
  try {
    f.start();
    await until(() => f.notices.length);
    assert.equal(f.imports.length, 1);
    assert.equal(f.registered.length, 1);
    assert.deepEqual(f.requests.map(url => new URL(url).hostname), [
      'testingcf.jsdelivr.net', 'cdn.jsdelivr.net', 'testingcf.jsdelivr.net', 'cdn.jsdelivr.net',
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
  const f = mockFrame({ beforeFetch(url, init) {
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
  const f = mockFrame({ beforeFetch(url, init) {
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
