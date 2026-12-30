import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { apply, inject, name as pluginName } from "../host-adapters/dsh/plugin/index.js";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const read = (relative) => fs.readFileSync(path.join(root, relative), "utf8").replace(/\r\n?/g, "\n");
const manifest = JSON.parse(read("tavernweave-install-manifest.json"));
const contract = JSON.parse(read("host-adapters/dsh/dsh-plugin-contract.json"));
const hostMap = JSON.parse(read("host-adapters/host-map.json"));
const packageTemplate = JSON.parse(read("host-adapters/dsh/plugin/package.template.json"));
const sourcePackage = JSON.parse(read("host-adapters/dsh/plugin/package.json"));
const patch = read("host-adapters/dsh/plugin/cordis.patch.yml");
const frontDoor = read("host-adapters/tavernweave-front-door.md");
const client = read("host-adapters/dsh/plugin/client.js");

function frontDoorVersion() {
  const marker = frontDoor.split("\n").find((line) => line.startsWith("<!-- tavernweave-host-front-door:begin"));
  const match = /version=([^\s]+)/.exec(marker ?? "");
  assert.ok(match, "host front door marker version must exist");
  return match[1];
}

test("manifest, host map and contract agree on the DSH plugin bundle", () => {
  assert.equal(sourcePackage.version, manifest.version, "committed DSH package.json must match the install manifest");
  assert.equal(contract.adapterVersion, manifest.version);
  assert.equal(hostMap.adapterVersion, manifest.version);
  assert.equal(frontDoorVersion(), manifest.version);
  assert.equal(manifest.hostFrontDoor.version, manifest.version);
  assert.equal(contract.package.name, packageTemplate.name);
  assert.equal(contract.package.version, manifest.version);
  assert.match(contract.package.name, /liarmttt/u);
  assert.equal(contract.package.presetId, "tavernweave");
  assert.equal(contract.status, "preview-plugin-bundle");
  assert.equal(contract.supportLevel, contract.status);
  assert.equal(contract.runtimeAccepted, false, "partial Web verification does not complete all runtime gates");
  assert.equal(contract.evidence.acceptedPackageVersion, "2.1.0", "preserve historical runtime evidence");
  assert.equal(contract.composition.skills, 24);
  assert.equal(manifest.skillCount, 24);
  assert.ok(manifest.skills.includes("tw-25d-map-builder"));
  assert.equal(manifest.hostFrontDoor.dshSupport, contract.status);
  assert.equal(hostMap.hosts.dsh.support, contract.status);
  assert.equal(hostMap.hosts.dsh.instructionFileName, null);
  assert.equal(hostMap.hosts.dsh.pluginPackage, contract.package.name);
  assert.equal(hostMap.hosts.dsh.presetId, contract.package.presetId);
  assert.ok(manifest.dshPlugin, "installation manifest must declare dshPlugin");
  assert.equal(manifest.dshPlugin.package, contract.package.name);
  assert.equal(manifest.dshPlugin.status, contract.status);
  assert.equal(manifest.dshPlugin.contract, "host-adapters/dsh/dsh-plugin-contract.json");
  assert.equal(manifest.dshPreview, undefined, "legacy dshPreview must be removed");
  assert.equal(contract.upstream.auditedRuntimeVersion, "0.4.0-rc.2");
  // DSH includes prereleases in comparisons. <0.5.0 alone would also admit 0.5.0-alpha.
  assert.equal(packageTemplate.engines.dsh, ">=0.2.1-rc.2 <0.5.0-0");
  assert.equal(sourcePackage.engines.dsh, packageTemplate.engines.dsh);
  assert.ok(contract.forbiddenClaimsBeforeRuntimeAcceptance.includes("front-door-file-equals-host-loading"));
});

test("bundle patch declares the selectable TavernWeave preset and plugin row", () => {
  assert.match(patch, /id: preset-tavernweave/u);
  assert.match(patch, /name: '@deepseek-ai\/dsh-agent-preset'/u);
  assert.match(patch, /id: tavernweave\n/u);
  assert.match(patch, /name: 'liarmttt-tavernweave-dsh'/u);
  assert.match(patch, /id: tool-skill/u);
  assert.match(patch, /catalogDescriptionMaxLength: 1200/u);
  assert.match(patch, /id: tool-present/u);
  const presetSummary = /^\s*description: (.+)$/mu.exec(patch)?.[1] ?? "";
  assert.match(presetSummary, /24 个角色卡与地图工程 Skill/u, "preset summary must name the 24 skills");
  assert.match(presetSummary, /Host Front Door/u, "preset summary must name the Host Front Door");
  assert.match(presetSummary, /精简工具组合/u, "preset summary must describe the trimmed tool set");
  assert.doesNotMatch(patch, /tool-result-pruner/u, "compaction must not prune TavernWeave skill bodies");
  assert.match(packageTemplate.dsh.bundle.patch, /cordis\.patch\.yml/u);
  assert.ok(packageTemplate.files.some((entry) => entry.startsWith("skills")));
});

