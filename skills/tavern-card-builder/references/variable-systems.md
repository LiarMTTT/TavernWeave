# Variable Systems

## Contents

1. Card types and kit baseline
2. Top-down design: settle framework and top-level keys before subfields
3. Field contracts and schema completeness
4. Standard four-entry suite, single initial-value source, and depth order
5. Real-world update rules (*Douluo Dalu 1* adapted from proven AI RP patterns)
6. Cross-checks and `[mvu_update]` / `[mvu_plot]` routing
7. CoT and script boundaries
8. State projection, read-only worldbook EJS, and custom status bars
9. Maintenance, migration, and review cases

## 1. Card types and kit baseline

Classify cards per [card-types-and-runtime-dependencies.md](card-types-and-runtime-dependencies.md) into `text`, `mvu_zod` (configured as `mvu` in `card.json`), or `hybrid`. New variable cards use Zod-validated MVU:
- **Mandatory kits (vendored into `kits/` by default)**: `mvu-runtime` (MVU + Zod loader script) and `mvu-regex` (baseline cleanup regexes: `过滤历史变量块`, `过滤截断历史变量块`, and `隐藏状态占位符`).
- **Variable-patch display (3-way choice—explain default visibility)**: `mvu-regex` strips historical patches sent to the model and hides `<StatusPlaceHolderImpl/>`, leaving `<Analysis>` and `<JSONPatch>` text visible in chat bubbles until a display option is chosen. Offer three clear options:
  1. **`mvu-fold` (`--with mvu-fold`)**: minimal inline-styled collapsible `<details>` boxes;
  2. **`mvu-hide` (`--with mvu-hide`)**: silently hide `<UpdateVariable>` blocks on screen;
  3. **Custom panel/regex**: build custom UI via `$sillytavern-embedded-ui` (custom regexes run before `display-placeholder` by default, and order can be customized freely).
- **Custom status bars per card**: no generic stock status-bar shell is shipped; build custom status bars or panels per card through `$sillytavern-embedded-ui`.

Display-only regexes leave a `text` card as `text`; combining MVU, regexes, helper scripts, and a custom status bar remains `mvu_zod` unless a second independent persistent state store coexists (`hybrid`). When maintaining a legacy non-Zod MVU card, record its existing command dialect without altering saved chats unasked.

## 2. Top-down design: settle framework and top-level keys before subfields

Mirroring the worldbook outline workflow, variable design strictly follows a **two-step top-down sequence**—**never dump a nested JSON blob, `schema.js` code, or dozens of leaf fields before agreeing on the top-level framework**:

### Step 1: Confirm top-level domain blocks and top-level keys first
Present a concise tree of top-level blocks and keys in chat stating what each block tracks and excludes, and get author confirmation before expanding children:
- **Large progression/story card example (*Douluo Dalu 1*)**:
  - `世界` (`日期`, `时间`, hierarchical `地点`, `天气`)
  - `玩家` (`身份`, `武魂能力`, `物品`, `服装`, `身体状态`, optional active `力量状态`)
  - `角色` (dynamic `record` keyed by canonical character name: `在场`, `所在地`, `心情`, `对玩家关系`, optional `攻略线`)
  - `剧情` (`战斗状态`, `剧情进度`, `事件`, `约定`, `分歧`, `定幕`)
- **Small slice-of-life card example (Corner Flower Shop)**:
  - `日常环境` (`日期`, `时段`, `天气`)
  - `店主状态` (`心情`, `好感度`, `关系阶段`)
  - `花店记事` (`预订约定`)

### Step 2: Split subfields only after the top-level framework is approved
Verify four checks for each child field:
1. Does this value change dynamically during play and require persistence across sliding context windows?
2. Which consumer reads it (`@D2` projection, read-only worldbook EJS, script, or custom status bar)?
3. What concrete in-scene fact triggers an update, and when must it hold its prior value?
4. Can it be derived from existing fields rather than stored twice?

**Anti-bloat boundary**: keep static bios and lore in the worldbook; record major plot consequences and secret disclosures inside `剧情.事件` text summaries (noting what happened and who learned it, merging old completed entries past cap) rather than creating per-NPC boolean secret-awareness flags.

## 3. Field contracts and schema completeness

Specify field paths, types (`object` for fixed keys, `record` for dynamic maps such as `角色`, `武魂能力`, `事件`, `约定`, `分歧`), full enum sets, element schemas for empty arrays/records, and initial values (using [variable-design.md](../assets/templates/variable-design.md) when helpful). Empty `{}` or `[]` values in `[InitVar]` do not document inner item structure—declare complete child types in `scripts/schema.js`, use `"未明确"` for genuinely unknown non-empty strings, and keep unknown numbers/booleans as `null`.

