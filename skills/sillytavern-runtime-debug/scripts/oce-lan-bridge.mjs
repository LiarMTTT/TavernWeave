#!/usr/bin/env node
/**
 * @file skills/sillytavern-runtime-debug/scripts/oce-lan-bridge.mjs
 * Zero-Dependency Same-Wi-Fi 6-Digit PIN Debug & Telemetry Bridge between
 * TavernWeave (TW on PC) and ST-Overclocking Engine (OCE on SillyDroid / Mobile / Local ST).
 *
 * Supported Topologies (Same Wi-Fi / LAN or Localhost ONLY):
 * 1. `serve`   — Starts a PC Receiver Hub (`0.0.0.0:18920`) with a 6-digit numeric PIN.
 *                Pure-frontend OCE (e.g. SillyDroid installed via GitHub URL without any backend
 *                server-plugin) pairs by entering the 6-digit PIN and pushes live logs, real-device
 *                `.png` screenshots, and OCE ON vs OFF performance/thermal A/B reports to PC.
 * 2. `connect` — Pairs from PC to an OCE Server-Plugin (`0.0.0.0:18910`) on the same Wi-Fi using
 *                ONLY the 6-digit PIN (auto-discovered via UDP broadcast + `/24` LAN scan).
 * 3. `trigger` — Sends an on-demand command (`screenshot` | `ab-compare` | `toggle` | `status`)
 *                to an already-running local `serve` Hub.
 *
 * Scope Boundary:
 * Cloud SillyTavern / public-internet deployments are NOT supported for PIN pairing (no public relay).
 * For Cloud SillyTavern, export the sanitized `.json` diagnostic bundle from OCE's modal instead.
 */

import http from 'node:http';
import dgram from 'node:dgram';
import os from 'node:os';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { URL } from 'node:url';

const DEFAULT_HUB_PORT = 18920;
const DEFAULT_PLUGIN_PORT = 18910;
const DEFAULT_UDP_PORT = 18911;
const MAX_BODY_BYTES = 20 * 1024 * 1024;

export const CLOUD_ST_BOUNDARY_NOTE =
  '[适用范围声明 / Scope Notice] 6 位 PIN 码远程联调仅支持「同一局域网 / 同一 Wi-Fi」（或同机 localhost）。云酒馆 / 公网部署暂不支持 PIN 码直连配对（无公网中继穿透），请使用 OCE 面板内「下载脱敏诊断包 (.json)」离线排查。';

export function generateSixDigitPin() {
  const n = crypto.randomInt(0, 1000000);
  return String(n).padStart(6, '0');
}

export function verifyPinConstantTime(provided, expected) {
  const a = Buffer.from(String(provided || '').trim());
  const b = Buffer.from(String(expected || '').trim());
  if (a.length === 0 || a.length !== b.length) return false;
  return crypto.timingSafeEqual(a, b);
}

export function listLocalLanIpv4Subnets() {
  const nets = os.networkInterfaces() || {};
  const list = [];
  for (const [ifName, entries] of Object.entries(nets)) {
    if (!Array.isArray(entries)) continue;
    for (const net of entries) {
      const fam = typeof net.family === 'string' ? net.family : (net.family === 4 ? 'IPv4' : '');
      if (fam === 'IPv4' && !net.internal && net.address) {
        const parts = net.address.split('.');
        const prefix24 = parts.length === 4 ? `${parts[0]}.${parts[1]}.${parts[2]}` : null;
        list.push({ ifName, address: net.address, netmask: net.netmask || '255.255.255.0', prefix24 });
      }
    }
  }
  list.sort((a, b) => {
    const rank = (ip) => (ip.startsWith('192.168.') ? 0 : ip.startsWith('10.') ? 1 : 2);
    return rank(a.address) - rank(b.address);
  });
  return list;
}

function saveDataUrlPng(dataUrl, destPath) {
  const str = String(dataUrl || '');
  const idx = str.indexOf('base64,');
  if (idx < 0) return false;
  const b64 = str.slice(idx + 7);
  fs.mkdirSync(path.dirname(destPath), { recursive: true });
  fs.writeFileSync(destPath, Buffer.from(b64, 'base64'));
  return true;
}

