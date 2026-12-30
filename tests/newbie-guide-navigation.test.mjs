import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const testDir = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(testDir, "..");
const guideRoot = path.join(root, "docs", "newbie-guide");

async function readGuideFile(name) {
  return readFile(path.join(guideRoot, name), "utf8");
}

test("guide navigation targets follow the rendered document order", async () => {
  const index = await readGuideFile("index.html");
  const app = await readGuideFile("app.js");
  const files = [...app.matchAll(/'\.\/([^'?]+\.html)\?v=\d+'/g)].map(match => match[1]);
  const content = (await Promise.all(files.map(readGuideFile))).join("\n");
  const navIds = [...index.matchAll(/<a class="nav-link[^"]*" href="#([^"]+)"/g)]
    .map(match => match[1]);

  assert.ok(navIds.length >= 60, "The guide should expose the capability map, lessons, and release history.");
  assert.equal(new Set(navIds).size, navIds.length, "Navigation anchors must be unique.");

  const positions = navIds.map(id => {
    const position = content.indexOf(`id="${id}"`);
    assert.notEqual(position, -1, `Missing rendered target for #${id}`);
    return position;
  });

  assert.deepEqual(
    positions,
    [...positions].sort((a, b) => a - b),
    "Navigation order must match the concatenated content order.",
  );
  assert.ok(
    positions.every((position, index) => index === 0 || position > positions[index - 1]),
    "Every navigation target must occur after the preceding target.",
  );
});

test("TavernWeave subsections stay between chapter 05 and chapter 06", async () => {
  const content1 = await readGuideFile("content-1.html");
  const content3 = await readGuideFile("content-3.html");
  const orderedIds = ["tw", "tw-v1", "soul-mode", "library-mode", "install-gate", "brainstorm-blueprint", "prose-refinement", "full-architecture-review", "tw-guidance-setup", "db"];
  const positions = orderedIds.map(id => content3.indexOf(`id="${id}"`));

  assert.ok(!content1.includes('id="tw-v1"'), "Chapter 05.1 must not render before chapter 00.");
  assert.ok(positions.every(position => position >= 0), "Chapter 05 subsection targets must exist.");
  assert.deepEqual(positions, [...positions].sort((a, b) => a - b));
});

test("radar recommendations are explicit and current-state honest", async () => {
  const index = await readGuideFile("index.html");
  const content2 = await readGuideFile("content-2.html");

  assert.match(index, /href="#agent-radar"><span>03\.3<\/span><span>Codex \/ Claude 雷达<\/span>/);
  assert.match(index, /href="#model-readiness-check"><span>03\.4<\/span><span>开工前模型体检<\/span>/);
  assert.match(content2, /id="agent-radar"/);
  assert.match(content2, /https:\/\/codexradar\.com\//);
  assert.match(content2, /https:\/\/claudecoderadar\.com\/\?lang=zh/);
  assert.match(content2, /Claude Code Radar 仍显示暂停公告/);
  assert.match(content2, /https:\/\/electricitybench\.com\//);
});

test("navigation state is derived from the live document", async () => {
  const index = await readGuideFile("index.html");
  const app = await readGuideFile("app.js");

  assert.match(index, /id="tocProgress">TW \/ …<\/span>/);
  assert.doesNotMatch(index, /\/ 49/);
  assert.match(app, /const navTotal = navAnchors\.length;/);
  assert.match(app, /compareDocumentPosition/);
  assert.match(app, /function getActiveEntryAt\(scrollTop, pageScrollHeight = document\.documentElement\.scrollHeight\)/);
  assert.match(app, /entry\.target\.getBoundingClientRect\(\)\.top \+ scrollTop/);
  assert.match(app, /navScrollHeight = document\.documentElement\.scrollHeight/);
  assert.match(app, /keepActiveLinkVisible/);
  assert.match(app, /requestActiveNavUpdate/);
  assert.match(app, /event\.preventDefault\(\)/);
  assert.match(app, /target\.scrollIntoView\(\{ block: 'start', behavior:/);
  assert.match(app, /if \(body\.classList\.contains\('nav-open'\)\)/);
  assert.doesNotMatch(app, /\/ 49/);
  assert.match(index, /style\.css\?v=66/);
  assert.match(index, /layout-v6\.css\?v=66/);
  assert.match(index, /app\.js\?v=66/);
  assert.match(app, /content-0\.html\?v=66/);
  assert.match(app, /content-8\.html\?v=66/);
  assert.match(app, /content-9\.html\?v=66/);
  assert.match(app, /target\.querySelector\('\.release-entry'\)/);
});

test("opening capability map explains TavernWeave by system and marks v1.2 and v1.3 additions", async () => {
  const index = await readGuideFile("index.html");
  const content0 = await readGuideFile("content-0.html");
  const content1 = await readGuideFile("content-1.html");
  const ids = [
    "tw-capabilities",
    "tw-start-here",
    "tw-guidance-levels",
    "tw-card-takeover",
    "tw-system-plan",
    "tw-system-card",
    "tw-worldbook-writing",
    "tw-system-prose",
    "tw-system-frontend",
    "tw-25d-map-builder",
    "tw-system-quality",
    "tw-system-library",
  ];

  ids.forEach(id => {
    assert.match(index, new RegExp(`href="#${id}"`));
    assert.match(content0, new RegExp(`id="${id}"`));
  });
  assert.match(content0, /NEW · V1\.2\.0/);
  assert.match(content0, /NEW · V1\.3\.0/);
  assert.match(index, /class="nav-new">NEW<\/strong>/);
  assert.match(index, /content="3\.3\.3" name="tw-guide-version"/);
  assert.match(content0, /24 个专职 Skill/);
  assert.match(content0, /3\.3\.0 正式版新增的第 24 个 Skill/);
  assert.match(content0, /tw-25d-map-builder/);
  assert.match(content0, /黑雾视野、头像坐标和地图点选/);
  assert.match(index, /href="#tw-25d-map-builder"/);
  const qa = await readGuideFile("community-qa-content.html");
  assert.match(qa, /id="qa-tw-q29"/);
  assert.match(qa, /tw-25d-map-builder/);
  assert.match(qa, /当前正式版 v3\.3\.3 提供 24 个 Skill/);
  assert.doesNotMatch(content0 + qa, /未发布源码候选|候选源码|正式下载仍是/);
  assert.match(content0, /worldbook-design-and-writing/);
  assert.match(content0, /只做世界书时/);
  assert.match(content0, /已有条目只需改正文/);
  assert.match(content0, /条目边界和加载方式一起设计/);
  assert.match(content0, /1,609 条蒸馏记录/);
  assert.match(content0, /项目规划与脑暴/);
  assert.match(content0, /角色卡与变量系统/);
  assert.match(content0, /前端、交互与美术/);
  assert.match(content0, /调试、审计与优化/);
  assert.match(content0, /资料库、安装与发布/);
  const welcome = await readGuideFile("welcome.html");
  assert.match(welcome, /id="hero-title"/);
  assert.match(welcome, /当前正式版 v3\.3\.3 · 24 个 Skill/);
  assert.doesNotMatch(content1, /id="hero-title"/);
});

test("worldbook entry and installation counts match the current release", async () => {
  const content0 = await readGuideFile("content-0.html");
  const content3 = await readGuideFile("content-3.html");
  const content9 = await readGuideFile("content-9.html");

  assert.match(content0, /只做世界书时，可以直接用 <code>worldbook-design-and-writing<\/code>/);
  assert.match(content0, /已有条目只需改正文/);
  assert.match(content0, /条目边界和加载方式一起设计/);
  assert.match(content3, /<code>worldbook-design-and-writing<\/code><\/td>/);
  assert.match(content3, /3\.3\.3 正式版/);
  assert.match(content3, /第 24 个 <code>tw-25d-map-builder<\/code>/);
  assert.match(content3, /href="#tw-25d-map-builder"/);
  assert.match(content3, /24\/24 个 TavernWeave Skill 与 v3\.3\.3 完整匹配/);
  assert.match(content3, /tw-25d-map-builder 存在/);
  assert.doesNotMatch(content3, /未发布源码候选|23\/23 个 TavernWeave Skill/);
  assert.match(content3, /sillytavern-card-pipeline 存在/);
  assert.match(content3, /releases\/tag\/v3\.3\.3/);
  assert.match(content3, /TavernWeave-DSH-v3\.3\.3\.tgz/);
  assert.doesNotMatch(content3, /releases\/tag\/v2\.3\.0|releases\/tag\/v3\.2\.0/);
  assert.match(content0, /href="#release-v3-3-3"/);
  assert.match(content0, /guides\/tw-tavern-cards\.html/);
  assert.match(content9, /id="release-v2-0-0"/);
  assert.match(content9, /id="release-v1-9-1"/);
  assert.match(content9, /releases\/tag\/v2\.2\.0/);
  assert.match(content9, /releases\/tag\/v2\.1\.0/);
  assert.match(content9, /releases\/tag\/v1\.9\.1/);
});

test("ending release chapter contains user-facing major-version logs only", async () => {
  const index = await readGuideFile("index.html");
  const content8 = await readGuideFile("content-8.html");
  const content9 = await readGuideFile("content-9.html");
  const ids = ["release-history", "release-v3-3-3", "release-v3-3-2", "release-v3-3-0", "release-v3-1-3", "release-v3-1-2", "release-v3-1-1", "release-v3-1-0", "release-v3-0-0", "release-v2-4-0", "release-v2-3-0", "release-v2-2-0", "release-v2-1-0", "release-v2-0-0", "release-v1-9-1", "release-v1-9-0", "release-v1-9-0-rc-2", "release-v1-9-0-rc-1", "release-v1-8-0", "release-v1-7-0", "release-v1-6-0", "release-v1-5-0", "release-v1-4-0", "release-v1-3-0", "release-v1-2-0", "release-v1-1-0", "release-v1-0-0"];

  ids.forEach(id => {
    assert.match(index, new RegExp(`href="#${id}"`));
    assert.match(content9, new RegExp(`id="${id}"`));
  });
  for (const id of ids.filter(id => id.startsWith("release-v3-"))) {
    const label = id.slice("release-v".length).replaceAll("-", ".");
    assert.ok(index.includes(`href="#${id}"><span>${label}</span>`), id);
    assert.ok(content9.split(`id="${id}"`)[1].split("</section>")[0].includes(`class="section-no">${label}</div>`), id);
  }
  const positions = ids.map(id => content9.indexOf(`id="${id}"`));
  assert.deepEqual(positions, [...positions].sort((a, b) => a - b));
  assert.match(content9, /id="release-v3-3-3"[\s\S]*?<details class="release-entry" open>/);
  assert.match(content9, /id="release-v3-3-2"[\s\S]*?<details class="release-entry">/);
  assert.match(content9, /releases\/tag\/v3\.3\.2/);
  assert.match(content9, /id="release-v3-3-0"[\s\S]*?<details class="release-entry">/);
  assert.match(content9, /id="release-v3-1-2"[\s\S]*?<details class="release-entry">/);
  assert.doesNotMatch(index + content9, /release-v3-2-0|releases\/tag\/v3\.2\.0/);
  assert.match(content9, /id="release-v1-4-0"[\s\S]*?<details class="release-entry" open>/);
  assert.match(content9, /id="release-v1-2-0"[\s\S]*?<details class="release-entry">/);
  assert.match(content9, /id="release-v1-1-0"[\s\S]*?<details class="release-entry">/);
  assert.match(content9, /id="release-v1-0-0"[\s\S]*?<details class="release-entry">/);
  assert.doesNotMatch(content9, /兼容性说明|验证结果|待验证/);
  assert.doesNotMatch(content8, /<footer class="footer">/);
  assert.match(content9, /TavernWeaveX无限月读 奶人教程 · 内容同步至 v3\.3\.3<\/strong>/);
  assert.match(content9, /当前正式下载为 3\.3\.3/);
  assert.match(content9, /当前正式下载为 3\.3\.3，共 24 个 Skill/);
  assert.match(content9, /releases\/tag\/v3\.3\.3/);
  assert.doesNotMatch(content9, /未发布源码候选|候选源码|正式下载仍是/);
  assert.match(content9, /v3\.3\.3 正式发布页/);
  assert.match(content9, /releases\/tag\/v3\.0\.0/);
  assert.match(content9, /releases\/tag\/v2\.4\.0/);
  assert.match(content9, /v2\.3\.0 提供 23 个 Skill/);
  assert.match(content9, /v2\.2\.0 提供 23 个 Skill/);
  assert.match(content9, /v2\.3\.0 正式发布页/);
  assert.match(content9, /releases\/tag\/v2\.3\.0/);
  assert.match(content9, /462 个设计、194 个动效、86 个概念、1,609 条蒸馏账本/);
  assert.match(index, /<span class="nav-chapter-no">更<\/span><span>更新日志<\/span>/);
  assert.match(index, /href="#release-history"><span>日志<\/span>/);
  assert.doesNotMatch(index, /第五章 · 大版本更新/);
  assert.doesNotMatch(content9, /<strong>第五章<\/strong>|<div class="section-no">Ⅴ<\/div>|46\.[123]/);
});

test("brainstorm blueprint tutorial exposes v1.2 contracts", async () => {
  const index = await readGuideFile("index.html");
  const content3 = await readGuideFile("content-3.html");

  assert.match(index, /href="#brainstorm-blueprint"><span>05\.5<\/span><span>脑暴与防膨胀蓝图<\/span>/);
  assert.match(content3, /脑暴模式，Soul 联席/);
  assert.match(content3, /Core Spine、First Playable、Growth Tracks、Parking Lot/);
  assert.match(content3, /不再自行新增长期有效的权威蓝图，新增预算为 0/);
  assert.match(content3, /实际错误、失败证据、未满足的完成条件或阻塞，才开一层临时问题支线/);
  assert.match(content3, /关闭支线，回到原步骤/);
  assert.match(content3, /driverOverride/);
  assert.match(content3, /按蓝图开跑第一版/);
});

test("newbie guide surfaces UniPhone companion guidance, open contribution note, and full sandbox preview", async () => {
  const index = await readGuideFile("index.html");
  const content0 = await readGuideFile("content-0.html");
  const app = await readGuideFile("app.js");

  assert.match(index, /href="#tw-uniphone-companion"><span>TW\.3\.1<\/span>/);
  assert.match(content0, /id="tw-uniphone-companion"/);
  assert.match(content0, /先主动搜索现有的开源 SillyTavern 扩展与社区项目/);
  assert.match(content0, /https:\/\/github\.com\/LiarMTTT\/ST-UniPhone/);
  assert.match(content0, /https:\/\/liarmttt\.github\.io\/ST-UniPhone\//);
  assert.match(content0, /随意改造/);
  assert.match(content0, /data-uniphone-sandbox-toggle/);
  assert.match(app, /data-uniphone-sandbox-toggle/);
});
