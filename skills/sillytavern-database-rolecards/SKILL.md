---
name: sillytavern-database-rolecards
description: >-
  Design and validate structured in-card data models for SillyTavern rolecards,
  including table schemas, stable record keys, MVU message-floor storage, field
  bindings, deterministic migrations, and status-bar or control-center consumers.
  Use when a rolecard behaves like a small database application or needs schema and
  migration fixtures across normal multi-floor conversations. Do not introduce an
  external SQL service or claim same-floor compatibility without real-host evidence.
---

# SillyTavern Database Rolecards

For source-backed novel/work/fan-creation libraries, web/image references, and Markdown/JSONL/SQLite research exports, use `$build-work-library`. This skill owns structured in-card MVU / message-floor multi-table state models and their consumers.

<!-- tw-guidance-entry:begin -->
## Shared communication

Apply [TW plain-language and guidance rules](../consult-tavernweave-library/references/communication-and-guidance.md): explain terms on first use, keep the user-selected 新人/入门/熟练/老手 level, and still explain needed changes and bugs at every level. Soul and prose modes never disable this baseline.
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## Plugin runtime

When this Skill runs through a plugin, cloud host, or remote machine, read [the plugin execution contract](../consult-tavernweave-library/references/plugin-runtime.md) at entry and apply its host, tool, and persistence checks before host-specific commands. Keep this Skill's scope, authorization, and acceptance gates.
<!-- tw-plugin-runtime-entry:end -->

Keep `scripts/schema.js` (Zod), `[InitVar]`, and `state-cases.json` as the single source of truth—never force authors to hand-write duplicate proprietary JSON schemas (`model.json` / `bindings.json`) that SillyTavern does not consume.

## 1. Storage route and API boundaries

Support standard `multi-floor` state stored in message-floor `stat_data`. Keep experimental same-floor database routes marked `DBR-C8-UNVERIFIED` without silent scope fallbacks.

- Read [rolecard-data-model.md](references/rolecard-data-model.md) for table keys, dynamic records (`z.record`), and idempotent migration patterns, and [floor-and-ui-binding.md](references/floor-and-ui-binding.md) before wiring scripts, prompts, status bars, or control centers.
- Trace worldbook state consumers via [worldbook-target-state-contract.md](references/worldbook-target-state-contract.md) without introducing a second schema.
- Verify exact runtime calls (`getVariables`, `updateVariablesWith`, `Mvu.getMvuData`, and lifecycle events) via `$sillytavern-api-reference`, favoring leaf-scoped incremental updates over whole-object replacement.

## 2. Single-source Zod modeling, migrations, and consumer ownership

1. **Single-source Zod schema and fixtures**: follow [variable-systems.md](../tavern-card-builder/references/variable-systems.md)—agree on top-level domain blocks first, define complete value schemas in `scripts/schema.js` even when `[InitVar]` starts with `{}` or `[]`, and verify initial, boundary, and cross-field `.refine(...)` states in `state-cases.json`.
2. **Idempotent migrations**: when upgrading an existing card's table layout, ensure migrations are deterministic and idempotent (`migrate(migrate(x)) === migrate(x)`), preserve unknown extension fields, and require explicit author confirmation before any destructive field removal.
3. **Single writer per field**: assign one writer owner per field path in each phase (MVU patch updater vs deterministic helper script), keeping worldbook EJS and status bars strictly read-only. Route UI work to `$sillytavern-embedded-ui` and card packaging to `$sillytavern-card-pipeline`.

## 3. Open live-host checks and resources

Offline Zod checks do not prove new-chat initialization, message editing, swiping, chat switching, or reload persistence in SillyTavern; keep those checks open for live verification.

- [rolecard-data-model.md](references/rolecard-data-model.md): multi-table record keys and idempotent migration patterns.
- [floor-and-ui-binding.md](references/floor-and-ui-binding.md): MVU floor storage and UI refresh lifecycle.
- [worldbook-target-state-contract.md](references/worldbook-target-state-contract.md): read-only worldbook consumer completeness rules.