function writeArtifactFilesToDisk(outDir, kind, payload) {
  fs.mkdirSync(outDir, { recursive: true });
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const savedFiles = [];

  if (kind === 'screenshot' && payload) {
    const pngPath = path.join(outDir, `oce-screenshot-${stamp}.png`);
    const latestPngPath = path.join(outDir, 'latest-screenshot.png');
    if (saveDataUrlPng(payload.dataUrl, pngPath)) {
      fs.copyFileSync(pngPath, latestPngPath);
      savedFiles.push(pngPath, latestPngPath);
    }
    if (payload.layoutMap) {
      const mapPath = path.join(outDir, `oce-layout-map-${stamp}.json`);
      const latestMapPath = path.join(outDir, 'latest-layout-map.json');
      const json = JSON.stringify(payload.layoutMap, null, 2);
      fs.writeFileSync(mapPath, json, 'utf8');
      fs.writeFileSync(latestMapPath, json, 'utf8');
      savedFiles.push(mapPath);
    }
  } else if (kind === 'ab-report' && payload) {
    const mdPath = path.join(outDir, `oce-ab-report-${stamp}.md`);
    const latestMd = path.join(outDir, 'latest-ab-report.md');
    const jsonPath = path.join(outDir, `oce-ab-report-${stamp}.json`);
    const latestJson = path.join(outDir, 'latest-ab-report.json');

    if (payload.markdownSummary) {
      fs.writeFileSync(mdPath, payload.markdownSummary + '\n', 'utf8');
      fs.writeFileSync(latestMd, payload.markdownSummary + '\n', 'utf8');
      savedFiles.push(mdPath, latestMd);
    }

    // Strip bulky base64 strings from JSON file after extracting real PNGs
    const cleanReport = {
      ...payload,
      screenshots: {
        oceOn: payload.screenshots?.oceOn
          ? { width: payload.screenshots.oceOn.width, height: payload.screenshots.oceOn.height, layoutMap: payload.screenshots.oceOn.layoutMap }
          : null,
        nativeOff: payload.screenshots?.nativeOff
          ? { width: payload.screenshots.nativeOff.width, height: payload.screenshots.nativeOff.height, layoutMap: payload.screenshots.nativeOff.layoutMap }
          : null,
      },
    };
    if (payload.screenshots?.oceOn?.dataUrl) {
      const onPng = path.join(outDir, `oce-ab-on-${stamp}.png`);
      if (saveDataUrlPng(payload.screenshots.oceOn.dataUrl, onPng)) {
        cleanReport.screenshots.oceOn.file = onPng;
        savedFiles.push(onPng);
      }
    }
    if (payload.screenshots?.nativeOff?.dataUrl) {
      const offPng = path.join(outDir, `oce-ab-off-${stamp}.png`);
      if (saveDataUrlPng(payload.screenshots.nativeOff.dataUrl, offPng)) {
        cleanReport.screenshots.nativeOff.file = offPng;
        savedFiles.push(offPng);
      }
    }

    const cleanJsonStr = JSON.stringify(cleanReport, null, 2);
    fs.writeFileSync(jsonPath, cleanJsonStr, 'utf8');
    fs.writeFileSync(latestJson, cleanJsonStr, 'utf8');
    savedFiles.push(jsonPath, latestJson);
  }

  return savedFiles;
}

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on('data', (c) => {
      const b = Buffer.isBuffer(c) ? c : Buffer.from(c);
      size += b.length;
      if (size > MAX_BODY_BYTES) {
        reject(new Error('Body exceeds 20MB limit'));
        req.destroy();
        return;
      }
      chunks.push(b);
    });
    req.on('end', () => {
      try {
        const str = Buffer.concat(chunks).toString('utf8');
        resolve(str.trim() ? JSON.parse(str) : {});
      } catch (err) {
        reject(err);
      }
    });
    req.on('error', reject);
  });
}

function sendJson(res, status, obj) {
  const body = JSON.stringify(obj);
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type, X-OCE-Pin, X-Stage-Token',
    'Content-Length': Buffer.byteLength(body),
  });
  res.end(body);
}

/**
 * Starts the PC TavernWeave Receiver Hub (`0.0.0.0:18920`) for 6-digit PIN pairing.
 */
