#!/usr/bin/env node
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const LANGUAGES = Object.freeze(["zh-CN", "en"]);
const repository = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const read = (root, name) => fs.readFileSync(path.join(root, name), "utf8").replace(/^\uFEFF/u, "");
const requireValue = (condition, message) => { if (!condition) throw new Error(message); };
const sha256 = buffer => crypto.createHash("sha256").update(buffer).digest("hex");

function isAllowedLocaleSkillRelative(skillName, relPosix) {
  return relPosix === "SKILL.md"
    || relPosix === "agents/openai.yaml"
    || (skillName === "tavern-card-builder" && relPosix === "authoring-detail.md")
    || (relPosix.startsWith("references/") && relPosix.endsWith(".md"));
}

function collectLocaleSkillOverlays(root, skillName, language) {
  const overlayDir = path.join(root, "locales", language, "skills", skillName);
  const files = [];
  if (!fs.existsSync(overlayDir)) return files;
  const walk = current => {
    const stat = fs.lstatSync(current);
    requireValue(!stat.isSymbolicLink(), `Refusing linked locale source: ${current}`);
    if (stat.isDirectory()) {
      for (const entry of fs.readdirSync(current)) walk(path.join(current, entry));
      return;
    }
    const relPosix = path.relative(overlayDir, current).split(path.sep).join("/");
    requireValue(isAllowedLocaleSkillRelative(skillName, relPosix), `Locale cannot replace executable or machine data: ${current}`);
    requireValue(fs.existsSync(path.join(root, "skills", skillName, relPosix)), `Locale has no matching original: ${current}`);
    files.push({ source: current, relPosix });
  };
  walk(overlayDir);
  return files;
}

function checkSourceRevisions(root, install) {
  const catalog = install.codexLocaleReview;
  if (!catalog) return;
  requireValue(catalog === "locales/reviewed-sources.json", "Invalid locale review catalog");
  const revisions = JSON.parse(read(root, catalog));
  requireValue(revisions && typeof revisions === "object" && Object.keys(revisions).length > 0, "Missing reviewed locale sources");
  for (const [relative, expected] of Object.entries(revisions)) {
    const parts = relative.split("/");
    requireValue(["skills", "host-adapters"].includes(parts[0]) && parts.every(p => p && p !== "." && p !== "..")
      && !relative.includes(":") && !relative.includes("\\"), `Invalid reviewed locale path: ${relative}`);
    const fullPath = path.join(root, relative);
    requireValue(fs.existsSync(fullPath) && !fs.lstatSync(fullPath).isSymbolicLink(), `Missing or linked reviewed locale source: ${relative}`);
    const normalized = Buffer.from(fs.readFileSync(fullPath, "utf8").replace(/\r\n?/gu, "\n"), "utf8");
    requireValue(sha256(normalized) === expected, `Stale locale source revision: ${relative}`);
  }
}