## 4. Standard four-entry suite, single initial-value source, and depth order

New `mvu` projects use fixed `comment` names, routing prefixes, and injection depths (keep `[]` out of disk filenames and declare exact protocol names in `worldbook/manifest.json`):

| Role | Suggested file | Exported `comment` | Constant & enabled | Position & responsibility |
|---|---|---|---|---|
| `init` | `00-init-var.md` | `[InitVar]` | `constant: true`, **`enabled: false`** | **Single source of initial values**. Contains only the top-level JSON object for `stat_data` (no outer `stat_data` wrapper). |
| `projection` | `01-variable-list.md` | `变量列表` | `constant: true`, `enabled: true` | `position=4, @D2` (default, adjustable). Concise field descriptions + `<status_current_variables>\n{{format_message_variable::stat_data}}\n</status_current_variables>` (or a read-only EJS projection template folding off-scene characters), shared by plot and update models. |
| `rules` | `02-update-rules.md` | `[mvu_update]变量更新规则` | `constant: true`, `enabled: true` | `position=4, @D1`. Domain-grouped trigger evidence, hold conditions, and bounds; routed only to the updater in split-model mode. |
| `format` | `03-update-format.md` | `[mvu_update]变量输出格式` | `constant: true`, `enabled: true` | `position=4, @D0`. `<UpdateVariable>`, concise `<Analysis>`, and `<JSONPatch>` 4-op (`replace / delta / insert / remove`) contract. Underlying MVU recognizes `replace, delta, insert, add, remove, move`, whereas cards restrict model output to `replace / delta / insert / remove` and forbid `move` (which overwrites array targets on the pinned adapter). |

### Consistency rules

1. **Single initial-value source**: `scripts/schema.js` (`export function createSchema(z)`) validates types, enums, numeric bounds, and root-level cross-field `.refine(...)` invariants; omit `.default(...)` business data in `schema.js` and omit copied static JSON in `变量列表`.
2. **Alternate greetings (`alternate_greetings`) starting in different scenes**: `[InitVar]` holds the default greeting's initial `stat_data`. When an alternate greeting starts at a different time, location, or chapter act, append a branch-override `<UpdateVariable><JSONPatch>[...]</JSONPatch></UpdateVariable>` block at the end of that greeting file (using `replace` / `insert` relative to `[InitVar]`) so `stat_data` aligns cleanly when swiping Floor 0.
3. **State fixtures over hardcoded patch demos**: validate legal and boundary states in `state-cases.json` against real Zod rather than padding `[mvu_update]变量输出格式` with per-field dummy patches.

## 5. Real-world update rules (*Douluo Dalu 1* adapted from proven AI RP patterns)

Effective AI RP update rules emit **incremental leaf-only updates for facts already settled by turn end**:

1. **Hierarchical location as the sole `在场` anchor (`世界.地点` → `角色.*.在场`)**
   - Format `世界.地点` hierarchically (such as `"斗罗大陆·天斗帝国·诺丁城·诺丁学院七舍"` or `"斗罗大陆·星斗大森林·外围混合区"`), updating only upon confirmed arrival (flashbacks and dreams keep current real-world time and place). Evaluate each character's `在场: true / false` against `世界.地点`; when departing, set `在场: false` while retaining last confirmed `所在地` and `当前活动`.
2. **One-time character `insert` vs leaf-only updates (protecting folded off-scene data)**
   - Create a full `/角色/{canonicalName}` entry only when a recurring character appears for the first time and is absent from both on-scene and off-scene lists (aliases or disguises such as “唐银” or “雪清河” reuse the single canonical key);
   - For any existing character (including one returning to scene), **never overwrite `/角色/{name}` or `对玩家关系` with a whole object**—update only changed leaf paths (`/角色/小舞/在场`, `/角色/小舞/心情`); remove inconsequential departed passersby.
3. **Permanent spirit rings/skills vs transient `力量状态`**
   - Record lasting martial-soul growth per capability entry (such as `"兽武魂[柔骨兔] | [强攻近战] [二十九级大魂师] | 第一魂技：腰弓（百年）；第二魂技：魅惑（百年） | 先天满魂力 |"`), updating only upon awakening, rank breakthrough, completed ring absorption, or spirit-bone acquisition;
   - Track active combat manifestations in optional `力量状态` (`"武魂附体·八蛛矛展开"`, `"杀神领域展开"`), omitting it in normal daily scenes and removing it once stowed.