export async function startTwOceReceiverHub({
  pin = generateSixDigitPin(),
  port = DEFAULT_HUB_PORT,
  outDir = path.resolve(process.cwd(), 'oce-debug-out'),
  autoScreenshot = false,
  autoAb = false,
  abPhaseDurationMs = 1500,
  onArtifactSaved = null,
  quiet = false,
  host = '0.0.0.0',
  persistSessionFile = true,
  persistTelemetrySnapshot = true,
  statsOnly = false,
  allowArtifacts = true,
  allowCommands = true,
  sanitizePerfMetrics = null,
} = {}) {
  const cleanPin = String(pin).trim();
  if (!/^\d{6}$/.test(cleanPin)) {
    throw new Error(`PIN must be 6 digits (got: ${pin})`);
  }

  fs.mkdirSync(outDir, { recursive: true });
  const hubState = {
    pin: cleanPin,
    port,
    outDir,
    pairedClients: 0,
    firstIngestHandled: false,
    lastSeenAt: null,
    environment: {},
    perfMetrics: {},
    hookHealth: {},
    logs: [],
    commandQueue: [],
    savedArtifacts: [],
  };

  const enqueueCommand = (command, args = {}) => {
    const entry = {
      cmdId: `twcmd_${Date.now()}_${crypto.randomBytes(2).toString('hex')}`,
      command,
      args,
      queuedAt: new Date().toISOString(),
    };
    hubState.commandQueue.push(entry);
    return entry;
  };

  const server = http.createServer(async (req, res) => {
    if (req.method === 'OPTIONS') {
      res.writeHead(204, {
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, X-OCE-Pin, X-Stage-Token',
      });
      res.end();
      return;
    }

    const parsed = new URL(req.url || '/', `http://${req.headers.host || '127.0.0.1'}`);
    const reqPin = parsed.searchParams.get('pin')
      || parsed.searchParams.get('token')
      || req.headers['x-oce-pin']
      || req.headers['x-stage-token']
      || '';

    if (!verifyPinConstantTime(reqPin, cleanPin)) {
      sendJson(res, 401, { ok: false, error: 'Invalid 6-digit PIN' });
      return;
    }

    const p = parsed.pathname;

    if (req.method === 'GET' && p === '/oce-hub/hello') {
      hubState.pairedClients += 1;
      sendJson(res, 200, {
        ok: true,
        service: 'tw-oce-hub',
        ...(statsOnly ? { statsOnly: true } : {}),
        scopeNotice: CLOUD_ST_BOUNDARY_NOTE,
      });
      return;
    }

    if (req.method === 'POST' && p === '/oce-hub/ingest') {
      try {
        const body = await readJsonBody(req);
        if (statsOnly) {
          const metrics = sanitizePerfMetrics?.(body.perfMetrics) || {};
          if (!Object.keys(metrics).length) {
            sendJson(res, 400, { ok: false, error: 'No supported metrics' });
            return;
          }
          // A heartbeat without an FPS reading means the tab is hidden or still warming up.
          if ('domMesCount' in metrics && !('fps' in metrics)) delete hubState.perfMetrics.fps;
          Object.assign(hubState.perfMetrics, metrics);
        } else {
          if (body.environment) Object.assign(hubState.environment, body.environment);
          if (body.perfMetrics) Object.assign(hubState.perfMetrics, body.perfMetrics);
        }
        hubState.lastSeenAt = new Date().toISOString();
        // Sending a floor report is independent of frame-rate sampling.
        if (Number.isFinite(body.perfMetrics?.fps) && body.perfMetrics.fps >= 0) {
          hubState.fpsAt = hubState.lastSeenAt;
        } else if (Number.isFinite(body.perfMetrics?.domMesCount)) {
          hubState.fpsAt = null;
        }
        if (!statsOnly && body.hookHealth) Object.assign(hubState.hookHealth, body.hookHealth);
        if (!statsOnly && Array.isArray(body.events)) {
          hubState.logs.push(...body.events);
          if (hubState.logs.length > 2000) {
            hubState.logs.splice(0, hubState.logs.length - 2000);
          }
        }

        // Persist only the allowlisted snapshot in the desktop console.
        if (persistTelemetrySnapshot) fs.writeFileSync(
          path.join(outDir, 'latest-telemetry.json'),
          JSON.stringify(statsOnly
            ? { updatedAt: hubState.lastSeenAt, perfMetrics: hubState.perfMetrics }
            : {
              updatedAt: hubState.lastSeenAt,
              scopeNotice: CLOUD_ST_BOUNDARY_NOTE,
              environment: hubState.environment,
              perfMetrics: hubState.perfMetrics,
              hookHealth: hubState.hookHealth,
              recentLogs: hubState.logs.slice(-120),
            }, null, 2),
          'utf8',
        );

        if (!hubState.firstIngestHandled) {
          hubState.firstIngestHandled = true;
          if (!quiet) {
            console.log(`\n🟢 [TW-OCE] 已成功配对实机设备: ${hubState.environment.platform || ''} | ${hubState.environment.viewport || ''} | SillyDroid=${Boolean(hubState.environment.sillyDroidDetected)}`);
          }
          if (allowCommands && !statsOnly && autoScreenshot) enqueueCommand('capture_screenshot');
          if (allowCommands && !statsOnly && autoAb) enqueueCommand('run_ab_compare', { phaseDurationMs: abPhaseDurationMs });
        }

        const cmds = statsOnly || !allowCommands ? [] : hubState.commandQueue.splice(0, hubState.commandQueue.length);
        sendJson(res, 200, { ok: true, commands: cmds });
      } catch (err) {
        sendJson(res, 400, { ok: false, error: err.message });
      }
      return;
    }

    if (req.method === 'POST' && p === '/oce-hub/artifact') {
      if (statsOnly || !allowArtifacts) { sendJson(res, 403, { ok: false, error: 'Artifacts disabled' }); return; }
      try {
        const body = await readJsonBody(req);
        const kind = String(body.kind || 'unknown');
        const files = writeArtifactFilesToDisk(outDir, kind, body.payload);
        const record = { kind, cmdId: body.cmdId || null, savedAt: new Date().toISOString(), files };
        hubState.savedArtifacts.push(record);
        if (!quiet) {
          console.log(`\n📥 [TW-OCE] 收到实机回传产物 [${kind}]:`);
          for (const f of files) console.log(`   -> ${f}`);
          if (kind === 'ab-report' && body.payload?.markdownSummary) {
            console.log('\n' + body.payload.markdownSummary + '\n');
          }
        }
        onArtifactSaved?.(record, body.payload);
        sendJson(res, 200, { ok: true, files });
      } catch (err) {
        sendJson(res, 400, { ok: false, error: err.message });
      }
      return;
    }

    if (req.method === 'GET' && p === '/oce-hub/status') {
      sendJson(res, 200, {
        ok: true,
        scopeNotice: CLOUD_ST_BOUNDARY_NOTE,
        ...(statsOnly || !persistSessionFile ? {} : { pin: cleanPin }),
        port: hubState.port,
        outDir,
        lastSeenAt: hubState.lastSeenAt,
        environment: hubState.environment,
        perfMetrics: hubState.perfMetrics,
        logCount: hubState.logs.length,
        savedArtifacts: hubState.savedArtifacts,
      });
      return;
    }

    if (req.method === 'POST' && p === '/oce-hub/command') {
      if (statsOnly || !allowCommands) { sendJson(res, 403, { ok: false, error: 'Commands disabled' }); return; }
      try {
        const body = await readJsonBody(req);
        const entry = enqueueCommand(String(body.command || ''), body.args || {});
        sendJson(res, 200, { ok: true, queued: entry });
      } catch (err) {
        sendJson(res, 400, { ok: false, error: err.message });
      }
      return;
    }

    sendJson(res, 404, { ok: false, error: 'Unknown route' });
  });

  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(port, host, () => {
      const addr = server.address();
      hubState.port = typeof addr === 'object' && addr ? addr.port : port;
      resolve();
    });
  });

  const lanNets = listLocalLanIpv4Subnets();
  if (persistSessionFile) {
    fs.writeFileSync(
      path.join(outDir, 'active-hub-session.json'),
      JSON.stringify({
        pin: cleanPin,
        port: hubState.port,
        lanIps: lanNets.map((n) => n.address),
        startedAt: new Date().toISOString(),
      }, null, 2),
      'utf8',
    );
  }

  if (!quiet) {
    console.log('======================================================================');
    console.log('📡 TavernWeave × ST-Overclocking Engine 同网 PIN 码联调接收台已启动');
    console.log(CLOUD_ST_BOUNDARY_NOTE);
    console.log('----------------------------------------------------------------------');
    console.log(`🔢 6 位数字配对 PIN 码 :  ${cleanPin}`);
    console.log(`📶 本机局域网 IP       :  ${lanNets.map((n) => `${n.address}:${hubState.port}`).join(' , ') || `127.0.0.1:${hubState.port}`}`);
    console.log(`📂 截图与诊断输出目录  :  ${outDir}`);
    console.log('👉 在 OCE 的「TW 互联 → 高级调试工具」允许配对日志接收器，按提示输入配对码。跨设备还需填电脑地址。');
    console.log('======================================================================');
  }

  return {
    pin: cleanPin,
    port: hubState.port,
    outDir,
    state: hubState,
    enqueueCommand,
    close: () => new Promise((resolve) => server.close(() => resolve())),
  };
}

