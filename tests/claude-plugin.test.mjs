import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { buildContext, extractFrontDoor, instructionCandidates } from "../hooks/session-start-front-door.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const read = (relative) => fs.readFileSync(path.join(root, relative), "utf8").replace(/\r\n?/g, "\n");
const manifest = JSON.parse(read("tavernweave-install-manifest.json"));
const hostMap = JSON.parse(read("host-adapters/host-map.json"));
const hooks = JSON.parse(read("hooks/hooks.json"));
const agent = read("agents/tavernweave.md");
const template = extractFrontDoor(read("host-adapters/tavernweave-front-door.md"));
const hookScript = path.join(root, "hooks", "session-start-front-door.mjs");

function sandbox(t) {
  const base = fs.mkdtempSync(path.join(process.env.TW_TEST_ROOT ?? os.tmpdir(), "tw-claude-hook-"));
  t.after(() => fs.rmSync(base, { recursive: true, force: true }));
  const configDir = path.join(base, "config");
  const project = path.join(base, "project", "nested");
  fs.mkdirSync(configDir, { recursive: true });
  fs.mkdirSync(project, { recursive: true });
  return { base, configDir, project };
}

function managedBlock(version, body = template.body, language) {
  const marker = language ? `<!-- tw-install-language:${language} -->\n` : "";
  return `<!-- tavernweave-host-front-door:begin version=${version} -->\n${marker}${body.trimEnd()}\n<!-- tavernweave-host-front-door:end -->\n`;
}

test("manifest, host map, hooks and agent agree on the Claude Code plugin components", () => {
  const plugin = manifest.claudePlugin;
  assert.ok(plugin, "installation manifest must declare claudePlugin");
  assert.equal(plugin.hooks, "hooks/hooks.json");
  assert.equal(plugin.frontDoorHook, "hooks/session-start-front-door.mjs");
  assert.equal(plugin.presetAgent, "agents/tavernweave.md");
  assert.equal(plugin.presetAgentId, `${manifest.package}:tavernweave`);
  assert.equal(plugin.frontDoorDedup, "instruction-file-block-wins");
  assert.notEqual(plugin.hostLoading, "verified", "file checks must not claim Claude Code host loading");
  assert.equal(hostMap.hosts.claude.support, "formal", "the CLAUDE.md adapter stays available");
  assert.equal(hostMap.hosts.claude.pluginFrontDoorMechanism, "plugin-session-start-hook");
  assert.equal(hostMap.hosts.claude.pluginFrontDoorDedup, plugin.frontDoorDedup);
  assert.equal(hostMap.hosts.claude.presetAgent, plugin.presetAgentId);
  assert.equal(template.version, manifest.version);

  const commands = hooks.hooks.SessionStart.flatMap((group) => group.hooks.map((hook) => hook.command));
  assert.deepEqual(commands, ['node "${CLAUDE_PLUGIN_ROOT}/hooks/session-start-front-door.mjs"']);
  assert.deepEqual(hooks.modules, ["./soul-switch.tsx"], "the Soul switch is the only function-hooks module");
  assert.equal(plugin.soulSwitch, "hooks/soul-switch.tsx");
  for (const relative of [plugin.soulSwitch, plugin.soulSwitchTypes, "hooks/soul-switch-data.ts"]) {
    assert.ok(fs.existsSync(path.join(root, relative)), `${relative} must exist`);
  }
  const claudeManifest = JSON.parse(read(".claude-plugin/plugin.json"));
  assert.equal(claudeManifest.types, `./${plugin.soulSwitchTypes}`);

  assert.match(agent, /^---\nname: tavernweave\n/u);
  assert.match(agent, /\ntools: [^\n]*\bSkill\b/u);
  assert.doesNotMatch(agent, /\ntools: [^\n]*\b(WebFetch|WebSearch|Agent)\b/u, "preset keeps the DSH lean tool set");
  assert.match(agent, /tavernweave-agent-skills:consult-tavernweave-library/u);
});