4. **Independent relationship axes decoupled from qualitative stage transitions**
   - Separate numeric axes (`好感度`, `信任度`, `亲密度`) from qualitative `关系`, `称呼`, and optional `攻略线: { 阶段: 陌生/戒备/相识/熟络/心动/告白/恋人, 契机: ... }`;
   - Adjust numeric axes only when concrete actions occur in-turn and are perceived by that character (minor beat `±1–3`, major shared trial `±4–8`, life-saving sacrifice or betrayal scaled to consequence); **advance qualitative `关系` or `攻略线.阶段` only on actual narrative milestones—never auto-promote based on numeric thresholds**.

| Pitfall | Weak rule (vague, premature, or destructive) | Actionable rule (fact-grounded, leaf-scoped, explicit hold) |
|---|---|---|
| **Chatting = free points & auto-promotion** | “Adjust affection reasonably every turn, and upgrade to Lovers automatically at 80.” | “Adjust perceived relationship axes only on concrete care, kept promises, or hurt; hold during small talk or off-screen mentions. Update `关系` and `攻略线.阶段` only on actual confession, sworn-kinship, or rupture events.” |
| **Counting plans as settled outcomes** | “Update spirit rings, promises, and gold coins whenever hunting or shopping is discussed.” | “Update `武魂能力` only after spirit-ring absorption finishes; log `剧情.约定` only once both sides explicitly agree, ignoring unanswered invitations or price checks.” |
| **Whole-object overwrite on return** | “Write a fresh `/角色/小舞` object whenever she re-enters the scene.” | “Never replace an existing character object; update leaf paths (`/角色/小舞/在场`, `所在地`, `心情`) individually so folded off-scene fields stay intact.” |

## 6. Cross-checks and `[mvu_update]` / `[mvu_plot]` routing

Before export, verify that `[InitVar]` passes `Schema.parse(...)`, repeated `Schema.parse(Schema.parse(x))` is idempotent, and paths match across `[InitVar]`, `schema.js`, update rules, `变量列表`, and any custom UI readers.

In runtimes supporting entry-name routing:
- **Unprefixed entries** (`变量列表`, shared cast/world context): sent in single-pass mode and to both plot and updater models in split mode; keep prose concise.
- **`[mvu_update]`**: sent only to the updater in split mode.
- **`[mvu_plot]`**: sent only to the plot model in split mode. Never combine both prefixes on one entry.

## 7. CoT and script boundaries

Custom CoT is independent of MVU ([cot-design-and-authoring.md](cot-design-and-authoring.md)). Keep semantic event and act-milestone judgment in MVU updates and deterministic formulas in scripts, assigning one normal writer per field path.

## 8. State projection, read-only worldbook EJS, and custom status bars

**One-way state ownership**: location changes, character presence, combat state, and `剧情.定幕` transitions belong exclusively to MVU variable updates. Worldbook EJS blocks ([target/state contract](../../sillytavern-database-rolecards/references/worldbook-target-state-contract.md)), [character stages](character-stages.md), and custom status bars ([status-bar design](../../sillytavern-embedded-ui/references/mvu-statusbar-design.md)) are **strictly read-only consumers** of `stat_data` (keeping `0`, `false`, `[]`, `null`, and missing values distinct)—**never scan chat prose inside worldbook EJS to infer state**. Route custom UI work to `$sillytavern-embedded-ui` and host API checks to `$sillytavern-api-reference`.

## 9. Maintenance, migration, and review cases

Cap growing records (`剧情.事件`, `约定`, `分歧`) via periodic summary archival, keep schema migrations idempotent while preserving unknown extension fields, and report static checks separately from live SillyTavern turn storage.

| Review scenario | Expected treatment |
|---|---|
| Pure-text card with a decorative regex status tail | Keep `text`; include zero Tavern Helper scripts or MVU kits |
| Single-room Corner Flower Shop tracking affection and bouquet orders | Use compact `mvu`: settle 3 top-level blocks first, pair `mvu-runtime` + `mvu-regex`, and ask whether to add `mvu-fold`, `mvu-hide`, or custom styling |
| Dialogue reminisces about Noding Academy during the Tournament arc | Hold current `世界.地点` and `剧情.定幕`; read-only EJS keeps emitting the Tournament arc |
| Empty initial record `{}` for `角色` or `剧情.事件` | Declare full value object/string schemas, required keys, and enums in `schema.js` |
| Alternate greetings starting in different chapters or locations | Verify stored `stat_data` matches each greeting branch after swiping |
