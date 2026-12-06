# Card Fields, Scoped Pieces, and Release Blurbs

## Contents

1. Classic card fields
2. Greetings
3. Small in-card creative pieces
4. Dialogue samples and plot guidance
5. CoT vs narrative prose
6. Default prose style and prompt hygiene
7. Accurate titles and release descriptions

## 1. Classic card fields

In new projects, leave the six classic prompt fields empty by default and store character, world, and rule prose in the bound worldbook while keeping card metadata (`name`, `creator`, `character_version`, `tags`):

| Field key | SillyTavern UI location |
|---|---|
| `description` | Character Description |
| `personality` | Advanced Definitions → Personality summary |
| `scenario` | Advanced Definitions → Scenario |
| `mes_example` | Advanced Definitions → Examples of dialogue |
| `system_prompt` | Advanced Definitions → Prompt Overrides → Main Prompt |
| `post_history_instructions` | Advanced Definitions → Prompt Overrides → Post-History Instructions |

If a card specifically needs one of these fields, document why and verify it does not duplicate worldbook or preset instructions. When maintaining an existing card, inspect what each populated field currently does and leave active fields intact unless migration is authorized.

## 2. Greetings

Every finished card requires a usable greeting and a substantive bound worldbook ([card-types-and-runtime-dependencies.md](card-types-and-runtime-dependencies.md)). State the immediate setting, point of view, actionable options or constraints, and only the initialization markers required by the chosen opening strategy.

Keep `alternate_greetings` distinct in starting situation while consistent with shared lore; verify hidden `stat_data` per branch on `mvu_zod` and `hybrid` cards. UI-only openings must still provide the selected interactive entry and its intended starting conditions. Follow [player-profile-and-agency.md](player-profile-and-agency.md) on `{{user}}` background and portrayal boundaries (restricting `{{user}}` writing or acting only when explicitly requested), and apply [opening-strategies.md](opening-strategies.md) directly when tone is clear.

## 3. Small in-card creative pieces

Requests for a single prop, room vignette, event hook, or relationship beat can be completed directly without running a whole-card interview:

| Piece | Useful focus |
|---|---|
| Prop / item | Distinguishing detail and practical use conditions |
| Venue vignette | Current atmosphere and immediate interaction hooks |
| Event beat | Trigger condition, consequences, and player choices |
| Relationship note | Current footing and the shift being depicted |

For example, if an author asks for the storage spirit tool *Twenty-Four Moonlit Bridges* from *Douluo Dalu 1* (or a handwritten seasonal flower-care card for a corner florist), state its appearance, slot capacity, and restriction against storing living creatures cleanly without inventing an unrequested auction or crafting subsystem. Keep chat drafts distinct from committed worldbook files unless file writes are requested; check Chinese prose against [natural Chinese review](../../rewrite-natural-prose/references/natural-chinese-review.md) and [GPT / Gemini checklists](../../rewrite-natural-prose/references/model-checklists.md).

## 4. Dialogue samples and plot guidance

Place character voice samples inside their worldbook profile rather than `mes_example`, demonstrating cadence and attitude without pre-scripting future plot outcomes. Optional action menus may use full sendable lines or brief prompts depending on card style; route non-character route/cost mechanics to [world-mechanics-and-scenarios.md](world-mechanics-and-scenarios.md).

## 5. CoT vs narrative prose

Custom CoT is an author-written decision checklist, separate from character narration:
- In-character inner monologue visible to the player is narrative prose, not proof of system reasoning.
- Keep step labels, candidate scores, and state checks out of visible story output unless an explicit summary badge is part of the card's design.
- Keep card-specific CoT limited to card-local awareness checks, edge cases, and output rules rather than copying a full preset CoT.
- Pure-text cards can use custom CoT without MVU, schemas, or scripts ([cot-design-and-authoring.md](cot-design-and-authoring.md)).

## 6. Default prose style and prompt hygiene

- **Default prose standard**: write worldbook and card rules in **concise** (fluent, complete expression in the fewest words without counting token quotas), **objective** (facts, observable behavior, and rule limits without subjective commentary), and **natural** (unforced) modern standard language; strip filler modifiers, stock clichés, and hollow summarizing tails. Avoid dialect or archaic diction unless grounded in a character's voice corpus or requested by the author.
- **One subject per entry and overlap boundaries**: give each worldbook entry a single clear subject without unnecessary `X and Y` compound titles. Deduplicate overlapping rules across sibling entries, CoT, and variable prompts, while preserving intentional baseline overlap between blue cast/world overviews and green detail profiles.
- **Clean bodies without budget fixation**: keep developer changelogs, TODOs, and purely decorative Markdown wrappers out of model-facing entries; rely on clean blue/green split and concise prose rather than calculating or reporting token budgets during routine authoring.

## 7. Accurate titles and release descriptions

Base card titles, blurbs, and tags on implemented, verified content: `title -> playable premise -> accurate tags and host requirements`. Mark planned expansions as planned rather than shipped features.

For example, when a *Douluo Dalu 1* card implements Holy Spirit Village awakening and Noding Academy chapters while an interactive continent map UI is still only an idea:

> “从圣魂村武魂觉醒起步，收录诺丁学院求学日常与猎魂森林首次猎魂篇章（含武魂魂环与多轴关系变量追踪；可视化大陆地图尚在规划中，当前版本未内置）。
> 标签：斗罗大陆、角色扮演、MVU 变量卡。”

Do not advertise an interactive map, auto-rollback, or live-tested status without matching evidence; if only design notes exist, label the post as a design preview instead of a playable release. Drafting release copy never uploads or publishes files on its own.