test("client wheel names and describes the new map skill", () => {
  const wheelList = /const TW_SKILLS = new Set\(\[([\s\S]*?)\]\);/u.exec(client)?.[1] ?? "";
  const wheelNames = [...wheelList.matchAll(/'([a-z0-9-]+)'/gu)].map((match) => match[1]);
  assert.equal(wheelNames.length, 24);
  assert.deepEqual(wheelNames.sort(), [...manifest.skills].sort());
  assert.match(client, /'tw-25d-map-builder':\s*\{/u);
  assert.match(client, /🗺️ 地图构建/u);
  assert.match(client, /黑雾近远视野/u);
  assert.match(client, /注入 24 个 Skill/u);
  assert.equal(packageTemplate.exports["./icon"], "./icon.png");
  assert.ok(fs.existsSync(path.join(root, "host-adapters/dsh/plugin/icon.png")));
});

test("plugin registers the 24 skills and the host front door on a mock context", async () => {
  const sections = [];
  const logs = [];
  let provider;
  const ctx = {
    skills: {
      registerProvider(create) {
        provider = create({ signal: new AbortController().signal, invalidate() {} });
      },
    },
    inject(dependencies, callback) {
      assert.deepEqual(dependencies, ["systemPrompt"]);
      callback({
        effect(run) {
          return run();
        },
        systemPrompt: {
          section(section) {
            sections.push(section);
            return () => {};
          },
        },
      });
    },
    effect(run) {
      return run();
    },
    logger: { info: (message) => logs.push(message) },
  };
  apply(ctx);
  assert.equal(pluginName, "tavernweave-dsh");
  assert.deepEqual(inject, ["skills", "webServer"]);
  assert.ok(provider, "plugin must register a skill provider");

  const candidates = await provider.list();
  assert.equal(candidates.length, manifest.skillCount);
  assert.deepEqual(candidates.map((candidate) => candidate.name).sort(), [...manifest.skills].sort());
  for (const candidate of candidates) {
    assert.equal(candidate.provider, "tavernweave");
    assert.equal(candidate.source, "bundled");
    assert.equal(candidate.rank, 600);
    assert.equal(candidate.invocation.modelInvocable, true);
    assert.equal(candidate.invocation.userInvocable, true);
    assert.ok(candidate.description.length > 0);
    assert.equal(candidate.resourceBase.kind, "directory");
    assert.ok(fs.statSync(candidate.resourceBase.path).isDirectory());
    assert.ok(fs.existsSync(candidate.path));
  }

  const definition = await provider.get(candidates[0]);
  assert.equal(definition.name, candidates[0].name);
  assert.ok(definition.content.length > 0);

  assert.equal(sections.length, 1);
  assert.equal(sections[0].name, "tavernweave:host-front-door");
  assert.equal(sections[0].order, 100);
  assert.equal(sections[0].interpolate, false);
  assert.equal(typeof sections[0].text, "function", "front door text must resolve dynamically for hot switching");
  assert.ok(sections[0].text().includes("TavernWeave Host Front Door"));
  assert.ok(logs.some((line) => line.includes("registered")));
});

test("runtime switches toggle skills, front door, and /godhand routes in place", async () => {
  const state = { enabled: true, injectSkills: true, injectFrontDoor: true };
  const ref = (key) => ({ get: () => state[key] });
  const sections = [];
  const routes = [];
  const listeners = new Map();
  let invalidations = 0;
  let provider;

  const ctx = {
    skills: {
      registerProvider(create) {
        provider = create({
          signal: new AbortController().signal,
          invalidate() { invalidations += 1; },
        });
      },
    },
    inject(dependencies, callback) {
      assert.deepEqual(dependencies, ["systemPrompt"]);
      callback({
        effect(run) { return run(); },
        systemPrompt: {
          section(section) {
            sections.push(section);
            return () => {};
          },
        },
      });
    },
    on(event, listener) {
      listeners.set(event, listener);
    },
    effect(run) { return run(); },
    webServer: {
      register(route) {
        routes.push(route);
        return () => {};
      },
    },
    logger: { info() {} },
  };

  apply(ctx, {
    enabled: ref("enabled"),
    injectSkills: ref("injectSkills"),
    injectFrontDoor: ref("injectFrontDoor"),
  });

  const emitVolatile = () => listeners.get("loader/volatile-update")?.([["enabled"]]);
  const currentText = () => sections.at(-1).text();

  const initialSkills = await provider.list();
  assert.equal(initialSkills.length, manifest.skillCount);
  assert.ok(currentText().includes("TavernWeave Host Front Door"));
  assert.ok(routes.length > 0, "webServer routes must register for godhand-host");

  // Master switch off disables skills, front door, and /godhand/* with 503.
  state.enabled = false;
  emitVolatile();
  assert.equal(invalidations, 1);
  assert.deepEqual(await provider.list(), []);
  assert.equal(await provider.get(initialSkills[0]), undefined);
  assert.equal(currentText(), "");

  let responseBody = "";
  const headers = new Map();
  const mockRes = {
    statusCode: 0,
    setHeader(key, value) { headers.set(String(key).toLowerCase(), value); },
    end(payload) { responseBody = String(payload ?? ""); },
  };
  await routes[0].handler({ method: "GET", url: routes[0].path }, mockRes);
  assert.equal(mockRes.statusCode, 503);
  assert.equal(JSON.parse(responseBody).code, "tavernweave-disabled");

  // Master switch back on restores skills and front door.
  state.enabled = true;
  emitVolatile();
  assert.equal(invalidations, 2);
  assert.equal((await provider.list()).length, manifest.skillCount);
  assert.ok(currentText().includes("TavernWeave Host Front Door"));

  // injectSkills off hides only skills while front door stays active.
  state.injectSkills = false;
  emitVolatile();
  assert.equal(invalidations, 3);
  assert.deepEqual(await provider.list(), []);
  assert.ok(currentText().includes("TavernWeave Host Front Door"));

  // injectFrontDoor off hides only front door while skills restore.
  state.injectSkills = true;
  state.injectFrontDoor = false;
  emitVolatile();
  assert.equal(invalidations, 4);
  assert.equal((await provider.list()).length, manifest.skillCount);
  assert.equal(currentText(), "");

  // A host may update volatile references before forwarding its loader event.
  // The current provider and prompt callback must still observe the next value.
  state.injectFrontDoor = true;
  assert.ok(currentText().includes("TavernWeave Host Front Door"));
  assert.equal(invalidations, 4, "a prompt-only change must not invalidate skills");
  state.injectSkills = false;
  assert.deepEqual(await provider.list(), []);
  assert.equal(invalidations, 5);
  state.injectSkills = true;
  assert.equal((await provider.list()).length, manifest.skillCount);
  assert.equal(invalidations, 6);
});

test("packaged build validates and carries the skill bundle", () => {
  const script = path.join(root, "scripts/build-dsh-plugin.mjs");
  const args = [script, "--check"];
  if (process.env.TW_DSH_TEST_TEMP_ROOT) args.push("--temp-root", process.env.TW_DSH_TEST_TEMP_ROOT);
  const output = execFileSync(process.execPath, args, {
    cwd: root,
    encoding: "utf8",
    maxBuffer: 16 * 1024 * 1024,
  });
  const summary = JSON.parse(output.trim().split(/\r?\n/).at(-1));
  assert.equal(summary.status, "ok");
  assert.equal(summary.mode, "check");
  assert.equal(summary.package, contract.package.name);
  assert.equal(summary.version, manifest.version);
  assert.equal(summary.skills, manifest.skillCount);
  assert.ok(summary.longestDescription <= summary.maxDescription);
  assert.ok(summary.frontDoorBytes > 2000);
  assert.ok(summary.scannedFiles > 100);
  assert.equal(summary.enginesDsh, sourcePackage.engines.dsh);
});

test("legacy TW Lite DSH presets and preview test are removed", () => {
  const legacy = [
    "host-adapters/dsh/tw-lite-contract.json",
    "host-adapters/dsh/tw-lite-entry/agent.cordis.yml",
    "host-adapters/dsh/tw-lite-full/agent.cordis.yml",
    "tests/dsh-preview.test.mjs",
  ];
  for (const relative of legacy) assert.equal(fs.existsSync(path.join(root, relative)), false, `${relative} must be removed`);
});
