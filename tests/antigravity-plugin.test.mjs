import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync, spawnSync } from "node:child_process";
import { build, diagnoseEnvironment, inspectSource } from "../scripts/build-antigravity-plugin.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const readJson = name => JSON.parse(fs.readFileSync(path.join(root, name), "utf8"));

function temporary(t) {
  const parent = path.resolve(process.env.TW_TEST_ROOT || os.tmpdir());
  fs.mkdirSync(parent, { recursive: true });
  const directory = fs.mkdtempSync(path.join(parent, "tw-agy-package-"));
  t.after(() => {
    assert.equal(path.dirname(directory), parent);
    assert.ok(path.basename(directory).startsWith("tw-agy-package-"));
    fs.rmSync(directory, { recursive: true, force: true });
  });
  return directory;
}

function files(directory, relative = "") {
  return fs.readdirSync(path.join(directory, relative), { withFileTypes: true }).flatMap(entry => {
    if (entry.name === "__pycache__" || entry.name.endsWith(".pyc")) return [];
    const name = path.join(relative, entry.name);
    return entry.isDirectory() ? files(directory, name) : [name];
  }).sort();
}

test("AGY package builds clean zh-CN and en standalone bundles with root plugin.json, logo, and surface-safe agent", t => {
  const base = temporary(t);
  const install = readJson("tavernweave-install-manifest.json");

  for (const language of ["zh-CN", "en"]) {
    const output = path.join(base, `plugin-${language}`);
    const receipt = build(output, root, { language });
    assert.equal(receipt.language, language);
    assert.equal(receipt.manifest, "plugin.json");
    assert.equal(receipt.logo, "assets/logo.svg");
    assert.deepEqual(receipt.skills, install.skills);
    assert.equal(receipt.hostLoading, "not-verified");

    const builtSkillFiles = files(path.join(output, "skills"));
    assert.equal(builtSkillFiles.some(f => f.replace(/\\/gu, "/").endsWith("/agents/openai.yaml")), false);
    const localizedSnapshotGenerated = new Set([
      "consult-tavernweave-library/references/library-manifest.json",
      "consult-tavernweave-library/assets/picker/manifest-data.js",
    ]);
    for (const rel of builtSkillFiles) {
      const relPosix = rel.replace(/\\/gu, "/");
      if (language === "en" && localizedSnapshotGenerated.has(relPosix)) continue;
      const overlayPath = path.join(root, "locales", language, "skills", rel);
      const sourcePath = fs.existsSync(overlayPath) ? overlayPath : path.join(root, "skills", rel);
      assert.deepEqual(fs.readFileSync(path.join(output, "skills", rel)), fs.readFileSync(sourcePath), `${language}:${rel}`);
    }

    const validateOut = execFileSync(process.execPath, [
      path.join(output, "skills", "consult-tavernweave-library", "scripts", "validate-library.mjs"),
    ], { encoding: "utf8" });
    assert.match(validateOut, /^Library valid:/u, `${language} built AGY bundle failed validate-library.mjs`);
    if (language === "en") {
      const libManifest = JSON.parse(fs.readFileSync(
        path.join(output, "skills", "consult-tavernweave-library", "references", "library-manifest.json"),
        "utf8",
      ));
      const a0 = libManifest.documents.find(doc => doc.id === "ST-A0");
      assert.equal(a0.language, "en");
      assert.ok(a0.translatedFromHash && a0.translatedFromHash !== a0.targetHash);
    }

    const manifest = JSON.parse(fs.readFileSync(path.join(output, "plugin.json"), "utf8"));
    assert.equal(manifest.version, install.version);
    assert.equal(manifest.name, install.package);
    assert.equal(manifest.logo, "assets/logo.svg");
    assert.ok(fs.existsSync(path.join(output, "assets", "logo.svg")));
    assert.deepEqual(fs.readdirSync(path.join(output, "agents")), ["tavernweave.md"]);
    assert.deepEqual(fs.readdirSync(path.join(output, "rules")), ["AGENTS.md"]);
    for (const excluded of ["hooks", "hooks.json", ".antigravity-plugin", ".claude-plugin", ".codex-plugin", "host-adapters/dsh"]) {
      assert.equal(fs.existsSync(path.join(output, excluded)), false, excluded);
    }

    const rule = fs.readFileSync(path.join(output, "rules", "AGENTS.md"), "utf8");
    const expectedFrontDoor = fs.readFileSync(path.join(root, "locales", language, install.hostFrontDoor.managedBlock), "utf8").replace(/\r\n?/gu, "\n").trimEnd();
    assert.ok(rule.includes(expectedFrontDoor));
    assert.ok(rule.includes("customization://tavernweave-agent-skills"));
    assert.ok(Buffer.byteLength(rule) <= 24000);
    assert.doesNotMatch(rule, /tavernweave-guidance-preference:begin|tavernweave-rewrite-policy:begin/u);

    const agent = fs.readFileSync(path.join(output, "agents", "tavernweave.md"), "utf8");
    assert.match(agent, /\ninheritMcp: true\n/u);
    assert.match(agent, /\ntools:\n/u);
    for (const requiredTool of [
      "read_file", "write_file", "edit_file", "run_command", "manage_task", "search_web",
      "ask_question", "invoke_subagent", "define_subagent", "manage_subagents", "send_message",
      "call_mcp_tool", "list_resources", "read_resource",
    ]) {
      assert.match(agent, new RegExp(`\\n  - ${requiredTool}\\n`, "u"), `missing AGY 2.x tool ${requiredTool} (${language})`);
    }
    assert.doesNotMatch(agent, /\n  - (view_file|write_to_file|replace_file_content|multi_replace_file_content|list_dir|find_by_name|grep_search|Read|Bash|Skill|AskUserQuestion)\n/u);
  }

  const host = readJson("host-adapters/host-map.json").hosts.antigravity;
  assert.equal(host.pluginPackage, install.package);
  assert.equal(host.frontDoorMechanism, "plugin-always-on-rule");

  // Installed copies resolve default Antigravity client targets even when --target is omitted.
  const zhOut = path.join(base, "plugin-zh-CN");
  const scopeRoot = path.join(base, "client");
  const preference = JSON.parse(execFileSync(process.execPath, [
    path.join(zhOut, "skills/consult-tavernweave-library/scripts/manage-guidance-preference.mjs"),
    "--host", "antigravity", "--scope-root", scopeRoot,
  ], { encoding: "utf8" }));
  assert.equal(preference.statusAfter, "unset");
  assert.equal(preference.target, path.join(scopeRoot, "AGENTS.md"));
  assert.equal(fs.existsSync(scopeRoot), false);

  const policy = JSON.parse(execFileSync(process.execPath, [
    path.join(zhOut, "skills/rewrite-natural-prose/scripts/manage-rewrite-policy.mjs"),
    "--host", "antigravity", "--scope", "client", "--scope-root", scopeRoot,
  ], { encoding: "utf8" }));
  assert.equal(policy.statusAfter, "missing-file");
  assert.equal(fs.existsSync(scopeRoot), false);

  // If local agy CLI is installed, verify strict validation has zero findings on BOTH zh-CN and en bundles.
  const agyCmd = process.platform === "win32" ? "agy.exe" : "agy";
  for (const language of ["zh-CN", "en"]) {
    const bundleDir = path.join(base, `plugin-${language}`);
    const agyProbe = spawnSync(agyCmd, ["plugin", "validate", bundleDir, "--strict", "--json"], { encoding: "utf8" });
    if (agyProbe.error?.code === "ENOENT") break;
    assert.equal(agyProbe.error, undefined, `agy CLI error (${language}): ${agyProbe.error?.message}`);
    assert.equal(agyProbe.status, 0, `agy plugin validate --strict failed (${language}):\n${agyProbe.stdout}\n${agyProbe.stderr}`);
    const trimmed = agyProbe.stdout.trim();
    if (trimmed.startsWith("{")) {
      const report = JSON.parse(trimmed);
      assert.equal(report.components.skills, 23);
      assert.equal(report.components.agents, 1);
      assert.equal(report.components.rules, 1);
      assert.deepEqual(report.findings, [], `agy plugin validate reported findings (${language})`);
    } else {
      assert.match(trimmed, /\[ok\]/iu, `unexpected agy plugin validate text output (${language}): ${trimmed}`);
      assert.doesNotMatch(trimmed, /\[(error|warn)\]/iu, `agy plugin validate reported error/warn (${language}): ${trimmed}`);
    }
  }
});

