---
name: worldbook-design-and-writing
description: Plan, split, merge, review, and write SillyTavern worldbooks independently of whole-card creation. Jointly design scene information needs, native or template loading, entry bodies, conditions, exceptions, knowledge boundaries, and paired configuration. Use for standalone worldbook work, semantic-preserving entry rewrites, and native/template/partial-mix choices. Keep character design, exact APIs, state writers, real-runtime validation, and packaging with their existing owners.
---

# Worldbook Design and Writing

<!-- tw-guidance-entry:begin -->
## Shared communication

Apply [TW plain-language and guidance rules](../consult-tavernweave-library/references/communication-and-guidance.md): explain terms on first use, keep the user-selected 新人/入门/熟练/老手 level, and still explain needed changes and bugs at every level. Soul and prose modes never disable this baseline.
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## Plugin runtime

When this Skill runs through a plugin, cloud host, or remote machine, read [the plugin execution contract](../consult-tavernweave-library/references/plugin-runtime.md) at entry and apply its host, tool, and persistence checks before host-specific commands. Keep this Skill's scope, authorization, and acceptance gates.
<!-- tw-plugin-runtime-entry:end -->

Define what the receiving model needs to decide in a scene, then choose the simplest loading mechanism that delivers that information reliably. Give each entry one dedicated subject with a direct title (avoid `X and Y` compound titles unless genuinely inseparable); avoid slicing setting notes into fixed-length chunks or introducing template controllers before native activation falls short, and **do not calculate, ask about, or report token budgets during routine worldbook planning and writing**.

## Entry by task

- **Outline a new card's worldbook:** present an editable [first-card outline](references/first-card-outline.md) in chat. For variable cards, list the four-entry state suite first (`[InitVar]` disabled by default; `变量列表`, `[mvu_update]变量更新规则`, and `[mvu_update]变量输出格式` constant and enabled), followed by cast, world, and optional story episodes. For medium or large cards run `python "<skill-root>/scripts/outline.py"` (or draw the same Mermaid/text tree when no terminal is available). Discussing or approving an outline does not authorize file writes; wait for explicit build instructions before creating project files.
- **Draft or refine entry prose:** read [writing-contracts.md](references/writing-contracts.md). Default to concise, objective, natural modern prose free of filler modifiers, clichés, and summarizing pep-talk tails (avoiding dialect or archaic diction unless grounded in character voice samples or requested by the author), while preserving scope, modal strength, useful negations, awareness boundaries, and template syntax. Prose-only edits require no world-scale interview or whole-card export.
- **Split entries and select loading:** read [planning-and-loading.md](references/planning-and-loading.md). Confirm 小型 / 中型 / 大型 scope only for new designs or structural rewrites; reuse settled choices. Keep effective keyword `scan_depth` at `2` (separate from `@D` prompt injection depth) and disable native recursive scanning in both directions.
- **Review an existing worldbook:** stay read-only. Distinguish verified source defects from missing materials and unverified host behavior, without forcing legacy cards into new-project defaults.
- **Compare wording or position sensitivity:** optionally use [behavioral-validation.md](references/behavioral-validation.md) and [research-sources.md](references/research-sources.md) without making entry-level trials mandatory or running model calls unasked.

Before writing files, invoke `$consult-tavernweave-library` to load A0 and the relevant guides. When entry matching, template evaluation, and request assembly need clarification, read [SillyTavern runtime foundations](../consult-tavernweave-library/references/sillytavern-runtime-foundations.md).

## Workflow

1. **Separate goals from candidate mechanisms:** distinguish hard requirements (“split every faction into its own entry”) from tentative preferences (“maybe use EJS everywhere”), and verify host capabilities directly.
2. **One subject per entry, with intentional overview overlap:** keep ordinary rules and their active exceptions in the same entry whenever omitting the exception would cause a wrong scene decision. Keep sibling entries free of duplicate lore, while preserving necessary baseline overlap between constant (`blue`) cast/world overviews and keyword (`green`) detail entries so unactivated cast members never go blank and activated profiles remain self-contained.
3. **Default to native loading:** use constant (`blue`) entries for always-needed shared context and keyword (`green`) entries for named cast, locations, and optional arcs. Introduce inline conditionals or explicit-read controllers only for state-dependent branches that native activation cannot express cleanly.
4. **Pair prose with configuration:** in new projects, store headerless Markdown in `worldbook/<group>/*.md` and entry metadata in `worldbook/manifest.json`; in existing cards, preserve stable IDs, `order`, and unknown fields.
5. **Separate verification layers:** report static checks, package round-trips, captured prompts, live model turns, and author sign-off distinctly. Concrete comparisons appear in [examples.md](references/examples.md).

## Ownership boundaries

| Scope | Owner |
|---|---|
| Whole-card planning, greetings, character profiles, and card-level delivery | [tavern-card-builder](../tavern-card-builder/SKILL.md) |
| Source extraction and canon/fanon provenance | [build-work-library](../build-work-library/SKILL.md) |
| Natural-prose polishing within semantic invariants | [rewrite-natural-prose](../rewrite-natural-prose/SKILL.md) |
| Exact SillyTavern / Prompt-Template version and disabled-entry read checks | [version verification](../sillytavern-api-reference/references/worldbook-version-verification.md) |
| Typed target registries, state scopes, and missing-value rules | [target/state contract](../sillytavern-database-rolecards/references/worldbook-target-state-contract.md) |
| On-demand large-card multi-controller deduplication and performance audits (skip in routine authoring) | [output budget](../sillytavern-rolecard-performance/references/worldbook-output-budget.md) |
| Isolated host probes and captured request payloads | [runtime checks](../sillytavern-runtime-debug/references/worldbook-isolated-runtime-checks.md) |
| Component updates, unpacking, and card export | [component update](../sillytavern-component-update/SKILL.md), [card pipeline](../sillytavern-card-pipeline/SKILL.md) |

Worldbook selection and template evaluation are read-only consumers and do not mutate persistent state.