/**
 * Discovers an OCE `server-plugin` (`:18910`) on the same Wi-Fi using ONLY the 6-digit PIN.
 */
export async function discoverOceServerPluginByPin({
  pin,
  hostHint = '',
  port = DEFAULT_PLUGIN_PORT,
  udpPort = DEFAULT_UDP_PORT,
} = {}) {
  const cleanPin = String(pin || '').trim();
  if (!/^\d{6}$/.test(cleanPin)) {
    throw new Error('请提供有效的 6 位纯数字 PIN 码 (--pin 123456)');
  }

  const probeHttp = async (ip, targetPort, timeoutMs = 450) => {
    try {
      const res = await fetch(`http://${ip}:${targetPort}/api/hello?pin=${encodeURIComponent(cleanPin)}`, {
        signal: AbortSignal.timeout(timeoutMs),
      });
      if (!res.ok) return null;
      const data = await res.json();
      if (data?.ok && data?.service === 'st-overclocking-engine') {
        return { ip, port: targetPort, baseUrl: `http://${ip}:${targetPort}`, info: data };
      }
    } catch {
      // Unreachable
    }
    return null;
  };

  if (hostHint) {
    const direct = await probeHttp(hostHint, port, 1200);
    if (direct) return direct;
  }

  const localHit = await probeHttp('127.0.0.1', port, 400);
  if (localHit) return localHit;

  // 1. Fast UDP broadcast discovery (`<30ms` on LANs allowing broadcast)
  const udpCandidate = await new Promise((resolve) => {
    let settled = false;
    const finish = (val) => {
      if (settled) return;
      settled = true;
      try { sock.close(); } catch {}
      resolve(val);
    };
    const sock = dgram.createSocket('udp4');
    const timer = setTimeout(() => finish(null), 260);
    sock.on('error', () => { clearTimeout(timer); finish(null); });
    sock.on('message', (msg, rinfo) => {
      try {
        const parsed = JSON.parse(msg.toString('utf8'));
        if (parsed?.magic === 'OCE_TW_HERE_V1') {
          clearTimeout(timer);
          finish({ ip: rinfo.address, port: parsed.port || port });
        }
      } catch {}
    });
    sock.bind(0, '0.0.0.0', () => {
      try {
        sock.setBroadcast(true);
        const pkt = Buffer.from(JSON.stringify({ magic: 'OCE_TW_DISCOVER_V1', pin: cleanPin }));
        sock.send(pkt, udpPort, '255.255.255.255');
        for (const net of listLocalLanIpv4Subnets()) {
          if (net.prefix24) sock.send(pkt, udpPort, `${net.prefix24}.255`);
        }
      } catch {
        clearTimeout(timer);
        finish(null);
      }
    });
  });

  if (udpCandidate) {
    const verified = await probeHttp(udpCandidate.ip, udpCandidate.port, 800);
    if (verified) return verified;
  }

  // 2. Parallel `/24` TCP/HTTP sweep across active Wi-Fi interfaces
  const prefixes = [...new Set(listLocalLanIpv4Subnets().map((n) => n.prefix24).filter(Boolean))];
  for (const prefix of prefixes) {
    const ips = [];
    for (let i = 1; i <= 254; i += 1) ips.push(`${prefix}.${i}`);
    const BATCH = 42;
    for (let offset = 0; offset < ips.length; offset += BATCH) {
      const slice = ips.slice(offset, offset + BATCH);
      const hits = await Promise.all(slice.map((ip) => probeHttp(ip, port, 420)));
      const found = hits.find(Boolean);
      if (found) return found;
    }
  }

  throw new Error(
    `未在当前局域网找到 PIN 码为 ${cleanPin} 的酒馆实例。${CLOUD_ST_BOUNDARY_NOTE}`,
  );
}

