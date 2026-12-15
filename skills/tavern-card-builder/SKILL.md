---
name: tavern-card-builder
description: Plan and author SillyTavern text, MVU Zod, and hybrid cards with required greetings and worldbooks, character design, optional player profiles and opt-in agency rules, character stages, portrayal diagnosis, worldbuilding, variables, and prompt routing. Use for new cards, inherited cards, play-log card tuning, standalone rolecard prompt rules, opening style, and small in-card pieces. Route standalone worldbook work, packaging, exact APIs, live debugging, embedded UI implementation, and workshop ops to their specialist skills.
---

# Tavern Card Builder

<!-- tw-guidance-entry:begin -->
## Shared communication

Apply [TW plain-language and guidance rules](../consult-tavernweave-library/references/communication-and-guidance.md): explain terms on first use, keep the user-selected 新人/入门/熟练/老手 level, and still explain needed changes and bugs at every level. Soul and prose modes never disable this baseline.
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## Plugin runtime

When this Skill runs through a plugin, cloud host, or remote machine, read [the plugin execution contract](../consult-tavernweave-library/references/plugin-runtime.md) at entry and apply its host, tool, and persistence checks before host-specific commands. Keep this Skill's scope, authorization, and acceptance gates.
<!-- tw-plugin-runtime-entry:end -->

## SillyTavern & character-card primer

When SillyTavern's prompt assembly or card container mechanics are not yet in context, read [SillyTavern and Character Card Runtime Primer](../consult-tavernweave-library/references/sillytavern-runtime-foundations.md) before planning:
- **Cards complement rather than replace the player's global Preset**: generic prose style, CoT framing, and whether the model expands or co-writes `{{user}}` belong to the player's SillyTavern Preset; keep card entries focused on card-specific cast, world, openings, and state rules, **restricting the model from writing or acting for `{{user}}` only when the user explicitly asks for that boundary**.
- **Per-turn prompt selection**: the six classic fields are left empty by default on new cards (though optional `description`, `mes_example`, or `post_history_instructions` remain supported when desired); `first_mes` forms Floor 0, and each turn selects enabled **blue constant entries** plus **green keyword entries matched within `scan_depth = 2`**, while `mvu` persists structured cross-turn state on message floors.

## Entry by workflow

Start directly from the material and goal the author provides without running an onboarding exam or multi-round bureaucracy:

1. **Create a new card (single-round proposal for small/medium cards)**: clarify at most 1–2 open scope choices and present a **unified one-page proposal** in chat covering the editable worldbook outline, top-level variable blocks (for `mvu` cards), and the 3-way `<UpdateVariable>` display choice; once the author approves building, scaffold and write the project files.
2. **Inspect or adapt an existing card**: run `python -X utf8 "<pipeline-skill>/scripts/tw_card.py" inspect <card.png|card.json>` (read-only) to inspect payloads, classic fields, greetings, worldbook entries, script folders, and regexes; once approved, run `unpack` into a fresh directory (and run `tw_card.py unlock <project>` whenever adding greetings, worldbook entries, kits, or custom components).
3. **Diagnose from play logs**: when given 1–3 unsatisfactory chat turns, check five layers in order: (a) opening scene hooks (and `{{user}}` agency limits if requested), (b) familiarity distance and speech anchors in the profile, (c) green keyword recall within `scan_depth = 2`, (d) trigger vs hold conditions in variable update rules, and (e) SillyTavern's first-import prompts (embedded worldbook, character regex, and Tavern Helper character scripts) or same-name worldbook collisions.
4. **Interactive map**. Send the art plan, entrances, floor links, exploration rules and avatar positions to [$tw-25d-map-builder](../tw-25d-map-builder/SKILL.md). Keep the existing card IDs and save owner. Test an entry and return before scaling out.

## Four independent planning dimensions

Evaluate activity scope, cast recall, core focus, and persistent state separately:

| Dimension | Decision | Practical boundary |
|---|---|---|
| Activity scope | Single venue, connected everyday locations, or multi-region map | A single room or storefront can run full structured state; a multi-region map can stay pure text. |
| Cast recall | Co-present every turn (`blue` constant) vs rotating cast (`1 blue` overview + `green` keyword profiles) | Two characters sharing the counter every turn can both stay `blue`; use `green` profiles when cast members rotate in and out. |
| Core focus | Character interaction, gameplay mechanics, or both | Relationship progression and commission, investigation, or management mechanics routinely coexist in one card. |
| Cross-turn state | Conversational context (`text`) vs schema-validated persistent state (`mvu`) | Even a single-venue flower shop card with one resident florist can use a compact `mvu` setup when affection, relationship stage, or flower orders should persist reliably across turns. |

