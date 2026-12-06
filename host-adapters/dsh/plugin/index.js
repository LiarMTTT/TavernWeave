/**
 * TavernWeave X DSH — DeepSeek Harness host plugin.
 *
 * Responsibilities:
 * 1. Register the packaged TavernWeave skill bundle (`./skills`) as a DSH skill
 *    provider. Every skill keeps its directory as the resource base so relative
 *    references and `<skill-root>/scripts/...` commands resolve correctly.
 * 2. Inject the TavernWeave Host Front Door as one static system-prompt section.
 *    The identical managed block is still installed into AGENTS.md/CLAUDE.md for
 *    Codex/Claude Code; DSH users should rely on this plugin instead and must not
 *    install the global file block twice.
 *
 * The companion `cordis.patch.yml` declares the selectable `tavernweave` agent
 * preset. Everything else (tools, shell, filesystem, ask-user, present, skill
 * loading) comes from official DeepSeek Harness plugins.
 *
 * 3. Expose three runtime switches as volatile Config fields, so
 *    Settings → TavernWeave can turn skill injection, front-door injection and
 *    the whole plugin off without editing files. Volatile fields are the only
 *    ones the settings document projects, and a volatile-only change updates
 *    these references in place instead of remounting the plugin; the
 *    `loader/volatile-update` listener below re-applies what cannot change in
 *    place (the system-prompt section).
 */