/**
 * Connects to an OCE Server-Plugin by PIN and pulls diagnostic bundle, screenshot, and/or A/B comparison.
 */
export async function connectAndCollectByPin({
  pin,
  hostHint = '',
  port = DEFAULT_PLUGIN_PORT,
  outDir = path.resolve(process.cwd(), 'oce-debug-out'),
  wantScreenshot = false,
  wantAbCompare = false,
  abPhaseDurationMs = 1500,
} = {}) {
  fs.mkdirSync(outDir, { recursive: true });
  const target = await discoverOceServerPluginByPin({ pin, hostHint, port });
  const qPin = `pin=${encodeURIComponent(pin)}`;

  const bundleRes = await fetch(`${target.baseUrl}/api/bundle?${qPin}`);
  const bundle = await bundleRes.json();
  const bundlePath = path.join(outDir, 'latest-bundle.json');
  fs.writeFileSync(bundlePath, JSON.stringify(bundle, null, 2), 'utf8');

  const savedFiles = [bundlePath];

  const triggerAndWaitArtifact = async (command, expectedKind, args = {}, timeoutMs = 18000) => {
    const beforeRes = await fetch(`${target.baseUrl}/api/artifacts?kind=${expectedKind}&${qPin}`);
    const beforeData = await beforeRes.json();
    const prevIds = new Set((beforeData.artifacts || []).map((a) => a.id));

    await fetch(`${target.baseUrl}/api/command?${qPin}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ command, args }),
    });

    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      await new Promise((r) => setTimeout(r, 350));
      const pollRes = await fetch(`${target.baseUrl}/api/artifacts?kind=${expectedKind}&${qPin}`);
      const pollData = await pollRes.json();
      const fresh = (pollData.artifacts || []).find((a) => !prevIds.has(a.id));
      if (fresh) {
        const files = writeArtifactFilesToDisk(outDir, expectedKind, fresh.payload);
        savedFiles.push(...files);
        return fresh.payload;
      }
    }
    throw new Error(`等待实机回传 ${expectedKind} 超时（请确认手机端酒馆页面处于前台激活状态）`);
  };

  let screenshotPayload = null;
  let abReportPayload = null;

  if (wantScreenshot) {
    screenshotPayload = await triggerAndWaitArtifact('capture_screenshot', 'screenshot');
  }
  if (wantAbCompare) {
    abReportPayload = await triggerAndWaitArtifact('run_ab_compare', 'ab-report', { phaseDurationMs: abPhaseDurationMs }, 25000);
  }

  return {
    ok: true,
    scopeNotice: CLOUD_ST_BOUNDARY_NOTE,
    connectedTo: target.baseUrl,
    outDir,
    savedFiles,
    bottleneckHints: bundle.bottleneckHints || [],
    perfMetrics: bundle.perfMetrics || {},
    hasScreenshot: Boolean(screenshotPayload),
    abDeltas: abReportPayload?.deltas || null,
  };
}

function parseCliArgs(argv) {
  const args = { _: [] };
  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i];
    if (token.startsWith('--')) {
      const key = token.slice(2);
      const next = argv[i + 1];
      if (!next || next.startsWith('--')) {
        args[key] = true;
      } else {
        args[key] = next;
        i += 1;
      }
    } else {
      args._.push(token);
    }
  }
  return args;
}

function printHelp() {
  console.log(`
TavernWeave × ST-Overclocking Engine (OCE) 同网 6 位 PIN 码联调脚本
${CLOUD_ST_BOUNDARY_NOTE}

用法:
  1) 启动电脑接收台 (推荐: 手机 SillyDroid 免装后端插件, 输 6 位 PIN 码直连):
     node oce-lan-bridge.mjs serve [--pin 482915] [--port 18920] [--out-dir ./oce-debug-out] [--auto-screenshot] [--auto-ab] [--exit-after-ab]

  2) 向正在运行的本机接收台下发实机指令:
     node oce-lan-bridge.mjs trigger --action <screenshot|ab-compare|toggle|status> [--out-dir ./oce-debug-out]

  3) 电脑主动按 6 位 PIN 码连接已装后端 server-plugin 的同网酒馆:
     node oce-lan-bridge.mjs connect --pin <6位数字> [--host <可选IP>] [--screenshot] [--ab-compare] [--out-dir ./oce-debug-out]
