#!/usr/bin/env node
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { startTwOceReceiverHub } from './oce-lan-bridge.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FLAG_SET = new Set(['short-period', 'busy-callback', 'offscreen-work', 'no-cleanup-seen', 'limited', 'multiple-loops', 'declared-short']);
const METRICS = ['fps', 'domMesCount', 'activeIframes', 'skippedStreamReflows', 'longTaskCount', 'maxLongTaskMs', 'lastTtftMs'];
const args = process.argv.slice(2);
const arg = (name, fallback = '') => {
  const i = args.indexOf(name);
  return i < 0 ? fallback : (args[i + 1] ?? fallback);
};
const outDir = path.resolve(arg('--out-dir', path.join(os.tmpdir(), 'tw-oce-console')));

function safeDate(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) return null;
  const ts = Date.parse(value);
  return Number.isFinite(ts) && new Date(ts).toISOString() === value ? value : null;
}

function receiverAddresses(mode) {
  if (mode !== 'lan') return ['127.0.0.1'];
  const addresses = Object.values(os.networkInterfaces()).flat().filter(item =>
    item?.family === 'IPv4' && !item.internal &&
    /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(item.address));
  return [...new Set(addresses.map(item => item.address))];
}

export function safeLifecycle(value) {
  if (!value || value.schemaVersion !== 1 || !Array.isArray(value.rows)) return null;
  const num = v => Number.isFinite(v) && v >= 0 ? v : null;
  const integer = v => Number.isSafeInteger(v) && v >= 0 ? v : 0;
  return {
    schemaVersion: 1,
    sampledAt: safeDate(value.sampledAt),
    durationMs: num(value.durationMs),
    totals: Object.fromEntries(['frames', 'observed', 'unavailable', 'flagged'].map(k => [k, integer(value.totals?.[k])])),
    rows: value.rows.slice(0, 32).filter(row => row && typeof row === 'object' && !Array.isArray(row) &&
      Number.isSafeInteger(row.floor) && row.floor >= 0 && Number.isSafeInteger(row.frame) && row.frame >= 0).map(row => ({
      floor: integer(row.floor), frame: integer(row.frame),
      access: ['observed', 'static', 'unavailable'].includes(row.access) ? row.access : 'unavailable',
      state: ['active', 'frozen', 'detached'].includes(row.state) ? row.state : 'detached',
      intervals: integer(row.intervals), rafLoops: integer(row.rafLoops), timeouts: integer(row.timeouts),
      minPeriodMs: num(row.minPeriodMs), calls: integer(row.calls), maxTaskMs: num(row.maxTaskMs),
      cleanup: ['observed', 'unknown', 'pending'].includes(row.cleanup) ? row.cleanup : 'unknown',
      declared: row.declared && typeof row.declared === 'object' ? {
        intervals: integer(row.declared.intervals), rafLoops: integer(row.declared.rafLoops),
        timeouts: integer(row.declared.timeouts), minPeriodMs: num(row.declared.minPeriodMs),
        hasCleanup: typeof row.declared.hasCleanup === 'boolean' ? row.declared.hasCleanup : null,
      } : null,
      flags: Array.isArray(row.flags) ? [...FLAG_SET].filter(f => row.flags.includes(f)) : [],
    })),
  };
}

export function safeSnapshot(source, receiver = 'stopped') {
  // The receiver saves perfMetrics, the window exports performance and lifecycle separately.
  const perf = source?.perfMetrics ?? source?.performance ?? {};
  const performance = Object.fromEntries(METRICS.map(k => [k, Number.isFinite(perf[k]) && perf[k] >= 0 ? perf[k] : null]));
  return {
    receiver,
    updatedAt: safeDate(source?.lastSeenAt || source?.updatedAt),
    performance,
    lifecycle: safeLifecycle(source?.perfMetrics == null ? source?.lifecycle : perf.lifecycle),
  };
}

export function readSavedSnapshot(file) {
  const raw = JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
  const saved = safeSnapshot(raw, 'offline');
  if (!saved.updatedAt || (!saved.lifecycle && Object.values(saved.performance).every(n => n === null))) {
    throw new TypeError('Missing OCE statistics or reception time');
  }
  return saved;
}

// Advanced files stay on the receiving computer. The UI receives only fixed
// filenames, event counts and numeric comparison values, never the raw payload.
function comparisonOf(report) {
  const fields = ['avgFps', 'totalDomNodes', 'liveIframes', 'thermalLoadScore'];
  const phase = data => Object.fromEntries(fields.map(k => [k,
    Number.isFinite(data?.[k]) && data[k] >= 0 ? data[k] : null]));
  const nativeOff = phase(report?.nativeOff), oceOn = phase(report?.oceOn);
  return fields.some(k => nativeOff[k] !== null && oceOn[k] !== null) ? { nativeOff, oceOn } : null;
}

