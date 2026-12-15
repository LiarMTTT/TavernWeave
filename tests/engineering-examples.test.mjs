import assert from 'node:assert/strict';
import { EventEmitter } from 'node:events';
import fs from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const guideRoot = new URL('../skills/consult-tavernweave-library/references/st-guides/', import.meta.url);

function readGuide(name) {
  return fs.readFileSync(new URL(name, guideRoot), 'utf8');
}

function fencedJavascript(document, marker) {
  const matches = [...document.matchAll(/^```(?:javascript|js)\r?\n([\s\S]*?)^```/gm)]
    .map((match) => match[1])
    .filter((code) => code.includes(marker));
  assert.equal(matches.length, 1, `expected one JavaScript example containing ${marker}`);
  return matches[0];
}

function eventHarness(modern) {
  const listeners = new Map();
  const stopped = [];
  const removed = [];
  const events = {
    GENERATION_AFTER_COMMANDS: 'after-commands',
    GENERATE_BEFORE_COMBINE_PROMPTS: 'before-combine',
    CHAT_COMPLETION_PROMPT_READY: 'prompt-ready',
    CHAT_CHANGED: 'chat-changed',
  };
  const unregister = (name, listener) => {
    listeners.get(name)?.delete(listener);
  };
  const register = (name, listener) => {
    if (!listeners.has(name)) listeners.set(name, new Set());
    listeners.get(name).add(listener);
    if (!modern) return undefined;
    return { stop() { stopped.push(name); unregister(name, listener); } };
  };
  const remove = (name, listener) => {
    removed.push(name);
    unregister(name, listener);
  };
  const emit = (name) => {
    for (const listener of [...listeners.get(name) || []]) listener();
  };
  const active = () => [...listeners.values()].reduce((sum, set) => sum + set.size, 0);
  return { events, register, remove, emit, active, stopped, removed };
}

for (const modern of [true, false]) {
  const variant = modern ? '4.13.0 / 4.8.19 stop object' : 'legacy void return';

  test(`C1 extracted listener sample cleans rebinds and timers (${variant})`, () => {
    const guide = readGuide('C1_前端基础-TavernHelper与iframe.md');
    const code = fencedJavascript(guide, 'function bindEvents(injectGenerationPrompts, ensureWandEntry)');
    const bus = eventHarness(modern);
    const host = { eventOn: bus.register, eventRemoveListener: bus.remove, tavern_events: bus.events };
    const timers = new Map();
    let nextTimer = 0;
    let injected = 0;
    let wandEntries = 0;
    const context = {
      window: host,
      hostWindow: () => host,
      eventMakeFirst: bus.register,
      setTimeout: (callback, delay) => {
        const id = ++nextTimer;
        timers.set(id, { callback, delay });
        return id;
      },
      clearTimeout: (id) => timers.delete(id),
    };
    const api = vm.runInNewContext(`${code}\n({ bindEvents, destroy, disposers, pendingTimers })`, context);
    const bind = () => api.bindEvents(() => { injected++; }, () => { wandEntries++; });

    bind();
    assert.equal(bus.active(), 4);
    bus.emit(bus.events.GENERATION_AFTER_COMMANDS);
    assert.equal(injected, 1);
    bus.emit(bus.events.CHAT_CHANGED);
    assert.equal(timers.size, 1);
    assert.equal([...timers.values()][0].delay, 250);

    bind();
    assert.equal(bus.active(), 4, 'rebind should replace subscriptions');
    assert.equal(timers.size, 0, 'rebind should cancel pending work');
    bus.emit(bus.events.CHAT_CHANGED);
    assert.equal(timers.size, 1);
    api.destroy();
    assert.equal(bus.active(), 0);
    assert.equal(api.disposers.length, 0);
    assert.equal(api.pendingTimers.size, 0);
    assert.equal(timers.size, 0);
    bus.emit(bus.events.CHAT_CHANGED);
    assert.equal(wandEntries, 0);
    assert.equal(modern ? bus.stopped.length : bus.removed.length, 8);
  });

  test(`C2 extracted generation listeners dispose callable handles (${variant})`, () => {
    const guide = readGuide('C2_前端应用-状态栏与控制中心.md');
    const fenced = fencedJavascript(guide, 'function bindGenerationEvents()');
    const code = fenced.slice(fenced.indexOf('function bindGenerationEvents()'));
    const bus = eventHarness(modern);
    const host = { tavern_events: bus.events };
    let injected = 0;
    const context = {
      window: host,
      hostWindow: () => host,
      eventMakeFirst: bus.register,
      eventOn: bus.register,
      eventRemoveListener: bus.remove,
      injectGenerationPrompts: () => { injected++; },
      disposers: [],
    };
    const bindGenerationEvents = vm.runInNewContext(`${code}\nbindGenerationEvents`, context);
    bindGenerationEvents();
    assert.equal(bus.active(), 3);
    bus.emit(bus.events.CHAT_COMPLETION_PROMPT_READY);
    assert.equal(injected, 1);
    assert.equal(context.disposers.length, 3);
    for (const dispose of context.disposers.splice(0)) dispose();
    assert.equal(bus.active(), 0);
    bus.emit(bus.events.CHAT_COMPLETION_PROMPT_READY);
    assert.equal(injected, 1);
    assert.equal(modern ? bus.stopped.length : bus.removed.length, 3);
  });
}

