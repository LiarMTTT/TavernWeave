#!/usr/bin/env node
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const manifest = JSON.parse(fs.readFileSync(path.join(root, "references", "library-manifest.json"), "utf8"));
const routeMap = JSON.parse(fs.readFileSync(path.join(root, "references", "route-map.json"), "utf8"));
const review = JSON.parse(fs.readFileSync(path.join(root, "references", "engineering-review.json"), "utf8"));
const catalog = JSON.parse(fs.readFileSync(path.join(root, "assets", "picker", "catalog.json"), "utf8"));
const errors = [];
const hash = (bytes) => crypto.createHash("sha256").update(Buffer.from(bytes.toString("utf8").replace(/\r\n?/g, "\n"))).digest("hex");
const allRecords = [...manifest.documents.map((record) => ({ path: record.path, expected: record.targetHash })), ...manifest.assets.map((record) => ({ path: record.path, expected: record.hash }))];

for (const record of allRecords) {
  const file = path.resolve(root, record.path);
  if (!file.startsWith(`${root}${path.sep}`) || !fs.existsSync(file)) errors.push(`missing or escaping snapshot file: ${record.path}`);
  else if (hash(fs.readFileSync(file)) !== record.expected) errors.push(`hash mismatch: ${record.path}`);
}

const ids = new Set(manifest.documents.map((record) => record.id));
const routedGuideIds = new Set([routeMap.standingGuide]);
for (const topic of routeMap.guideTopics) {
  if (!routeMap.routes.some(route => route.id === topic.skill)) errors.push(`unknown topic owner: ${topic.skill}`);
  for (const id of topic.guides) {
    if (!ids.has(id)) errors.push(`unknown topic guide: ${id}`);
    routedGuideIds.add(id);
  }
  for (const reference of topic.workflowReferences || []) {
    const skillsRoot = path.resolve(root, "..");
    const file = path.resolve(root, reference);
    if (!file.startsWith(`${skillsRoot}${path.sep}`) || !fs.existsSync(file)) errors.push(`missing or escaping workflow reference: ${reference}`);
  }
}
if (!ids.has("ST-A0")) errors.push("standing A0 record missing");
if (manifest.documents.filter((record) => record.type === "st-guide").length !== 33) errors.push("ST guide count is not 33");
for (const route of routeMap.routes) {
  for (const id of [...(route.guides || []), ...(route.experimentalGuides || [])]) {
    if (!ids.has(id)) errors.push(`route ${route.id} references unknown ${id}`);
    routedGuideIds.add(id);
  }
}
const formal = manifest.documents.filter((entry) => entry.type === "st-guide" && entry.status === "formal");
if (review.schemaVersion !== 1 || review.scope !== "targeted-source-review" || review.hostVerified !== false ||
    review.sourceSnapshot !== manifest.snapshotVersion || !/^\d{4}-\d{2}-\d{2}$/u.test(review.reviewedAt) ||
    review.reviewedAt < review.sourceSnapshot) errors.push("invalid engineering review scope or dates");
if (Object.keys(review.guides).length !== formal.length) errors.push("engineering review inventory differs");
for (const record of formal) {
  if (!routedGuideIds.has(record.id)) errors.push(`unreachable formal guide: ${record.id}`);
  const row = review.guides[record.id];
  if (!row?.check?.trim() || !Array.isArray(row.sources) || !row.sources.length) {
    errors.push(`missing engineering review: ${record.id}`);
    continue;
  }
  for (const source of row.sources) {
    if (/^https:\/\/[^/\s]+\/\S+$/u.test(source)) continue;
    const file = path.resolve(root, source);
    if (!source.startsWith("../") || !file.startsWith(path.resolve(root, "..") + path.sep) ||
        !fs.statSync(file, { throwIfNoEntry: false })?.isFile()) errors.push(`invalid review source: ${record.id} ${source}`);
  }
}

