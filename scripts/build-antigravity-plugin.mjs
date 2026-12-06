#!/usr/bin/env node
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const LANGUAGES = Object.freeze(["zh-CN", "en"]);
const repository = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const read = (root, name) => fs.readFileSync(path.join(root, name), "utf8").replace(/^\uFEFF/u, "");
const requireValue = (condition, message) => { if (!condition) throw new Error(message); };

function isExcludedSkillFile(filePath, skillRoot) {
  const base = path.basename(filePath);
  if (base === "__pycache__" || filePath.endsWith(".pyc")) return true;
  const rel = path.relative(skillRoot, filePath).split(path.sep).join("/");
  return rel === "agents/openai.yaml";
}

export function inspectSource(root = repository, language = "zh-CN") {
  requireValue(LANGUAGES.includes(language), `Unsupported Antigravity plugin language: ${language}`);
  const install = JSON.parse(read(root, "tavernweave-install-manifest.json"));
  const adapter = install.antigravityPlugin;
  requireValue(adapter?.status === "plugin-bundle", "Antigravity adapter is not declared");
  const template = JSON.parse(read(root, adapter.packageManifest));
  requireValue(template.name === install.package, "Antigravity package identity mismatch");
  requireValue(/^\d+\.\d+\.\d+$/u.test(install.version), "Invalid package version");
  requireValue(adapter.logo && fs.existsSync(path.join(root, adapter.logo)), "Missing Antigravity logo asset");
  requireValue(adapter.i18n && fs.existsSync(path.join(root, adapter.i18n)), "Missing Antigravity i18n table");
  const i18nTable = JSON.parse(read(root, adapter.i18n));
  const localeMeta = i18nTable[language];
  requireValue(localeMeta && typeof localeMeta === "object", `Missing Antigravity i18n entry for ${language}`);
  requireValue(fs.existsSync(path.join(root, localeMeta.presetAgent)), `Missing Antigravity preset agent: ${localeMeta.presetAgent}`);

  const skills = fs.readdirSync(path.join(root, "skills"), { withFileTypes: true })
    .filter(entry => entry.isDirectory()).map(entry => entry.name).sort();
  requireValue(install.skillCount === skills.length && JSON.stringify(install.skills) === JSON.stringify(skills), "Skill inventory mismatch");
  for (const skill of skills) {
    requireValue(/^[a-z0-9]+(?:-[a-z0-9]+)*$/u.test(skill), "Unsafe skill directory name");
    requireValue(fs.existsSync(path.join(root, "skills", skill, "SKILL.md")), `Missing skill: ${skill}`);
  }

  const localizedFrontDoorRel = path.posix.join("locales", language, install.hostFrontDoor.managedBlock);
  const frontDoorRel = fs.existsSync(path.join(root, localizedFrontDoorRel))
    ? localizedFrontDoorRel
    : install.hostFrontDoor.managedBlock;
  const frontDoor = read(root, frontDoorRel).replace(/\r\n?/gu, "\n");
  requireValue(frontDoor.startsWith(`<!-- tavernweave-host-front-door:begin version=${install.version} -->`), "Front Door version mismatch");
  const rules = `<!-- Generated from ${frontDoorRel}; edit the maintained source. -->\n${frontDoor.trimEnd()}\n\n${localeMeta.adapterRule.trimEnd()}\n`;
  requireValue(Buffer.byteLength(rules, "utf8") <= 24000, "Generated AGY rule exceeds 24,000 bytes");

  const manifest = {
    ...template,
    displayName: localeMeta.displayName,
    version: install.version,
    description: localeMeta.description,
    logo: "assets/logo.svg",
    suggestedPrompts: localeMeta.suggestedPrompts,
  };
  return { install, adapter, language, skills, rules, agentSource: localeMeta.presetAgent, manifest };
}

