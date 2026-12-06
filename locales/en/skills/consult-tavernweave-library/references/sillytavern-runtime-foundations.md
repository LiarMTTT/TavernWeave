# SillyTavern and Character Card Runtime Primer

A concise architectural primer for models and authors planning character cards, worldbooks, and state systems in SillyTavern. Skip sections already covered in context; text-only cards need only Sections 1 and 2.

## 1. Four Independent Layers: Preset, Card Container, Worldbook, and Extensions

SillyTavern is a local chat and prompt-orchestration host rather than a language model: each turn it selects active context, assembles one prompt payload, calls the model API, and renders the reply across four distinct layers:

| Layer | Core responsibility | Card-planning boundary (avoiding cross-layer conflicts) |
| --- | --- | --- |
| **Player's Global Preset** | Controls cross-card system prompts, prose style, Chain-of-Thought (CoT) framing, sampling parameters, and whether the model expands or co-writes `{{user}}` | **Never turn a character card into a shadow preset**: omit generic jailbreaks, universal prose lectures, and unrequested “never write/act for `{{user}}`” bans unless the author explicitly asks for them, so the card does not fight the player's preset |
| **Character Card Container (PNG / JSON)** | Portable single-card bundle carrying opening greetings, an embedded bound worldbook, and optional scoped regexes and Tavern Helper scripts | Leave the six classic fields (`description`, `personality`, `scenario`, `mes_example`, `system_prompt`, `post_history_instructions`) empty by default on new cards—they consume tokens unconditionally every turn—and store cast, world, and card-specific rules in the worldbook |
| **Worldbook (World Info / Lorebook)** | Dynamically selects entries via constant (`blue`) or keyword (`green`) rules and injects them at declared prompt positions | **The model never sees the whole worldbook file**: only entries activated and assembled into the current turn's request are visible to the model |
| **Scoped Regex & Tavern Helper Scripts** | Scoped regexes transform bubble HTML or model-bound text by stage; Tavern Helper scripts run inside browser iframes for MVU validation or status bars | Packaged regexes and scripts still require explicit player consent in SillyTavern's first-import modals before executing; `text` cards ship zero helper scripts |

## 2. How a Text-Only Turn Runs End to End (`text` Baseline)

Because language models have no built-in cross-turn database, every reply depends strictly on **the single prompt assembled for the current turn**:

1. **Floor 0 greeting**: opening a new chat places `first_mes` (or the selected `alternate_greetings` swipe) as Floor 0—a real assistant message both shown to the player and included in prompt history.
2. **Worldbook scan and selection**: when the player sends a message, SillyTavern gathers **enabled blue constant entries** (`constant: true`, selected without keyword matching while still governed by host flags and context limits—suited for shared rules, co-present protagonists, or ensemble cast overviews) plus **green keyword entries** (`constant: false`) whose `keys` match within the chat scan window (`scan_depth: 2` messages by default on new cards, with native recursion disabled in both directions to prevent cascade blowups). Baseline summary overlap between blue overviews and green detail profiles is intentional fallback design; in modern context windows, ordinary blue entries sit far below `world_info_budget` limits, so routine card authoring relies on clean blue/green splits and concise prose without calculating or reporting token budgets.
3. **Position and `@D` depth injection**: background cast and lore sit near the character definition block, while immediate state projections and output-format contracts use chat-relative injection positions (`@D2 -> @D1 -> @D0`, counting backward from the newest chat message so `@D0` sits closest to the end of the prompt).
4. **Generation and dual-track regexes**: on output, `markdownOnly` regexes style player-visible HTML bubbles without altering stored text, whereas `promptOnly` regexes strip verbose markup from future model-bound history.
5. **Next turn and context sliding**: as turns accumulate, older messages slide past the context budget. When conversational carry-over suffices, stay on a `text` card; capture live prompt/turn evidence via [E07 Isolated Observation](../../sillytavern-runtime-debug/references/worldbook-isolated-runtime-checks.md) (marking uncaptured runs as “runtime verification pending”).

## 3. Adding Optional Capabilities: MVU State, Templates, and Embedded UI

Add runtime extensions only when plain text and native keywords cannot support the intended loop ([text / mvu_zod / hybrid](../../tavern-card-builder/references/card-types-and-runtime-dependencies.md) classify whole-card runtimes independently of native vs templated worldbooks):

- **MVU structured state (`mvu` cards)**: persists story acts, abilities, items, or relationship stages across sliding context windows via a four-entry suite plus Zod validation: ① disabled `[InitVar]` seeds initial `stat_data` on Floor 0; ② `@D2 变量列表` projects current state into each prompt; ③ the model appends `<UpdateVariable><JSONPatch>` patches per `@D1 [mvu_update]变量更新规则` and `@D0 [mvu_update]变量输出格式`; ④ `mvu-runtime` + `scripts/schema.js` validate and store the new state on the message floor while `mvu-regex` strips historical patches (paired with optional `mvu-fold` folding, `mvu-hide` silent hiding, or custom status-bar UIs reading the latest floor). Details live in [Variable Systems](../../tavern-card-builder/references/variable-systems.md) and the [State Consumer Contract](../../sillytavern-database-rolecards/references/worldbook-target-state-contract.md).
- **Prompt templates (ST-Prompt-Template / EJS)**: evaluate committed `stat_data` conditions read-only at verified entry points to emit tailored lore (state transitions belong exclusively to MVU updates—never scan chat prose inside EJS to guess state); verify version-specific behavior via [E03 Version Verification](../../sillytavern-api-reference/references/worldbook-version-verification.md).
- **Embedded UI**: status bars, message pages (letters/forums), and setup wizards run in bounded containers or iframes. Local tab switches stay in UI state; buttons that mutate state or send real player messages must wire explicitly into host turn APIs per [Embedded UI](../../sillytavern-embedded-ui/SKILL.md).

## 4. Regeneration, Swipes, Edits, and Branch Rollback

Messages can hold multiple swipes, and players may regenerate, edit history, or branch earlier floors. State-bearing cards must keep scope explicit: floor-stored MVU `stat_data` naturally follows the active message branch, whereas chat-scoped or external state requires explicit reconciliation so stale patches never double-apply.

## 5. Bundled Guides and Specialist Owners

Consult dated library guides on demand without treating them as a substitute for target-host checks: [A2: Character Card Format](st-guides/A2_角色卡格式规范.md) covers containers; [A3: Worldbook Optimization](st-guides/A3_世界书优化.md) covers activation and placement budgets; [A4: Prompts and Presets](st-guides/A4_提示词与预设.md) covers prompt assembly; [A5: Rendering Pipeline and Macros](st-guides/A5_渲染管线与宏.md) separates display from prompt stages; [B1: Variable Update Rules](st-guides/B1_变量更新规则.md) covers state updates.

Verify exact signatures via [API Reference](../../sillytavern-api-reference/SKILL.md); multi-table schemas and migrations via [Database Rolecards](../../sillytavern-database-rolecards/SKILL.md); regex stage traces via [Render Regex Pipeline](../../sillytavern-render-regex-pipeline/SKILL.md); prompt deduplication and budgets via [Performance](../../sillytavern-rolecard-performance/references/worldbook-output-budget.md); and live host execution via [Runtime Debugging](../../sillytavern-runtime-debug/SKILL.md).