const expected = manifest.expectedCounts || {};
const countChecks = {
  designItems: catalog.catalogs.design?.items?.length,
  motionItems: catalog.catalogs.motion?.items?.length,
  conceptItems: catalog.catalogs.wiki?.items?.length,
  ledgerItems: catalog.catalogs.ledger?.items?.length,
  linkedWiki: manifest.documents.filter((record) => record.type === "design-wiki").length,
};
for (const [key, actual] of Object.entries(countChecks)) if (actual !== expected[key]) errors.push(`${key} count mismatch: expected ${expected[key]}, got ${actual}`);
if (catalog.snapshotVersion !== manifest.snapshotVersion) errors.push("catalog and manifest snapshot versions differ");
if (catalog.screening?.routeCount !== expected.screenedRoutes) errors.push("screened route count mismatch");
if (catalog.screening?.ready !== expected.readyRoutes || catalog.screening?.wikiOnly !== expected.wikiOnlyRoutes) errors.push("screening status count mismatch");
if (catalog.screening?.candidateFilesDistributed !== false) errors.push("candidate inbox files must not be distributed");

const wikiPaths = new Set(manifest.documents.filter((record) => record.type === "design-wiki").map((record) => record.path));
for (const [domain, domainCatalog] of Object.entries(catalog.catalogs)) {
  const seen = new Set();
  for (const item of domainCatalog.items || []) {
    if (!item.id || seen.has(item.id)) errors.push(`duplicate or missing ${domain} id: ${item.id || "<empty>"}`);
    seen.add(item.id);
    if (item.wiki && !wikiPaths.has(item.wiki)) errors.push(`linked Wiki missing for ${domain}:${item.id}`);
    if (item.preview) {
      const preview = path.resolve(root, "assets", "picker", "previews", item.preview);
      const previewRoot = path.resolve(root, "assets", "picker", "previews");
      if (!preview.startsWith(`${previewRoot}${path.sep}`) || !fs.existsSync(preview)) errors.push(`preview missing or escaping for ${domain}:${item.id}`);
    }
    if (item.url && !/^https?:\/\//i.test(item.url)) errors.push(`non-http source URL for ${domain}:${item.id}`);
  }
}

const publicText = [...allRecords.map((record) => fs.readFileSync(path.resolve(root, record.path), "utf8")),
  JSON.stringify(review), fs.readFileSync(path.join(root, "references", "guide-corrections.json"), "utf8")].join("\n");
if (/A1[_ ·]驾驶员同步检查|A1_驾驶员同步检查/.test(publicText)) errors.push("A1 content or path leaked into snapshot");
if (allRecords.some((record) => /(?:^|\/)B1_变量更新规则_命令式时代_归档\.md$/u.test(record.path))) errors.push("archived B1 file leaked into snapshot");
if (/[A-Za-z]:[\\/]Users[\\/][^\\/\s]+[\\/]/i.test(publicText)) errors.push("private absolute path leaked into snapshot");
if (allRecords.some((record) => /(?:^|\/)10-收件箱\/|(?:^|\/)写回候选\/|(?:^|\/)实装-[^/]+\.json$/u.test(record.path))) errors.push("AFV candidate inbox path leaked into public snapshot");
// Private card/workspace names are denylisted. The pattern uses ASCII \uXXXX escapes so
// this validator never flags its own source text; the release validator enforces the same list.
const privateNamePattern = /\u661f\u6708\u79c1\u7acb\u9ad8\u7b49\u5b66\u9662|\u661f\u6708\u5b66\u9662|\u661f\u6708\u5de5\u574a|\u661f\u6708|\u4ea4\u9519\u5b99\u57df|\u672b\u65e5\u4e4b\u540e|\u7ec8\u672b\u6d6e\u57ce|\u89d2\u8272\u5361\u5de5\u4f5c\u533a|ST\u5f00\u53d1\u6307\u5357DB/u;
if (privateNamePattern.test(publicText)) errors.push("private card or workspace name leaked into snapshot");

if (errors.length) {
  for (const error of errors) console.error(`ERROR: ${error}`);
  process.exit(1);
}
console.log(`Library valid: ${manifest.documents.length} documents, ${countChecks.designItems} design, ${countChecks.motionItems} motion, ${countChecks.conceptItems} concepts, ${countChecks.ledgerItems} ledger items.`);