function copyTree(source, destination, rootForFilter = source) {
  const stat = fs.lstatSync(source);
  requireValue(!stat.isSymbolicLink(), `Refusing linked package source: ${source}`);
  if (isExcludedSkillFile(source, rootForFilter)) return;
  if (stat.isDirectory()) {
    fs.mkdirSync(destination, { recursive: true });
    for (const entry of fs.readdirSync(source)) {
      copyTree(path.join(source, entry), path.join(destination, entry), rootForFilter);
    }
    return;
  }
  fs.mkdirSync(path.dirname(destination), { recursive: true });
  fs.copyFileSync(source, destination);
}

function pruneEmptyDirs(directory) {
  if (!fs.existsSync(directory)) return;
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    if (entry.isDirectory()) {
      const sub = path.join(directory, entry.name);
      pruneEmptyDirs(sub);
      if (fs.readdirSync(sub).length === 0) fs.rmdirSync(sub);
    }
  }
}

export function build(output, root = repository, options = {}) {
  root = path.resolve(root);
  const language = options.language || "zh-CN";
  const source = inspectSource(root, language);
  const defaultDirName = language === "zh-CN"
    ? `TavernWeave-Antigravity-v${source.install.version}`
    : `TavernWeave-Antigravity-${language}-v${source.install.version}`;
  const target = path.resolve(output || path.join(root, "dist", defaultDirName));
  const relative = path.relative(root, target);
  requireValue(relative && (relative.startsWith(`..${path.sep}`) || path.isAbsolute(relative) || relative.startsWith(`dist${path.sep}`)), "Output must be outside the source or in dist/");
  requireValue(!fs.existsSync(target), "Output already exists; choose a new output directory");
  const parent = path.dirname(target);
  for (let current = parent; ; current = path.dirname(current)) {
    requireValue(!fs.existsSync(current) || !fs.lstatSync(current).isSymbolicLink(), `Refusing linked output: ${current}`);
    if (path.dirname(current) === current) break;
  }
  fs.mkdirSync(parent, { recursive: true });
  const stage = fs.mkdtempSync(path.join(parent, ".tw-agy-build-"));
  try {
    for (const skill of source.skills) {
      const baseSkill = path.join(root, "skills", skill);
      const destSkill = path.join(stage, "skills", skill);
      copyTree(baseSkill, destSkill, baseSkill);
      const overlaySkill = path.join(root, "locales", language, "skills", skill);
      if (fs.existsSync(overlaySkill)) {
        copyTree(overlaySkill, destSkill, overlaySkill);
      }
      pruneEmptyDirs(destSkill);
    }
    for (const name of ["LICENSE", "THIRD_PARTY_NOTICES.md"]) copyTree(path.join(root, name), path.join(stage, name));
    copyTree(path.join(root, source.adapter.guide), path.join(stage, "README.md"));
    fs.writeFileSync(path.join(stage, "plugin.json"), `${JSON.stringify(source.manifest, null, 2)}\n`);
    fs.mkdirSync(path.join(stage, "assets"));
    copyTree(path.join(root, source.adapter.logo), path.join(stage, "assets", "logo.svg"));
    fs.mkdirSync(path.join(stage, "rules"));
    fs.writeFileSync(path.join(stage, "rules", "AGENTS.md"), source.rules);
    fs.mkdirSync(path.join(stage, "agents"));
    copyTree(path.join(root, source.agentSource), path.join(stage, "agents", "tavernweave.md"));
    const receipt = {
      schemaVersion: 2, host: "antigravity", package: source.manifest.name, version: source.install.version,
      language, manifest: "plugin.json", logo: "assets/logo.svg",
      skillCount: source.skills.length, skills: source.skills, frontDoor: "rules/AGENTS.md",
      agent: "agents/tavernweave.md", hooks: [], source: "current working tree",
      nativeValidation: "not-run", hostLoading: "not-verified", humanAcceptance: "not-verified",
    };
    fs.writeFileSync(path.join(stage, "build-receipt.json"), `${JSON.stringify(receipt, null, 2)}\n`);
    requireValue(!fs.existsSync(target), "Output appeared during build; refusing replacement");
    fs.renameSync(stage, target);
    return { ...receipt, output: target };
  } finally {
    requireValue(path.dirname(stage) === parent && path.basename(stage).startsWith(".tw-agy-build-"), "Unsafe staging cleanup");
    if (fs.existsSync(stage)) fs.rmSync(stage, { recursive: true, force: true });
  }
}