function openWindow(url) {
  if (process.platform === 'win32') {
    const candidates = [
      path.join(process.env.PROGRAMFILES || '', 'Google/Chrome/Application/chrome.exe'),
      path.join(process.env['PROGRAMFILES(X86)'] || '', 'Microsoft/Edge/Application/msedge.exe'),
      path.join(process.env.PROGRAMFILES || '', 'Microsoft/Edge/Application/msedge.exe'),
    ];
    for (const exe of candidates) {
      if (fs.existsSync(exe)) {
        try {
          const child = spawn(exe, ['--app=' + url, '--new-window'], { detached: true, stdio: 'ignore' });
          child.once('error', () => console.warn('请用浏览器打开上方本机地址。'));
          child.unref();
          return 'app';
        } catch {}
      }
    }
    const child = spawn('explorer.exe', [url], { detached: true, stdio: 'ignore', windowsHide: true });
    child.once('error', () => console.warn('请用浏览器打开上方本机地址。'));
    child.unref();
    return 'browser';
  }
  const cmd = process.platform === 'darwin' ? 'open' : 'xdg-open';
  const child = spawn(cmd, [url], { detached: true, stdio: 'ignore' });
  child.once('error', () => console.warn('请用浏览器打开上方本机地址。'));
  child.unref();
  return 'browser';
}