`);
}

async function runCli() {
  const args = parseCliArgs(process.argv.slice(2));
  const sub = args._[0] || 'help';

  if (args.help || sub === 'help') {
    printHelp();
    return;
  }

  const outDir = path.resolve(String(args['out-dir'] || path.join(process.cwd(), 'oce-debug-out')));

  if (sub === 'serve') {
    const hub = await startTwOceReceiverHub({
      pin: args.pin ? String(args.pin) : generateSixDigitPin(),
      port: args.port ? Number(args.port) : DEFAULT_HUB_PORT,
      outDir,
      autoScreenshot: Boolean(args['auto-screenshot']),
      autoAb: Boolean(args['auto-ab']),
      abPhaseDurationMs: args['phase-ms'] ? Number(args['phase-ms']) : 1500,
      onArtifactSaved: async (record) => {
        if (args['exit-after-ab'] && record.kind === 'ab-report') {
          await hub.close();
          process.exit(0);
        }
      },
    });
    return;
  }

  if (sub === 'trigger') {
    const sessionFile = path.join(outDir, 'active-hub-session.json');
    if (!fs.existsSync(sessionFile)) {
      throw new Error(`未找到运行中的接收台会话文件: ${sessionFile}（请先运行 serve）`);
    }
    const sess = JSON.parse(fs.readFileSync(sessionFile, 'utf8'));
    const pin = String(args.pin || sess.pin);
    const port = Number(args.port || sess.port || DEFAULT_HUB_PORT);
    const action = String(args.action || 'status');

    if (action === 'status') {
      const res = await fetch(`http://127.0.0.1:${port}/oce-hub/status?pin=${encodeURIComponent(pin)}`);
      console.log(JSON.stringify(await res.json(), null, 2));
      return;
    }

    const cmdMap = {
      screenshot: 'capture_screenshot',
      'ab-compare': 'run_ab_compare',
      toggle: 'toggle_stage_mode',
      dom: 'capture_dom_stats',
    };
    const command = cmdMap[action] || action;
    const res = await fetch(`http://127.0.0.1:${port}/oce-hub/command?pin=${encodeURIComponent(pin)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ command }),
    });
    console.log(JSON.stringify(await res.json(), null, 2));
    return;
  }

  if (sub === 'connect') {
    console.log(CLOUD_ST_BOUNDARY_NOTE);
    const receipt = await connectAndCollectByPin({
      pin: String(args.pin || ''),
      hostHint: args.host ? String(args.host) : '',
      port: args.port ? Number(args.port) : DEFAULT_PLUGIN_PORT,
      outDir,
      wantScreenshot: Boolean(args.screenshot),
      wantAbCompare: Boolean(args['ab-compare']),
      abPhaseDurationMs: args['phase-ms'] ? Number(args['phase-ms']) : 1500,
    });
    console.log(JSON.stringify(receipt, null, 2));
    return;
  }

  printHelp();
}

const isMain = process.argv[1] && path.resolve(process.argv[1]).endsWith('oce-lan-bridge.mjs');
if (isMain) {
  runCli().catch((err) => {
    console.error(`❌ [oce-lan-bridge] ${err.message}`);
    process.exitCode = 1;
  });
}