export function diagnoseEnvironment(home = os.homedir(), root = repository) {
  const install = JSON.parse(read(root, "tavernweave-install-manifest.json"));
  const pluginDir = path.join(home, ".gemini", "config", "plugins", install.package);
  const homeSkillsDir = path.join(home, ".agents", "skills");
  const pluginExists = fs.existsSync(pluginDir);
  let pluginManifest = null;
  if (pluginExists) {
    for (const candidate of ["plugin.json", path.join(".antigravity-plugin", "plugin.json")]) {
      if (fs.existsSync(path.join(pluginDir, candidate))) {
        pluginManifest = candidate.replace(/\\/gu, "/");
        break;
      }
    }
  }
  const duplicateHomeAgentSkills = fs.existsSync(homeSkillsDir)
    ? install.skills.filter(skill => fs.existsSync(path.join(homeSkillsDir, skill, "SKILL.md")))
    : [];
  const shadowingRisk = pluginExists && duplicateHomeAgentSkills.length > 0;
  return {
    host: "antigravity",
    pluginDir,
    pluginInstalled: pluginExists,
    pluginManifest,
    homeAgentsSkillsDir: homeSkillsDir,
    duplicateHomeAgentSkillsCount: duplicateHomeAgentSkills.length,
    duplicateHomeAgentSkills,
    shadowingRisk,
    recommendation: shadowingRisk
      ? "检测到 ~/.agents/skills 与 ~/.gemini/config/plugins/tavernweave-agent-skills 同时存在同名 TavernWeave Skills。Antigravity 会同时注入两份技能描述且 ~/.agents/skills 优先级更高；若无需全局 Codex 共享该目录，可将 Codex 迁至专用 CODEX_HOME，或在升级本插件时同步更新 ~/.agents/skills。"
      : "未检测到同机 ~/.agents/skills 与 Antigravity 插件的同名重复加载。",
  };
}

function parseCli(args) {
  const parsed = { check: false, diagnoseEnv: false, language: "zh-CN", outputDir: undefined };
  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (arg === "--check") { parsed.check = true; continue; }
    if (arg === "--diagnose-env") { parsed.diagnoseEnv = true; continue; }
    if (arg === "--language" && i + 1 < args.length) { parsed.language = args[++i]; continue; }
    if (arg === "--output-dir" && i + 1 < args.length) { parsed.outputDir = args[++i]; continue; }
    throw new Error("Usage: build-antigravity-plugin.mjs [--check] [--diagnose-env] [--language zh-CN|en] [--output-dir <new-directory>]");
  }
  requireValue(!(parsed.check && parsed.outputDir) && !(parsed.diagnoseEnv && parsed.outputDir), "Cannot combine --check or --diagnose-env with --output-dir");
  return parsed;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const opts = parseCli(process.argv.slice(2));
    let result;
    if (opts.diagnoseEnv) {
      result = diagnoseEnvironment();
    } else if (opts.check) {
      const zh = inspectSource(repository, "zh-CN");
      const en = inspectSource(repository, "en");
      result = { status: "source-checked", languages: LANGUAGES, skillCount: zh.skills.length, enSkillCount: en.skills.length, hostLoading: "not-verified" };
    } else {
      result = build(opts.outputDir, repository, { language: opts.language });
    }
    process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
  } catch (error) { process.stderr.write(`${error.message}\n`); process.exitCode = 1; }
}