test('A5 hook example registers at the documented stage and degrades when absent', () => {
  const code = fencedJavascript(readGuide('A5_渲染管线与宏.md'), 'messageFormatter.addHook((mes, ctx)');
  const registrations = [];
  const formatter = {
    stage: { AFTER_MARKDOWN: 'afterMarkdown' },
    order: { NORMAL: 50 },
    addHook: (callback, options) => registrations.push({ callback, options }),
  };
  vm.runInNewContext(code, { SillyTavern: { getContext: () => ({ messageFormatter: formatter }) } });
  assert.equal(registrations.length, 1);
  assert.equal(registrations[0].options.stage, 'afterMarkdown');
  assert.equal(registrations[0].options.order, 50);
  assert.equal(registrations[0].callback('<b>message</b>', {}), '<b>message</b>');
  vm.runInNewContext(code, { SillyTavern: { getContext: () => ({}) } });
  assert.equal(registrations.length, 1, 'older host must not add a hook');
});

test('A5 macro example uses the category constant and callback context', () => {
  const code = fencedJavascript(readGuide('A5_渲染管线与宏.md'), "macros.register('myMacro'");
  const registrations = [];
  const macros = {
    category: { UTILITY: 'utility-category' },
    register: (name, config) => registrations.push({ name, config }),
  };
  vm.runInNewContext(code, { SillyTavern: { getContext: () => ({ macros }) } });
  assert.equal(registrations.length, 1);
  assert.equal(registrations[0].name, 'myMacro');
  assert.equal(registrations[0].config.category, macros.category.UTILITY);
  assert.equal(registrations[0].config.handler({ env: {} }), 'computed value');
});

test('D5 interface table keeps the fixed-version contracts separate', () => {
  const guide = readGuide('D5_ST扩展开发完整指南.md');
  const toolRow = guide.split('\n').find((line) => line.startsWith('| `registerFunctionTool(config)` |'));
  const formatterRow = guide.split('\n').find((line) => line.startsWith('| `messageFormatting` / `messageFormatter` |'));
  assert.match(toolRow || '', /\| void（v1\.19\.1 固定源码） \|/);
  assert.match(formatterRow || '', /前者.*不是 hook 注册器.*后者.*hook 注册对象/);
  assert.match(guide, /旧四位置参数仍有兼容分支/);
});

test('E3 TTS completion sample filters capabilities and returns a real disposer', () => {
  const code = fencedJavascript(readGuide('E3_音频媒体与多模态.md'), 'function watchTtsCompletion(context, onComplete)');
  const watchTtsCompletion = vm.runInNewContext(`${code}\nwatchTtsCompletion`);
  const source = new EventEmitter();
  const completed = [];
  const dispose = watchTtsCompletion(
    { eventSource: source, eventTypes: { TTS_JOB_COMPLETE: 'tts-complete' } },
    (messageId) => completed.push(messageId),
  );
  assert.equal(typeof dispose, 'function');
  source.emit('tts-complete', { messageId: 7, characterName: 'unused' });
  assert.deepEqual(completed, [7]);
  dispose();
  source.emit('tts-complete', { messageId: 8 });
  assert.deepEqual(completed, [7]);
  assert.equal(watchTtsCompletion({ eventSource: source }, () => {}), null);
  assert.equal(watchTtsCompletion({ eventTypes: { TTS_JOB_COMPLETE: 'tts-complete' } }, () => {}), null);
});
