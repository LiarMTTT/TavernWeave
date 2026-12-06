# Removing Formulaic Phrasing and Writing Naturally (Universal Baseline)

This page defines the universal anti-cliché baseline shared across all LLM families. Pair it with [Model-Specific Anti-Cliché Checklists (GPT / Gemini)](model-checklists.md) when writing on or editing output from a specific model family.

## 1. Register Baseline and Natural Word Order

Write in the style and language requested by the user, defaulting to concise, objective, natural modern standard prose. In Chinese, follow natural word order and idiomatic collocations as events unfold: keep formal explanations clear and plain, and match dialogue to each speaker's identity and knowledge boundaries rather than flattening everyone into one voice.

Light editing preserves paragraph structure; structural revision may merge repeated points and reorder clauses. Let paragraph length vary naturally with information density without imposing fixed sentence counts or blanket word blacklists.

## 2. Four Universal Anti-Cliché Guardrails

1. **Eliminate sensory overload and stock physiological reflexes**
   - Narrate everyday scenes through concrete actions and dialogue; strip melodramatic bodily clichés and thriller-style atmosphere (`瞳孔微缩 / 呼吸一滞 / 指节泛白 / 喉结滚动 / 心脏漏跳半拍 / 嘴角勾起不易察觉的弧度 / 空气仿佛凝固 / 死一般的寂静 / 若有若无的气息`).
2. **Eliminate commentator narration and psychological-verdict tails**
   - Once an action or line of dialogue conveys the point, stop without appending omniscient subtext translations (`那声音很轻，却带着不容置疑的分量`, `看似随意的举动背后藏着防备`, `某种微妙的情绪悄然蔓延`) or routine paragraph-ending reflections and declarations of resolve.
3. **Eliminate pitch-deck jargon and register clashes**
   - In worldbooks and character profiles, avoid pseudo-analytic buzzwords (`底层逻辑 / 核心锚点 / 情绪阈值 / 社交假面 / 防御机制 / 反差张力`), empty support verbs (`进行 / 加以 / 予以`), compressed bureaucratic nouns (unpack `探病所得` as `在医院问到的情况`), stiff web-fiction abbreviations (`眸光微闪 / 肤白细腻 / 神情多半`), and abrupt northern colloquialisms mixed into standard written prose (`冷不丁 / 缓过劲 / 卡壳 / 打哈哈 / 翻篇`).
4. **Curb theatrical punctuation, mechanical frames, and staccato fragmentation**
   - Do not lean on dramatic dashes for theatrical pauses or reversals; avoid mechanical `不是 A，而是 B` contrasts, padded three-item parallelisms, long pre-nominal modifiers blocking the main verb, semicolon roll-calls across multi-character scenes, single-sentence staccato paragraphs, or cliffhanger hooks tacked onto ordinary endings (`就在这时门外突然传来……`).

## 3. Transitions, Information Placement, and Fact Preservation

When action order is clear, proceed without redundant connectives; when `计划 / 据说 / 通常` already scopes a statement, do not append a tautological negative clause. Return tacked-on background notes to the events they belong to, and keep author research notes out of model-facing story text.

Preserve facts and the conditions under which they hold, conveying character judgments and uncertainty accurately without turning plans into outcomes, guesses into settled facts, or inventing motives. Keep numbers, causality, substantive negations, and constraint strength exact.

Preserve required templates, quotations, and technical syntax—including code, macros, variable paths, EJS, regular expressions, IDs, and structural keys—unless explicitly asked to change them (see [Editing Scope](editing-guide.md)). Return the finished revision directly, noting only material ambiguities or trade-offs.