test("diagnoseEnvironment detects side-by-side ~/.agents/skills shadowing non-destructively", t => {
  const fakeHome = temporary(t);
  const clean = diagnoseEnvironment(fakeHome, root);
  assert.equal(clean.pluginInstalled, false);
  assert.equal(clean.shadowingRisk, false);

  const pluginDir = path.join(fakeHome, ".gemini", "config", "plugins", "tavernweave-agent-skills");
  const homeSkill = path.join(fakeHome, ".agents", "skills", "tavern-card-builder");
  fs.mkdirSync(pluginDir, { recursive: true });
  fs.writeFileSync(path.join(pluginDir, "plugin.json"), '{"name":"tavernweave-agent-skills"}\n');
  fs.mkdirSync(homeSkill, { recursive: true });
  fs.writeFileSync(path.join(homeSkill, "SKILL.md"), "---\nname: tavern-card-builder\ndescription: x\n---\n");

  const diag = diagnoseEnvironment(fakeHome, root);
  assert.equal(diag.pluginInstalled, true);
  assert.equal(diag.pluginManifest, "plugin.json");
  assert.equal(diag.shadowingRisk, true);
  assert.deepEqual(diag.duplicateHomeAgentSkills, ["tavern-card-builder"]);
});

test("building never replaces an existing package or follows linked output", t => {
  const base = temporary(t);
  const existing = path.join(base, "existing");
  fs.mkdirSync(existing);
  fs.writeFileSync(path.join(existing, "mine"), "keep");
  assert.throws(() => build(existing), /already exists/u);
  assert.equal(fs.readFileSync(path.join(existing, "mine"), "utf8"), "keep");
  const linked = path.join(base, "linked");
  fs.symlinkSync(existing, linked, process.platform === "win32" ? "junction" : "dir");
  assert.throws(() => build(path.join(linked, "new")), /linked output/u);
  assert.throws(() => build(path.join(root, "skills", "not-an-output")), /outside the source/u);
  assert.equal(inspectSource().install.antigravityPlugin.status, "plugin-bundle");
});

test("AGY CLI rejects combining --check and --diagnose-env", () => {
  const probe = spawnSync(process.execPath, [
    path.join(root, "scripts", "build-antigravity-plugin.mjs"),
    "--check", "--diagnose-env",
  ], { encoding: "utf8" });
  assert.notEqual(probe.status, 0);
  assert.match(probe.stderr, /Cannot combine --check with --diagnose-env/u);
});