export async function startOceConsole({ port = 0, open = false, outputDir = outDir, receiverHost = '127.0.0.1', receiverPort = 18920 } = {}) {
  if (!['127.0.0.1', '::1'].includes(receiverHost)) throw new Error('本机接收地址必须是回环地址');
  let hub = null;
  let retained = null;
  let advanced = null;
  let starting = false;
  const snapshot = () => safeSnapshot(hub?.state || retained, hub ? 'running' : 'stopped');
  let lastError = '';
  let hadPage = false;
  let lastHeartbeat = Date.now();
  const windows = new Set();
  let windowConnected = false;
  const token = crypto.randomBytes(24).toString('hex');
  const page = fs.readFileSync(path.join(HERE, 'oce-console.html'), 'utf8').replaceAll('__OCE_CONTROL_TOKEN__', token);
  const json = (res, status, body) => {
    const encoded = JSON.stringify(body);
    res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', 'Content-Length': Buffer.byteLength(encoded), 'X-Content-Type-Options': 'nosniff' });
    res.end(encoded);
  };
  const readBody = (req) => new Promise((resolve, reject) => {
    let value = '';
    req.on('data', chunk => { value += chunk; if (value.length > 4096) req.destroy(); });
    req.on('end', () => { try { resolve(value ? JSON.parse(value) : {}); } catch { reject(new Error('请求格式错误')); } });
    req.on('error', reject);
  });
  const server = http.createServer(async (req, res) => {
    const address = server.address();
    const expectedHost = '127.0.0.1:' + address.port;
    if (req.headers.host !== expectedHost) { json(res, 403, { ok: false, error: '仅允许本机窗口' }); return; }
    const requestUrl = new URL(req.url || '/', 'http://' + expectedHost);
    if (req.method === 'GET' && requestUrl.pathname === '/') {
      hadPage = true; lastHeartbeat = Date.now();
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY', 'Content-Security-Policy': "default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'" });
      res.end(page); return;
    }
    if (req.headers.origin !== 'http://' + expectedHost || req.headers['x-oce-control'] !== token) {
      json(res, 403, { ok: false, error: '控制请求被拒绝' }); return;
    }
    if (req.method !== 'POST') { json(res, 405, { ok: false }); return; }
    try {
      if (requestUrl.pathname === '/api/window') {
        // A suspended/minimized renderer can throttle JS timers for minutes.
        // Track the open page separately from its performance polling interval.
        windows.add(res);
        windowConnected = true;
        res.once('close', () => {
          windows.delete(res);
          lastHeartbeat = Date.now();
        });
        res.writeHead(200, { 'Content-Type': 'text/plain', 'Cache-Control': 'no-store' });
        res.write('ready\n');
        return;
      }
      if (requestUrl.pathname === '/api/state' || requestUrl.pathname === '/api/heartbeat') {
        lastHeartbeat = Date.now();
        json(res, 200, { ok: true, ...snapshot(), fpsAt: (hub?.state || retained)?.fpsAt || null, advanced: advanced && { ...advanced, logCount: (hub?.state || retained)?.logs?.length || 0 }, mode: hub?.mode || null, pin: hub?.pin || null, port: hub?.port || null, addresses: hub?.addresses || [], pairedClients: hub?.state.pairedClients || 0, error: lastError });
      } else if (requestUrl.pathname === '/api/start') {
        if (hub) { json(res, 200, { ok: true }); return; }
        const body = await readBody(req);
        if (starting || hub || closing) { json(res, 409, { ok: false, error: '接收状态已改变，请刷新。' }); return; }
        const debug = body.profile === 'advanced';
        if (debug && body.confirmLogs !== true) {
          json(res, 400, { ok: false, error: '请先确认接收本次调试日志。' }); return;
        }
        starting = true;
        const mode = body.mode === 'lan' ? 'lan' : 'local';
        const requestedPort = Number.isInteger(body.port) && body.port >= 0 && body.port < 65536 ? body.port : receiverPort;
        const sanitizePerfMetrics = (payload) => {
          const safe = safeSnapshot({ perfMetrics: payload });
          const fields = Object.fromEntries(Object.entries(safe.performance).filter(([, value]) => value !== null));
          if (safe.lifecycle) fields.lifecycle = safe.lifecycle;
          return fields;
        };
        const addresses = receiverAddresses(mode);
        if (!addresses.length) throw new Error('未找到可用的局域网地址，请检查网络或改用本机模式。');
        const folder = debug ? path.join(outputDir, 'advanced-' + new Date().toISOString().replace(/[:.]/g, '-') + '-' + crypto.randomBytes(3).toString('hex')) : outputDir;
        const files = debug ? { folder, screenshotAt: null, layoutAt: null, reportAt: null, comparison: null } : null;
        const candidate = await startTwOceReceiverHub({
          host: mode === 'lan' ? '0.0.0.0' : receiverHost, port: requestedPort,
          outDir: folder, quiet: true, persistSessionFile: false, persistTelemetrySnapshot: true,
          statsOnly: !debug, allowArtifacts: debug, allowCommands: false, sanitizePerfMetrics,
          onArtifactSaved(record, payload) {
            if (!files) return;
            const names = record.files.map(file => path.basename(file));
            if (names.includes('latest-screenshot.png')) files.screenshotAt = record.savedAt;
            if (names.some(name => name.startsWith('oce-layout-map-'))) files.layoutAt = record.savedAt;
            if (names.includes('latest-ab-report.json')) {
              files.reportAt = record.savedAt;
              files.comparison = comparisonOf(payload);
            }
          },
          autoScreenshot: false, autoAb: false,
        });
        if (closing) { await candidate.close(); json(res, 409, { ok: false }); return; }
        candidate.mode = mode;
        candidate.addresses = addresses;
        hub = candidate;
        advanced = files;
        retained = null;
        starting = false;
        lastError = '';
        json(res, 200, { ok: true, mode, port: hub.port });
      } else if (requestUrl.pathname === '/api/stop') {
        if (hub) {
          const old = hub;
          retained = old.state;
          hub = null;
          await old.close();
        }
        lastError = '';
        json(res, 200, { ok: true });
      } else if (requestUrl.pathname === '/api/export') {
        const body = JSON.stringify(snapshot(), null, 2);
        res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Content-Disposition': 'attachment; filename="oce-lifecycle-snapshot.json"', 'Cache-Control': 'no-store', 'Content-Length': Buffer.byteLength(body) });
        res.end(body);
      } else if (requestUrl.pathname === '/api/exit') {
        json(res, 200, { ok: true });
        setImmediate(() => close());
      } else {
        json(res, 404, { ok: false, error: '未知操作' });
      }
    } catch (error) {
      if (requestUrl.pathname === '/api/start') starting = false;
      lastError = error?.code === 'EADDRINUSE'
        ? '接收端口已被使用，请先停止另一个接收窗口。'
        : String(error?.message || '接收操作未完成。');
      json(res, 500, { ok: false, error: lastError });
    }
  });
  await new Promise((resolve, reject) => { server.once('error', reject); server.listen(port, '127.0.0.1', resolve); });
  const url = 'http://127.0.0.1:' + server.address().port + '/';
  let closing = false;
  const close = async () => {
    if (closing) return; closing = true;
    clearInterval(watchdog);
    for (const view of windows) view.end();
    if (hub) { const old = hub; hub = null; await old.close(); }
    await new Promise(resolve => server.close(resolve));
  };
  const watchdog = setInterval(() => {
    if (hadPage && !windows.size && Date.now() - lastHeartbeat > (windowConnected ? 6000 : 30000)) close();
  }, 2000);
  watchdog.unref();
  if (open) openWindow(url);
  return { url, close, getHub: () => hub };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (args[0] === 'snapshot') {
    const file = path.resolve(arg('--file', path.join(outDir, 'latest-telemetry.json')));
    try {
      console.log(JSON.stringify(readSavedSnapshot(file), null, 2));
    } catch {
      console.error('未找到带有接收时间的有效 OCE 统计。请检查文件或从诊断台重新导出。');
      process.exitCode = 1;
    }
  } else {
    startOceConsole({ port: Number(arg('--port', '0')) || 0, open: !args.includes('--no-open') }).then(({ url }) => {
      console.log('OCE 本机控制窗口：' + url);
      console.log('接收器尚未启动。请在窗口内选择仅本机或同网接收。');
    }).catch(err => { console.error('OCE 控制窗口启动失败：' + err.message); process.exitCode = 1; });
  }
}