test("hook injects the Front Door when no loaded CLAUDE.md carries the block", (t) => {
  const { configDir, project } = sandbox(t);
  const context = buildContext({ pluginRoot: root, cwd: project, configDir });
  assert.ok(context.includes(template.body.trim()));
  assert.match(context, new RegExp(`Host Front Door ${template.version.replace(/\./g, "\\.")}`, "u"));
  assert.doesNotMatch(context, /tavernweave-host-front-door:begin/u, "injected text must not look like a file block");
});

test("a current CLAUDE.md block wins and silences the hook", (t) => {
  const { configDir, project } = sandbox(t);
  fs.writeFileSync(path.join(configDir, "CLAUDE.md"), `# mine\n\n${managedBlock(template.version)}`);
  assert.equal(buildContext({ pluginRoot: root, cwd: project, configDir }), null);
});

test("project-level CLAUDE.md files in ancestors are honoured", (t) => {
  const { configDir, project } = sandbox(t);
  const ancestor = path.dirname(project);
  fs.mkdirSync(path.join(ancestor, ".claude"));
  fs.writeFileSync(path.join(ancestor, ".claude", "CLAUDE.md"), managedBlock(template.version));
  assert.ok(instructionCandidates({ cwd: project, configDir }).includes(path.join(ancestor, ".claude", "CLAUDE.md")));
  assert.equal(buildContext({ pluginRoot: root, cwd: project, configDir }), null);
});

test("ZCode checks only its global and workspace-root AGENTS.md files", (t) => {
  const { configDir, project } = sandbox(t);
  const workspaceRoot = path.dirname(project);
  assert.deepEqual(instructionCandidates({ cwd: project, workspaceRoot, configDir, host: "zcode" }), [
    path.join(configDir, "AGENTS.md"),
    path.join(workspaceRoot, "AGENTS.md"),
  ]);

  fs.writeFileSync(path.join(configDir, "CLAUDE.md"), managedBlock(template.version));
  fs.writeFileSync(path.join(project, "AGENTS.md"), managedBlock(template.version));
  const context = buildContext({ pluginRoot: root, cwd: project, workspaceRoot, configDir, host: "zcode" });
  assert.ok(context.includes(template.body.trim()), "Claude and nested files do not prove ZCode loaded the block");
  assert.match(context, /AGENTS\.md/u);
  assert.doesNotMatch(context, /CLAUDE\.md/u);

  fs.writeFileSync(path.join(configDir, "AGENTS.md"), managedBlock(template.version));
  assert.equal(buildContext({ pluginRoot: root, cwd: project, workspaceRoot, configDir, host: "zcode" }), null);
  fs.rmSync(path.join(configDir, "AGENTS.md"));
  fs.writeFileSync(path.join(workspaceRoot, "AGENTS.md"), managedBlock(template.version));
  assert.equal(buildContext({ pluginRoot: root, cwd: project, workspaceRoot, configDir, host: "zcode" }), null);
});

test("ZCode keeps a drifting AGENTS.md block and reports without Claude-specific repair steps", (t) => {
  const { configDir, project } = sandbox(t);
  const old = managedBlock("0.0.1");
  const file = path.join(configDir, "AGENTS.md");
  fs.writeFileSync(file, old);
  const context = buildContext({ pluginRoot: root, cwd: project, configDir, host: "zcode" });
  assert.ok(context.includes(file));
  assert.match(context, /0\.0\.1/u);
  assert.doesNotMatch(context, /-AgentHost Claude|CLAUDE\.md/u);
  assert.ok(!context.includes(template.body.trim()));
  assert.equal(fs.readFileSync(file, "utf8"), old);
});

