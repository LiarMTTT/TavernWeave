---
name: reflect-on-vibe-code-growth
description: "Reassess a user's complete Vibe Code capability network from accessible host conversations, workspace state, Git history, and delivery evidence; emit both a standalone detailed Markdown assessment form and a seven-chapter interactive Vibe Code Growth Journey report; compare only genuinely comparable dimensions against immutable prior mirror records; and optionally save an append-only local history. Use on 照镜子, 分析我的 Vibe Code 成长历程, 再次核验成长, 和上次履历比较, 保存照镜子履历, 从上一次履历继续分析, 只要文字评估, or 导出文字评估表单. Keep exact measurements, user reports, estimates, behavior-evidence scores, and unverifiable claims distinct."
---

# Mirror Check · Vibe Code Capability Network & Growth History

<!-- tw-guidance-entry:begin -->
## Shared communication

Apply the [TW plain-language and guidance rules](../consult-tavernweave-library/references/communication-and-guidance.md). Explain terms on first use, retain the user-selected guidance level (新人/入门/熟练/老手), and explain necessary changes and bugs at every level. Soul and prose modes never disable this baseline.
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## Plugin runtime

When this Skill runs through a plugin, cloud host, or remote machine, read [the plugin execution contract](../consult-tavernweave-library/references/plugin-runtime.md) at entry and apply its host, tool, and persistence checks before running host-specific commands. Preserve this Skill’s scope, authorization, and acceptance gates.
<!-- tw-plugin-runtime-entry:end -->

Evaluate the user's full Vibe Code capability network afresh from currently accessible evidence, appending an immutable local history node only when explicitly asked to save. Prior mirror records serve solely as historical evidence—never as a scoring anchor, capability ceiling, or fixed rubric.

## 1. Five Evidence Classes and Full Network Reassessment

Inspect authorized project records, Git/worktree state, deliverables, verification receipts, and Chat/Codex logs, recording exact observation windows and gaps (store only sanitized summaries, metrics, and citations; never save raw conversations, credentials, cookies, or `.private` figures inside public Skill source). Classify every piece of evidence as one of:
- `exact` (recalculable named official export, file, hash, or machine log—never estimate tokens from character counts or sum incompatible Chat and Codex exports);
- `user-reported` (retaining original measurement context);
- `phase-estimate` (stating assumptions and error bounds);
- `behavioral-evidence-score` (windowed behavioral judgment, not an exact meter);
- `unverifiable` (insufficient current evidence).

Score from scratch across at least 11 non-overlapping dimensions:
1. Decisiveness; 2. Error correction & response speed; 3. Learning speed & cross-domain transfer; 4. Driver-agent sync & recalibration; 5. Product definition & architecture; 6. Acceptance evidence & delivery; 7. Token economy; 8. Portfolio & sustainability;
9. **Depth of thinking**: problem layering, causal chains, counterexamples, and view revision across societal, product, planning, and technical discussions (distinct from learning speed);
10. **Upstream architecture**: designing or adapting architectures, extracting invariants, defining downstream contracts, and codifying workflows (distinct from general comprehension);
11. **Innovation**: adapting projects, upgrading existing components, cross-domain synthesis, and turning references into verifiable new structures or experiences (never measured by novel naming or unfinished starts).

Record stable `dimensionId`, `confidence`, `scoringMethod`, citations, and score or unscored reason per dimension; report project attainment separately across six gates (`definition / implementation / automated verification / build & packaging / human acceptance / publication`).

## 2. History Verification and Comparable Deltas

Verify local chain integrity before reading prior entries (halt and report corruption on hash mismatches, index drift, broken links, or missing rubric mappings rather than silently restarting):

```bash
node <skill-root>/scripts/validate-mirror-record.mjs --root <照镜子履历根目录>
```

Follow [mirror-record.schema.json](references/mirror-record.schema.json): keep prior entries read-only; supply dimension mappings whenever `rubricVersion` changes; compute `delta` only when rubric, meaning, and scoring method match with numeric scores on both sides (use `unscored` / “同维度，暂无可比数值” if either side lacks a score, and “量表变化，不直接比较” when merged, retired, or rescaled).

## 3. Dual Single-Source Outputs and Transactional Save

Emit two outputs from the same structured record by default (never hardcoding user-specific defaults; default `coreDimensionIds` cover decisiveness, error correction, learning speed, and driver-agent sync):
1. **Standalone Markdown text assessment**: inline in the reply (for “只要文字评估 / 导出文字评估表单”, run [render-text-assessment.mjs](scripts/render-text-assessment.mjs) or emit one continuous Markdown document without forcing the HTML dashboard), covering upfront conclusion, evidence boundaries, full network, four core capabilities, token economy, six project gates, trajectory, comparable deltas, next-stage actions, and final judgment (“judgment / evidence / limitations / next step” per major capability).
2. **Seven-chapter interactive dashboard ([vibe-code-growth-report.html](assets/vibe-code-growth-report.html))**: concise overview, capability network, four core capabilities, token economy, project attainment, history, and conclusions—using compact cockpit styling with full-hit-area keyboard-accessible native `button` nodes, clean re-render on reopen, full dimension/evidence tables, and text-export controls.

In-page export buttons create portable copies only; authoritative local saves must run the exclusive-lock transaction script (staging `assessment.md` + SHA-256s before atomically updating `index.json` and `latest.json`; recover interrupted transactions via [history-recovery.md](references/history-recovery.md) and re-run `validate-mirror-record.mjs` afterward):

```bash
node "<skill-root>/scripts/save-mirror-record.mjs" \
  --root "<照镜子履历根目录>" \
  --record "<当前评估草稿.json>" \
  --template "<skill-root>/assets/vibe-code-growth-report.html"
```

Return: observation window and gaps, full network and four core judgments, six-gate attainment and token economy, trajectory and comparable deltas, output paths, automated vs pending gates, and one actionable next instruction.