import { appendFileSync, existsSync, readFileSync, readdirSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import z from "@deepseek-ai/schemastery";
import { apply as applyGodhand } from "./godhand-host.js";

/** 诊断日志：设置开关到底有没有走到宿主。排查完可以整段删掉。 */
const DEBUG_LOG = path.join(os.homedir(), ".dsh", "tavernweave-dsh.log");
function log(event, data) {
  try {
    appendFileSync(DEBUG_LOG, `${new Date().toISOString()} ${event} ${JSON.stringify(data)}\n`, "utf8");
  } catch { /* 诊断写盘失败不影响插件 */ }
}
function describeFlag(value) {
  if (value && typeof value.get === "function") return { ref: true, value: value.get() };
  return { ref: false, value };
}

export const name = "tavernweave-dsh";
export const inject = ["skills", "webServer"];

/**
 * Runtime switches owned by this plugin. Every field is volatile: the settings
 * document only projects volatile fields, and a volatile-only write updates the
 * running references in place, so a switch takes effect without a remount.
 */
export const Config = z.object({
  enabled: z.boolean().default(true).description("TavernWeave 总开关：关闭后不再注入 Skill、不再注入 Host Front Door，面板与 /godhand 接口一并停用。").volatile(),
  injectSkills: z.boolean().default(true).description("新会话是否注入 TavernWeave 的 23 个 Skill。").volatile(),
  injectFrontDoor: z.boolean().default(true).description("是否把 TavernWeave Host Front Door 作为系统提示段落注入。").volatile(),
});

const PLUGIN_ROOT = path.dirname(fileURLToPath(import.meta.url));
// `host-adapters/dsh/plugin` lives three levels below the repository root; this
// fallback only applies when the plugin runs from a source checkout instead of
// a packed npm artifact (development and source-level tests).
const SOURCE_REPO_ROOT = path.resolve(PLUGIN_ROOT, "..", "..", "..");
const PROVIDER_NAME = "tavernweave";
// Mirrors BUNDLED_SKILL_RANK in @deepseek-ai/dsh-skill: packaged skill providers.
const SKILL_RANK = 600;
// Deployment persona prefix sits at 0, plan policy at 500. The front door is
// deployment guidance, so it lands between them.
const FRONT_DOOR_ORDER = 100;
const FRONT_DOOR_SECTION = "tavernweave:host-front-door";
const FRONT_DOOR_BEGIN = "<!-- tavernweave-host-front-door:begin";
const FRONT_DOOR_END = "<!-- tavernweave-host-front-door:end -->";
const SKILL_NAME = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const DEFAULT_INVOCATION = Object.freeze({ modelInvocable: true, userInvocable: true });

function resolveSkillsRoot() {
  const packaged = path.join(PLUGIN_ROOT, "skills");
  if (existsSync(packaged)) return packaged;
  const source = path.join(SOURCE_REPO_ROOT, "skills");
  if (existsSync(source)) return source;
  throw new Error(`TavernWeave skill bundle is missing: expected ${packaged}`);
}

function resolveFrontDoorText() {
  const packaged = path.join(PLUGIN_ROOT, "assets", "front-door.md");
  if (existsSync(packaged)) return readFileSync(packaged, "utf8");
  const source = path.join(SOURCE_REPO_ROOT, "host-adapters", "tavernweave-front-door.md");
  if (!existsSync(source)) return "";
  return extractManagedBlock(readFileSync(source, "utf8"), source);
}

function extractManagedBlock(text, label) {
  const lines = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n").split("\n");
  const begin = lines.findIndex((line) => line.startsWith(FRONT_DOOR_BEGIN));
  const end = lines.findIndex((line) => line.trim() === FRONT_DOOR_END);
  if (begin < 0 || end <= begin) {
    throw new Error(`TavernWeave Host Front Door markers are missing or out of order: ${label}`);
  }
  return `${lines.slice(begin + 1, end).join("\n").trim()}\n`;
}

function stripQuotes(value) {
  const trimmed = value.trim();
  if (trimmed.length >= 2) {
    const first = trimmed[0];
    const last = trimmed[trimmed.length - 1];
    if ((first === '"' && last === '"') || (first === "'" && last === "'")) {
      const inner = trimmed.slice(1, -1);
      return first === '"'
        ? inner.replace(/\\(["\\/bfnrt])/g, (_, char) => ({ '"': '"', "\\": "\\", "/": "/", b: "\b", f: "\f", n: "\n", r: "\r", t: "\t" })[char] ?? char)
        : inner.replace(/''/g, "'");
    }
  }
  return trimmed;
}

function parseBooleanFlag(value) {
  const normalized = stripQuotes(value).toLowerCase();
  if (["true", "yes", "on", "1"].includes(normalized)) return true;
  if (["false", "no", "off", "0"].includes(normalized)) return false;
  return undefined;
}

function collectBlockScalar(lines, startIndex) {
  const body = [];
  let index = startIndex;
  while (index < lines.length) {
    const line = lines[index];
    if (line.trim().length === 0) {
      body.push("");
      index += 1;
      continue;
    }
    if (!/^\s/.test(line)) break;
    body.push(line);
    index += 1;
  }
  while (body.length > 0 && body[body.length - 1].trim().length === 0) body.pop();
  const indents = body.filter((line) => line.trim().length > 0).map((line) => line.match(/^\s*/)[0].length);
  const indent = indents.length > 0 ? Math.min(...indents) : 0;
  return {
    lines: body.map((line) => line.slice(Math.min(indent, line.length))),
    nextIndex: index,
  };
}

function joinFolded(lines) {
  const parts = [];
  for (const line of lines) {
    if (line.trim().length === 0) {
      parts.push("\n");
      continue;
    }
    parts.push(line.trim());
  }
  return parts
    .join(" ")
    .replace(/ ?\n ?/g, "\n")
    .replace(/[ \t]+/g, " ")
    .replace(/\n{2,}/g, "\n")
    .trim();
}

function parseFrontMatter(sourceText, label) {
  const text = sourceText.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  const lines = text.split("\n");
  if (lines[0].trim() !== "---") throw new Error(`SKILL.md front matter must start at line 1: ${label}`);
  const end = lines.findIndex((line, index) => index > 0 && line.trim() === "---");
  if (end < 0) throw new Error(`SKILL.md front matter is not closed: ${label}`);

  const fields = Object.create(null);
  for (let index = 1; index < end; index += 1) {
    const match = /^([A-Za-z0-9_-]+):(?:[ \t]*(.*))?$/.exec(lines[index]);
    if (!match) continue;
    const key = match[1];
    const inline = (match[2] ?? "").trim();
    if (inline === ">" || inline === ">-" || inline === ">+" || inline === "|" || inline === "|-" || inline === "|+") {
      const block = collectBlockScalar(lines, index + 1);
      fields[key] = /^>/.test(inline) ? joinFolded(block.lines) : block.lines.join("\n").trim();
      index = block.nextIndex - 1;
      continue;
    }
    if (inline.length > 0) fields[key] = stripQuotes(inline);
  }

  const skillName = fields.name ?? "";
  const description = fields.description ?? "";
  if (!SKILL_NAME.test(skillName)) throw new Error(`SKILL.md has an invalid name "${skillName}": ${label}`);
  if (description.trim().length === 0) throw new Error(`SKILL.md is missing a description: ${label}`);

  const disableModel = parseBooleanFlag(fields["disable-model-invocation"] ?? "");
  const userInvocable = parseBooleanFlag(fields["user-invocable"] ?? "");
  const invocation = {
    modelInvocable: disableModel === true ? false : DEFAULT_INVOCATION.modelInvocable,
    userInvocable: userInvocable === false ? false : DEFAULT_INVOCATION.userInvocable,
  };
  const whenToUse = fields.whenToUse ?? fields.whentouse;
  return {
    meta: {
      name: skillName,
      description,
      ...whenToUse ? { whenToUse } : {},
      invocation,
    },
    content: lines.slice(end + 1).join("\n").replace(/^\n+/, "").trimEnd(),
  };
}

function loadSkillCatalog(skillsRoot) {
  const entries = readdirSync(skillsRoot, { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => entry.name)
    .sort();
  const catalog = [];
  const seen = new Set();
  for (const directoryName of entries) {
    const directory = path.join(skillsRoot, directoryName);
    const skillFile = path.join(directory, "SKILL.md");
    if (!existsSync(skillFile)) continue;
    const parsed = parseFrontMatter(readFileSync(skillFile, "utf8"), skillFile);
    if (parsed.meta.name !== directoryName) {
      throw new Error(`SKILL.md name "${parsed.meta.name}" does not match its directory "${directoryName}"`);
    }
    if (seen.has(parsed.meta.name)) throw new Error(`duplicate TavernWeave skill name: ${parsed.meta.name}`);
    seen.add(parsed.meta.name);
    catalog.push({
      ...parsed.meta,
      source: "bundled",
      rank: SKILL_RANK,
      provider: PROVIDER_NAME,
      path: skillFile,
      locator: { index: catalog.length },
      resourceBase: { kind: "directory", path: directory },
      content: parsed.content,
    });
  }
  if (catalog.length === 0) throw new Error(`TavernWeave skill bundle is empty: ${skillsRoot}`);
  return catalog;
}

function toCandidate(record) {
  return {
    name: record.name,
    description: record.description,
    ...record.whenToUse ? { whenToUse: record.whenToUse } : {},
    invocation: record.invocation,
    source: record.source,
    rank: record.rank,
    provider: record.provider,
    path: record.path,
    locator: record.locator,
    resourceBase: record.resourceBase,
  };
}

function toDefinition(record) {
  return {
    ...toCandidate(record),
    content: record.content,
  };
}

/**
 * One provider for the plugin's whole lifetime. `list()`/`get()` read the
 * switches on every call, so what it answers always matches the settings; the
 * catalog cache in `@deepseek-ai/dsh-skill` is invalidated separately (see
 * `apply`) because it is keyed by a revision that a switch flip does not touch.
 * @param catalog - parsed bundled skill records.
 * @returns the skill provider handed to `ctx.skills.registerProvider`.
 */
function createProvider(catalog) {
  return {
    name: PROVIDER_NAME,
    async list() {
      return catalog.map(toCandidate);
    },
    async get(candidate) {
      const index = candidate?.locator?.index;
      if (typeof index !== "number") return undefined;
      const record = catalog[index];
      return record === undefined ? undefined : toDefinition(record);
    },
  };
}

/**
 * Read one switch. Volatile fields arrive as `{ get() }`; plain values stay
 * accepted so source checkouts and tests can build a config by hand.
 * @param value - resolved config field.
 * @param fallback - value used when the field is absent.
 * @returns whether the switch is on.
 */
function readFlag(value, fallback) {
  if (value && typeof value.get === "function") return value.get() !== false;
  if (value === undefined || value === null) return fallback;
  return value !== false;
}

export function apply(ctx, config = {}) {
  const enabled = () => readFlag(config.enabled, true);
  const skillsOn = () => enabled() && readFlag(config.injectSkills, true);
  const frontDoorOn = () => enabled() && config.frontDoor !== false && readFlag(config.injectFrontDoor, true);

  const skillsRoot = config.skillsRoot ?? resolveSkillsRoot();
  const catalog = loadSkillCatalog(skillsRoot);

  log("apply", {
    enabled: describeFlag(config.enabled),
    injectSkills: describeFlag(config.injectSkills),
    injectFrontDoor: describeFlag(config.injectFrontDoor),
    keys: Object.keys(config),
  });

  // `@deepseek-ai/dsh-skill` caches the merged catalog per (cwd, scope chain,
  // revision) and only bumps `revision` when a provider registers or unregisters.
  // Flipping a switch changes what this provider answers but not that key, so the
  // cached catalog would outlive every toggle in both directions — turning the
  // skills off kept listing them, turning them on kept listing nothing. The cache
  // has to be dropped explicitly through the registration's `invalidate()`.
  const skillsProvider = createProvider(catalog);
  let skillsControl;
  let skillsState = skillsOn();
  const syncSkillsState = () => {
    const next = skillsOn();
    if (next === skillsState) return;
    skillsState = next;
    try { skillsControl?.invalidate(); } catch { /* the registration may be gone */ }
  };
  const gatedProvider = {
    name: PROVIDER_NAME,
    async list() {
      // Self-heal: a read after a flip invalidates first, so the answer below is
      // never served from a catalog collected under the opposite switch.
      syncSkillsState();
      return skillsState ? skillsProvider.list() : [];
    },
    async get(candidate) {
      syncSkillsState();
      return skillsState ? skillsProvider.get(candidate) : undefined;
    },
  };
  ctx.skills.registerProvider((control) => {
    skillsControl = control;
    return gatedProvider;
  });

  // The front door section stays registered for the plugin's whole lifetime and
  // carries a `text` FUNCTION. DSH resolves a section's text on every prompt
  // assembly (`SystemPrompt.assemble` calls `section.text(context)` when it is a
  // function) and `renderPrompt` drops sections that render to `""`. Reading the
  // switches inside that function is therefore the whole hot switch: no registry
  // churn, no dependency on `loader/volatile-update` arriving, and no disposer to
  // lose. Registering once also means a second `ctx.inject` run can never trip the
  // "prompt section is already registered" duplicate guard.
  let frontDoorCache;
  const frontDoorText = () => {
    if (frontDoorCache === undefined) frontDoorCache = resolveFrontDoorText();
    return frontDoorCache;
  };
  let remountFrontDoor = () => {};
  ctx.inject(["systemPrompt"], (promptCtx) => {
    let disposeSection;
    const mount = () => {
      if (typeof disposeSection === "function") {
        try { disposeSection(); } catch { /* the section may already be gone */ }
      }
      disposeSection = undefined;
      disposeSection = promptCtx.systemPrompt.section({
        name: FRONT_DOOR_SECTION,
        order: FRONT_DOOR_ORDER,
        interpolate: false,
        text: () => (frontDoorOn() ? frontDoorText() : ""),
      });
      log("front-door", {
        mounted: typeof disposeSection === "function",
        enabled: enabled(),
        injectFrontDoor: frontDoorOn(),
      });
    };
    remountFrontDoor = mount;
    mount();
    promptCtx.effect(() => () => {
      if (typeof disposeSection === "function") disposeSection();
      disposeSection = undefined;
    }, "tavernweave.frontDoor()");
  });
  if (typeof ctx.on === "function") {
    ctx.on("loader/volatile-update", (paths) => {
      log("volatile-update", {
        paths: Array.isArray(paths) ? paths.map((p) => (Array.isArray(p) ? p.join(".") : String(p))) : String(paths),
        enabled: enabled(),
        injectSkills: skillsOn(),
        injectFrontDoor: frontDoorOn(),
        raw: {
          enabled: describeFlag(config.enabled),
          injectSkills: describeFlag(config.injectSkills),
          injectFrontDoor: describeFlag(config.injectFrontDoor),
        },
      });
      // The section text is already live; remounting only repairs a registration
      // that a dependency restart dropped, and is idempotent by construction.
      remountFrontDoor();
      // Drop the cached skill catalog now instead of on the next read.
      syncSkillsState();
    });
  }

  ctx.logger?.info?.(`TavernWeave X DSH: registered ${catalog.length} skills from ${skillsRoot}`);

  // The DSH client panel is part of the same plugin/package. The packaged skills
  // root is also the bundled TW Library root used by the panel's design tab.
  // Source-level tests may supply a minimal context without webServer.
  if (ctx.webServer) {
    const bundledLibrary = path.join(PLUGIN_ROOT, "skills", "consult-tavernweave-library");
    applyGodhand(ctx, {
      ...config,
      isEnabled: enabled,
      libraryRoot: existsSync(bundledLibrary) ? bundledLibrary : config.libraryRoot,
    });
  }
}