function localizeLibrarySnapshot(destLibraryDir, localizedRelPaths, language) {
  const manifestFile = path.join(destLibraryDir, "references", "library-manifest.json");
  if (!fs.existsSync(manifestFile) || localizedRelPaths.size === 0) return;
  const manifest = JSON.parse(fs.readFileSync(manifestFile, "utf8").replace(/^\uFEFF/u, ""));
  let changed = false;
  for (const item of manifest.documents || []) {
    if (!localizedRelPaths.has(item.path)) continue;
    const docFile = path.join(destLibraryDir, item.path);
    const normalized = Buffer.from(fs.readFileSync(docFile, "utf8").replace(/\r\n?/gu, "\n"), "utf8");
    item.language = language;
    item.translatedFromHash = item.targetHash;
    item.bytes = normalized.length;
    item.targetHash = sha256(normalized);
    changed = true;
  }
  if (!changed) return;
  const pickerRel = "assets/picker/manifest-data.js";
  const pickerKeys = ["schemaVersion", "snapshotVersion", "expectedCounts", "screening", "sourceFiles", "documents"];
  const picker = Object.fromEntries(pickerKeys.map(key => [key, manifest[key]]));
  const pickerBytes = Buffer.from(`window.TW_LIBRARY_MANIFEST = ${JSON.stringify(picker)};\n`, "utf8");
  const asset = (manifest.assets || []).find(row => row.path === pickerRel);
  requireValue(Boolean(asset), `Missing library asset entry: ${pickerRel}`);
  asset.hash = sha256(pickerBytes);
  asset.bytes = pickerBytes.length;
  fs.writeFileSync(path.join(destLibraryDir, pickerRel), pickerBytes);
  fs.writeFileSync(manifestFile, `${JSON.stringify(manifest, null, 2)}\n`, "utf8");
}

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

  checkSourceRevisions(root, install);
  const skills = fs.readdirSync(path.join(root, "skills"), { withFileTypes: true })
    .filter(entry => entry.isDirectory()).map(entry => entry.name).sort();
  requireValue(install.skillCount === skills.length && JSON.stringify(install.skills) === JSON.stringify(skills), "Skill inventory mismatch");
  const localeOverlays = new Map();
  for (const skill of skills) {
    requireValue(/^[a-z0-9]+(?:-[a-z0-9]+)*$/u.test(skill), "Unsafe skill directory name");
    requireValue(fs.existsSync(path.join(root, "skills", skill, "SKILL.md")), `Missing skill: ${skill}`);
    localeOverlays.set(skill, collectLocaleSkillOverlays(root, skill, language));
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
  return { install, adapter, language, skills, localeOverlays, rules, agentSource: localeMeta.presetAgent, manifest };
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
      const localizedRelPaths = new Set();
      for (const { source: overlayFile, relPosix } of source.localeOverlays.get(skill) || []) {
        if (relPosix === "agents/openai.yaml") continue;
        const destFile = path.join(destSkill, ...relPosix.split("/"));
        fs.mkdirSync(path.dirname(destFile), { recursive: true });
        fs.copyFileSync(overlayFile, destFile);
        localizedRelPaths.add(relPosix);
      }
      if (skill === "consult-tavernweave-library") {
        localizeLibrarySnapshot(destSkill, localizedRelPaths, language);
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
  const pluginDirectoryExists = fs.existsSync(pluginDir);
  let pluginManifest = null;
  let manifestIssue = null;
  if (pluginDirectoryExists) {
    for (const candidate of [path.join(".antigravity-plugin", "plugin.json"), "plugin.json"]) {
      if (!fs.existsSync(path.join(pluginDir, candidate))) continue;
      pluginManifest = candidate.replace(/\\/gu, "/");
      try {
        if (JSON.parse(read(pluginDir, candidate))?.name !== install.package) manifestIssue = "unexpected-name";
      } catch {
        manifestIssue = "unreadable-manifest";
      }
      break;
    }
  }
  const pluginInstalled = pluginManifest !== null && !manifestIssue;
  const duplicateHomeAgentSkills = pluginInstalled && fs.existsSync(homeSkillsDir)
    ? install.skills.filter(skill => fs.existsSync(path.join(homeSkillsDir, skill, "SKILL.md")) &&
        fs.existsSync(path.join(pluginDir, "skills", skill, "SKILL.md")))
    : [];
  const shadowingRisk = pluginInstalled && duplicateHomeAgentSkills.length > 0;
  return {
    host: "antigravity",
    pluginDir,
    pluginInstalled,
    pluginManifest,
    manifestIssue,
    hostLoading: "not-verified",
    homeAgentsSkillsDir: homeSkillsDir,
    duplicateHomeAgentSkillsCount: duplicateHomeAgentSkills.length,
    duplicateHomeAgentSkills,
    shadowingRisk,
    recommendation: manifestIssue ? "插件清单无法读取或名称不匹配。请先核对所选插件目录和来源。" : shadowingRisk
      ? "检测到 ~/.agents/skills 与 ~/.gemini/config/plugins/tavernweave-agent-skills 同时存在同名 TavernWeave Skills。请按当前会话的技能清单核对实际路径，并在升级本插件时同步检查 ~/.agents/skills 的副本。"
      : "在已检查的两个目录中未发现同名 TW 技能副本。新会话实际加载情况待验证。",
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
  requireValue(!(parsed.check && parsed.diagnoseEnv), "Cannot combine --check with --diagnose-env");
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