test("same-version drift yields a notice without changing or doubling the managed block", (t) => {
  const { configDir, project } = sandbox(t);
  const file = path.join(configDir, "CLAUDE.md");
  const previous = managedBlock(template.version, "Existing instructions");
  fs.writeFileSync(file, previous);
  const notice = buildContext({ pluginRoot: root, cwd: project, configDir });
  assert.match(notice, /正文与模板不同/u);
  assert.ok(!notice.includes(template.body.trim()));
  assert.equal(fs.readFileSync(file, "utf8"), previous);
});

test("localized marked blocks compare the matching template and ignore file envelope/CRLF", (t) => {
  const { base, configDir, project } = sandbox(t);
  const file = path.join(configDir, "CLAUDE.md");
  const localRoot = path.join(base, "plugin");
  fs.mkdirSync(path.join(localRoot, "host-adapters"), { recursive: true });
  fs.writeFileSync(path.join(localRoot, "host-adapters", "tavernweave-front-door.md"), managedBlock(template.version));
  const invoke = () => buildContext({ pluginRoot: localRoot, cwd: project, configDir });
  const localized = managedBlock(template.version, "Localized instructions", "en");
  const userFile = `\uFEFF# mine\n${localized}\nUser notes`;
  fs.writeFileSync(file, userFile.replaceAll("\n", "\r\n"));
  assert.match(invoke(), /无法核对本地化正文/u);
  const folder = path.join(localRoot, "locales", "en", "host-adapters");
  fs.mkdirSync(folder, { recursive: true });
  fs.writeFileSync(path.join(folder, "tavernweave-front-door.md"), managedBlock(template.version, "Localized instructions"));
  assert.equal(invoke(), null);
  fs.writeFileSync(file, managedBlock(template.version, "Previous translation", "en"));
  assert.match(invoke(), /正文与模板不同/u);
});

test("an incomplete block is retained with a diagnostic instead of a second injection", (t) => {
  const { configDir, project } = sandbox(t);
  fs.writeFileSync(path.join(configDir, "CLAUDE.md"), managedBlock(template.version).split("<!-- tavernweave-host-front-door:end -->")[0]);
  const notice = buildContext({ pluginRoot: root, cwd: project, configDir });
  assert.match(notice, /不完整/u);
  assert.ok(!notice.includes(template.body.trim()));
});

test("an outdated CLAUDE.md block is kept and only a notice is injected", (t) => {
  const { configDir, project } = sandbox(t);
  const file = path.join(configDir, "CLAUDE.md");
  fs.writeFileSync(file, managedBlock("0.0.1"));
  const context = buildContext({ pluginRoot: root, cwd: project, configDir });
  assert.match(context, /0\.0\.1/u);
  assert.ok(context.includes(file));
  assert.ok(!context.includes(template.body.trim()), "must not inject a second Front Door");
});

test("TAVERNWEAVE_FRONT_DOOR=off disables injection", (t) => {
  const { configDir, project } = sandbox(t);
  assert.equal(buildContext({ pluginRoot: root, cwd: project, configDir, env: { TAVERNWEAVE_FRONT_DOOR: "off" } }), null);
});

test("hook process emits ASCII-safe SessionStart JSON from stdin input", (t) => {
  const { configDir, project } = sandbox(t);
  const output = execFileSync(process.execPath, [hookScript], {
    input: JSON.stringify({ hook_event_name: "SessionStart", source: "startup", cwd: project }),
    env: { ...process.env, CLAUDE_PLUGIN_ROOT: root, CLAUDE_CONFIG_DIR: configDir, TAVERNWEAVE_FRONT_DOOR: "" },
  }).toString("utf8");
  assert.match(output, /^[\x00-\x7f]*$/u);
  const payload = JSON.parse(output);
  assert.equal(payload.hookSpecificOutput.hookEventName, "SessionStart");
  assert.ok(payload.hookSpecificOutput.additionalContext.includes(template.body.trim()));

  fs.writeFileSync(path.join(configDir, "CLAUDE.md"), managedBlock(template.version));
  const silent = execFileSync(process.execPath, [hookScript], {
    input: JSON.stringify({ cwd: project }),
    env: { ...process.env, CLAUDE_PLUGIN_ROOT: root, CLAUDE_CONFIG_DIR: configDir },
  }).toString("utf8");
  assert.equal(silent, "");
});