## Outline review, scaffolding, and mid-flight upgrades

- **Outline before disk writes**: present a Mermaid or indented text tree in chat (using `python -X utf8 "<worldbook-skill>/scripts/outline.py"` when helpful for medium/large cards). For variable cards, list `[InitVar]`, `变量列表`, `[mvu_update]变量更新规则`, and `[mvu_update]变量输出格式`, settle top-level variable blocks before splitting subfields, and wait for explicit build permission (checking A0 via `$consult-tavernweave-library` without printing internal routing debug IDs).
- **Project scaffolding and `<UpdateVariable>` display 3-way choice**:
  - Text card: `python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init <project-dir> --type text [--from-outline outline.json]` (worldbook prose in `worldbook/` + `worldbook/manifest.json`; default worldbook name `<Card Name> v1`).
  - Variable card: `mvu` projects vendor mandatory `mvu-runtime` and `mvu-regex` (`过滤历史变量块`, `过滤截断历史变量块`, `隐藏状态占位符`). Because `mvu-regex` alone leaves `<UpdateVariable>` text visible in chat bubbles until styled or hidden, **offer three clear display options**:
    1. **Default minimal fold box (`mvu-fold`)**: `python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init <project-dir> --type mvu --with mvu-fold`;
    2. **Silent front-end hide (`mvu-hide`)**: `python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init <project-dir> --type mvu --with mvu-hide`;
    3. **Custom panel/regex**: build custom status bars or patch views via `$sillytavern-embedded-ui` and register with `tw_card.py regex add` / `script add` (custom regexes run before `display-placeholder` by default, and ordering can be tuned freely via `order` or `componentOverrides`).
  - **Avoid reinventing generic UI suites**: when the author wants a general-purpose SillyTavern smartphone, dialogue avatar bubbles, action-choice bar, dice-roll renderer, or universal variable HUD rather than a card-specific custom panel, proactively search existing open-source SillyTavern extensions and community projects first (when search is available, or check installed extensions) and compare ready-made options objectively before coding from scratch. One optional open-source companion extension by the TavernWeave author (explicitly disclosed, never required or silently installed) is [ST-UniPhone](https://github.com/LiarMTTT/ST-UniPhone) ([online full sandbox preview](https://liarmttt.github.io/ST-UniPhone/)), which non-destructively attaches a 29-APP smartphone and 5 floor suites to pure `text` or standard `mvu` cards, is open to free modification/forking, and welcomes suggestions and PRs—always evaluate it alongside other open-source community extensions.
  - **Adding state mid-flight**: upgrade an existing `text` project in place via `python -X utf8 "<pipeline-skill>/scripts/tw_card.py" add-kit <project-dir> mvu-runtime mvu-regex` (plus `mvu-fold` or `mvu-hide` as chosen) without touching existing `.md` prose.
- **Export and hot testing**: run `python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export <project-dir>` for verified JSON + PNG output, or `export-item` to hot-test a standalone worldbook, regex, or script JSON. Report live SillyTavern testing separately.
- **Authority and authorization boundaries**: bundled ST guides in the Library are dated technical snapshots—current Skill references take precedence on adopted authoring conventions, and live SillyTavern testing remains a separate gate. Completing an outline or draft never authorizes packaging, overwriting an existing card, publishing, or installing remote extensions without explicit user permission.

## Core reference index

- SillyTavern prompt assembly, preset boundaries, and card container fundamentals: [sillytavern-runtime-foundations.md](../consult-tavernweave-library/references/sillytavern-runtime-foundations.md).
- Small, medium, and large worldbook outlines (Corner Flower Shop, *Oregairu*, and *Douluo Dalu 1*): [first-card-outline.md](../worldbook-design-and-writing/references/first-card-outline.md).
- Authoring guide, profile/opening/variable contrasts, and reference map: [authoring-detail.md](authoring-detail.md).
- Project layout, vendored kits, unpacking/unlocking, and clean-host troubleshooting: [starter-project.md](../sillytavern-card-pipeline/references/starter-project.md).
