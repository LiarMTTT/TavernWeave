# Opening Strategies

## Contents

1. Fixed prose greetings: situational introduction and length baseline
2. Full situational greeting example and common pitfalls
3. Dynamic opening setup
4. Custom opening pages
5. Verification checklist

## 1. Fixed prose greetings: situational introduction and length baseline

Every playable card requires both a usable greeting and a substantive worldbook. In SillyTavern, Floor 0 (`first_mes`) simultaneously provides **situational introduction, scene immersion, and the length/prose-density baseline** that the model mirrors on subsequent turns.

Except in specialized minimalist formats, **a greeting should not be a terse one-liner**: use **2–4 coherent paragraphs** to establish time and place, unfold an ongoing scene with present characters in motion, and hand a natural participation opening to `{{user}}`. Keep `first_mes` and `alternate_greetings` consistent with shared lore and awareness boundaries; see [player-profile-and-agency.md](player-profile-and-agency.md) for `{{user}}` portrayal rules (adding explicit restrictions against writing or acting for `{{user}}` only when requested by the user).

### Applying style and scoped edits

- Draft a complete scene directly when tone and starting premise are clear; ask at most one concrete question with a recommendation when an unresolved choice changes the opening.
- When adapting pacing from a sample passage, extract paragraph rhythm and detail density without copying sample names, places, or plot details.
- Keep scoped edits localized, preserving macros and initialization markers. Keep style notes in author documentation rather than injecting permanent style lectures into worldbook entries. Check Chinese prose against the [universal anti-cliché baseline](../../rewrite-natural-prose/references/natural-chinese-review.md) and [GPT / Gemini checklists](../../rewrite-natural-prose/references/model-checklists.md), and route standalone passage polishing to `$rewrite-natural-prose`.

<a id="non-character-presentation-handoff"></a>

### Non-character environmental scene setting

When weaving starting conditions into an opening scene:
- **Embed world rules inside live action**: show rules through venue setup, ongoing tasks, and bystander reactions rather than reciting encyclopedia entries.
- **Disclosure rules**: (1) surface known preconditions or constraints before the player chooses without inventing unconfirmed canon or pre-deciding the player's move; (2) flashback framing does not alter chronological state initialization; (3) attribute rumors to their in-world speakers rather than stating them as verified fact.

### Initial state by card type

- **`text` cards**: include full greeting prose and agreed text cues only, with no MVU initialization blocks or helper scripts.
- **`mvu` cards**: store shared initial data once in the disabled `[InitVar]` worldbook entry. For a greeting that actually uses MVU state and differs across `alternate_greetings` (such as Holy Spirit Village Awakening vs Shrek Enrollment), attach the runtime's supported per-greeting initialization or branch patch, retain active initialization markers during export, and verify the stored state for every alternate greeting.
- **`hybrid` cards**: document which state owner initializes each field per greeting branch.

## 2. Full situational greeting example and common pitfalls

### Situational introduction example: *Douluo Dalu 1* — Holy Spirit Village Martial Soul Awakening

> 清晨的阳光穿过圣魂村中央那座木石小殿的高窗，落在地面六颗黑色圆石摆成的六芒星法阵上。一年一度的武魂觉醒日，村长老杰克一早便领着村里满六岁的八九个孩子候在殿外，时不时探头往门缝里张望，神色比孩子们还要拘谨几分。
>
> 殿内，来自诺丁城武魂分殿的执事素云涛刚收起附体的独狼武魂，青色微光顺着袖口散去。前面上阵的几个孩子陆续测出了锄头、镰刀和蓝银草，连半点魂力波动都没有，此刻正缩在墙根小声议论。队列靠后的角落里，身穿打补丁粗布短衣的唐三安静站着，目光一直落在黑石法阵与素云涛手里的蓝色水晶球上。
>
> 素云涛低头核对了一眼名册上剩下的名字，抬手朝排在唐三前头的 {{user}} 招了招：“下一个，站到六颗黑石中间来。不用害怕，闭上眼仔细感受身体里的动静，等金光浮起来的时候伸出右手。”

- **Why it works**: Paragraph 1 grounds the morning ceremony and Old Jack waiting outside without reciting continental lore; Paragraph 2 uses the earlier children's farm-tool awakenings and Tang San watching from the back of the line to establish the ritual naturally; Paragraph 3 hands the spotlight cleanly to `{{user}}` so stepping into the stone array, asking Su Yuntao a question, or speaking to Tang San all flow naturally.

### Common greeting pitfalls and fixes

| Issue | Weak pattern | Actionable fix |
|---|---|---|
| **Encyclopedia lore dump** | Opening with two paragraphs of empire history, Spirit Hall ranks, and character bios with no live scene. | Drop straight into an active moment in time and let surroundings, props, and present characters carry the context. |
| **Terse one-sentence stub** | Writing only “Today is Martial Soul Awakening day in Holy Spirit Village; Su Yuntao asks if you are ready,” starving immersion and training the model to reply in dry two-line stubs. | Develop 2–4 full paragraphs covering setting, present characters in motion, and atmosphere to anchor the card's prose density. |
| **Pre-scripting outcomes or chatbot menus** | Deciding what martial soul the player awakens and how they feel, or ending with “What do you do next? Choose 1/2/3” or forced cliffhanger noises. | Stop cleanly right as a character invites participation or an immediate threshold moment arrives (unless the card explicitly features an optional action bar). |

## 3. Dynamic opening setup

Use a setup flow only when players customize background details, martial-soul choices, or starting loadouts before play: keep draft selections in local UI state (zero persistent writes during preview) → assemble a confirmed first user message on submit → send through SillyTavern's normal message and MVU update pipeline. Do not call a low-level state replacement function to simulate initialization.

<a id="3-custom-opening-pages"></a>

## 4. Custom opening pages

Fixed multi-scene cards work cleanly with native `first_mes` and `alternate_greetings` swipes and need no custom HTML opening page. When an opening UI is used, keep the actual carrier in `first_mes` or the applicable `alternate_greetings` branch; a marker whose page never loads does not establish a usable greeting, and the player must be able to proceed via normal chat input or its declared controls.

Check player-visible content separately from model-visible content: the model does not see a page merely because the player sees it. Pass concise starting context to the model through the card's prompt path (this is not a second required prose greeting); Check the actual request to confirm delivery. A remote page should remain declarative; wizard submission needs validation, confirmation, snapshot, rollback, and safe retry. Route UI implementation to `$sillytavern-embedded-ui` and live host verification to `$sillytavern-runtime-debug`.

## 5. Verification checklist

- **Static check**: no leaked sample facts, substantive multi-paragraph scene framing, `{{user}}` portrayal boundaries match user requirements, and intact macros/initialization blocks.
- **Live host check**: swipe across `first_mes` and `alternate_greetings`, reload with F5, test fresh vs resumed chats, and confirm stored `stat_data` matches assembled prompt context (offline HTML previews do not close host verification).