test("ZCode SessionStart prefers ZCODE_PLUGIN_ROOT when both plugin roots exist", (t) => {
  const { base, configDir, project } = sandbox(t);
  const zcodeRoot = path.join(base, "zcode-plugin");
  const workspaceRoot = path.dirname(project);
  fs.mkdirSync(path.join(zcodeRoot, "host-adapters"), { recursive: true });
  fs.writeFileSync(path.join(zcodeRoot, "host-adapters", "tavernweave-front-door.md"), managedBlock(template.version, "ZCode root selected"));
  fs.writeFileSync(path.join(configDir, "CLAUDE.md"), managedBlock(template.version));

  const env = {
      ...process.env,
      HOME: base,
      USERPROFILE: base,
      ZCODE_PLUGIN_ROOT: zcodeRoot,
      CLAUDE_PLUGIN_ROOT: root,
      CLAUDE_CONFIG_DIR: configDir,
      ZCODE_PROJECT_DIR: workspaceRoot,
      TAVERNWEAVE_FRONT_DOOR: "",
  };
  const invoke = () => execFileSync(process.execPath, [hookScript], {
    input: JSON.stringify({ hook_event_name: "SessionStart", source: "startup", cwd: project }),
    env,
  }).toString("utf8");
  const output = invoke();
  const payload = JSON.parse(output);
  assert.equal(payload.hookSpecificOutput.hookEventName, "SessionStart");
  assert.match(payload.hookSpecificOutput.additionalContext, /ZCode root selected/u);
  assert.doesNotMatch(payload.hookSpecificOutput.additionalContext, /CLAUDE\.md/u);

  const zcodeConfig = path.join(base, ".zcode");
  fs.mkdirSync(zcodeConfig);
  fs.writeFileSync(path.join(zcodeConfig, "AGENTS.md"), managedBlock(template.version, "ZCode root selected"));
  assert.equal(invoke(), "", "ZCode global AGENTS.md wins in the process entry point");
  fs.rmSync(path.join(zcodeConfig, "AGENTS.md"));
  fs.writeFileSync(path.join(workspaceRoot, "AGENTS.md"), managedBlock(template.version, "ZCode root selected"));
  assert.equal(invoke(), "", "ZCode workspace root AGENTS.md wins even when cwd is nested");
});

test("Soul switch phrases are Host Front Door commands and state is keyed by the plugin name", () => {
  const data = read("hooks/soul-switch-data.ts");
  const commands = [...data.matchAll(/command: '([^']+)'/gu)].map((match) => match[1]);
  assert.equal(commands.length, 5);
  const frontDoor = read("host-adapters/tavernweave-front-door.md");
  for (const command of commands) assert.ok(frontDoor.includes(command), `Front Door must define ${command}`);
  const module = read("hooks/soul-switch.tsx");
  const keys = [...module.matchAll(/atom\(\{ plugin: '([^']+)'/gu)].map((match) => match[1]);
  assert.ok(keys.length > 0 && keys.every((key) => key === manifest.package), "state refs must use the plugin name");
  assert.ok(read("hooks/soul-switch-types.d.ts").includes(`'${manifest.package}': {`), "the state contract must be keyed by the plugin name");
  assert.doesNotMatch(module, /prompt\.submit\(/u, "the switch fills the prompt and never sends on the person's behalf");
  assert.match(module, /on\('prompt\.submit',[\s\S]*?\}\)\.catch\(\(\$, e, next\) => next\(e\)\)/u,
    "a failed optional Soul state update must pass the prompt through");
});
