# Tavern Card Authoring Reference Map

Consult this guide once the card's scope is settled, or jump directly to the relevant specialist reference below.

## 1. New-card defaults and source layout

- **Required foundation**: every playable card (`text`, `mvu_zod`, or `hybrid`) provides at least one usable greeting (prose, opening UI, or both) and a bound worldbook with substantive entries.
- **Classic six fields**: in new projects, keep `description`, `personality`, `scenario`, `mes_example`, `system_prompt`, and `post_history_instructions` empty unless the author requests otherwise; store character, world, and rule material in `worldbook/<group>/*.md` paired with `worldbook/manifest.json`. When editing an inherited card, leave active classic fields intact unless migration is authorized.
- **Native activation baseline**: single core character -> blue/constant profile; multiple core characters -> 1 blue/constant cast overview + green/keyword profiles per character (`scan_depth = 2`, recursion disabled in both directions).
- **Vendored kits**: mandatory kits (`mvu-runtime`, `mvu-regex`) and optional display kits (`mvu-fold` or `mvu-hide`) are copied into project `kits/` with SHA-256 locks so exports stay self-contained across machines.

## 2. Authoring sequence

1. **Draft worldbook entries first**: write shared baseline rules, cast profiles, and key venues before locking variable paths so field names reflect actual play needs.
2. **Add the variable contract (`mvu` only)**: agree on top-level domain blocks and keys first, then split subfields and configure disabled `[InitVar]` (single source of initial values), `变量列表` (`@D2`), `[mvu_update]变量更新规则` (`@D1`), `[mvu_update]变量输出格式` (`@D0`), and `scripts/schema.js` (`export function createSchema(z)` without duplicate `.default(...)` initial data); confirm whether to install `mvu-fold`, `mvu-hide`, or craft custom patch styling.
3. **Write greetings and custom UI**: ground `greetings/*.md` in a full situational introduction with a natural entry point for the player (adding explicit `{{user}}` portrayal restrictions only if requested); design any custom status bar or panel per card via `$sillytavern-embedded-ui`.
4. **Export and verify**: run `tw_card.py export` for offline JSON/PNG parity and Zod/regex checks; test clean-host SillyTavern import and multi-turn behavior separately.

## 3. On-demand specialist references

### Character and portrayal
- [character-design.md](references/character-design.md) — identity, everyday context, familiarity distance, speech samples, and profile contrasts.
- [player-profile-and-agency.md](references/player-profile-and-agency.md) — fictional `{{user}}` facts, opt-in portrayal limits, and intent vs character reaction.
- [character-stages.md](references/character-stages.md) — state-driven portrayal shifts and safe fallback when stage values are missing.
- [character-review-and-correction.md](references/character-review-and-correction.md) — isolating prompt-delivery, preset, and prose causes before patching a profile.
- [material-provenance.md](references/material-provenance.md) — canon/fanon tracking and source attribution.

### World, openings, and state
- [worldbuilding-design.md](references/worldbuilding-design.md) — whole-card world scope and consistency across openings and state.
- [world-mechanics-and-scenarios.md](references/world-mechanics-and-scenarios.md) — directed chapter/act progression, divergence tracking, and one-way MVU-to-EJS state boundaries.
- [lorebook-and-prompts.md](references/lorebook-and-prompts.md) — core-character activation, `[mvu_plot]` / `[mvu_update]` recipient routing, and conditional CoT modules.
- [opening-strategies.md](references/opening-strategies.md) — prose greetings, multi-greeting initial state, dynamic setup flows, and custom opening UIs.
- [card-writing.md](references/card-writing.md) — classic field mapping, small in-card pieces, and accurate release blurbs.
- [variable-systems.md](references/variable-systems.md) — field selection, the four-entry MVU suite, update/hold contrasts, and status-bar pointers.
- [cot-design-and-authoring.md](references/cot-design-and-authoring.md) — card-specific CoT increments and script vs model responsibilities.
- [memory-architecture.md](references/memory-architecture.md) — worldbook, MVU state, chat history, and summary boundaries.

### Legacy cards, runtime dependencies, and validation
- [card-types-and-runtime-dependencies.md](references/card-types-and-runtime-dependencies.md) — `text` / `mvu_zod` / `hybrid` classification and dependency classes.
- [retrofit-and-text-cards.md](references/retrofit-and-text-cards.md) — inherited-card continuation, derivative adaptation, and minimal MVU retrofits.
- [regex-and-runtime-requirements.md](references/regex-and-runtime-requirements.md) — regex stage idempotence, script lifecycles, and external API rules.
- [creative-authority.md](references/creative-authority.md) — tracking confirmed, proposed, open, and rejected creative decisions.
- [validation.md](references/validation.md) — static chain checks, artifact verification, live host checks, and handoff reporting.

## 4. Cross-skill handoffs

| Need | Skill |
|---|---|
| Standalone worldbook splitting, loading, and prose contracts | `$worldbook-design-and-writing` |
| Novel/wiki extraction into a structured reference library | `$build-work-library` |
| Exact SillyTavern / Tavern Helper / Prompt-Template signatures | `$sillytavern-api-reference` |
| Custom HTML status bars, control centers, or message pages | `$sillytavern-embedded-ui` |
| Regex stage tracing and dialect verification | `$sillytavern-render-regex-pipeline` |
| Project CLI (`tw_card.py`), packaging, and release gates | `$sillytavern-card-pipeline` |
| Live SillyTavern browser reproduction and request capture | `$sillytavern-runtime-debug` |
| Natural-prose cleanup on supplied passages | `$rewrite-natural-prose` |
