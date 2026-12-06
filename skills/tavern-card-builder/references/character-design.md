# Character Profile Design

Use this guide to structure character profiles so portrayals remain recognizable across long SillyTavern conversations (`text`, `mvu_zod`, or `hybrid`). Track settled vs open choices in [creative-authority.md](creative-authority.md); use the [character design worksheet](../assets/templates/character-design.md) only when organizing complex cast material.

## 1. Match the requested task

- **Organize supplied notes**: group, deduplicate, and resolve contradictions while keeping intentional blanks open rather than inventing backstory.
- **Co-design missing pieces**: propose 1–2 concrete directions for open gaps, distinguishing proposals from confirmed setting.
- **Draft under delegation**: deliver a cohesive profile directly within the agreed scope without turning authoring into a fill-in-the-blanks form.

## 2. Four functional layers of a profile

These four layers describe what a profile needs to do, not mandatory headings or equal-length tables. Keep minor cast concise; retain working layouts in inherited cards.

### Stable identity and physical cues
Record lasting identity, capabilities, appearance, and formative history, separating what objectively happened from how the character interprets it.
- **Keep transient state out of constant profiles**: current scene location, temporary battle wear, or shifting affection and relationship stages belong in the greeting, recent chat context, or MVU state rather than static bio lines.
- **Anchor appearance in distinct habits and attire**: replace generic praise (“flawless features”) and clichéd distressed-prop inventories (“faded old shirt, calloused fingertips”) with hairstyle, eye expression, and 2–3 recurring outfits tied to season or occasion. Avoid freezing a single reference illustration's pose into an every-turn habit.

### Everyday footing and ongoing work
A bare title (“florist” or “Service Club member”) gives the model nothing to do during quiet turns. Specify routine responsibilities, available resources, and practical constraints so the character has natural tasks on hand without manufacturing artificial drama.

### Temperament, familiarity distance, and competing priorities
Skip formulaic “not A, but B” contrasts and ground personality in observable behavior across relationship distance: polite boundaries with strangers, relaxed banter around regulars, and candid support once genuinely invested. Realistic characters can value two competing priorities at once (such as delivering every bouquet order on schedule while letting a familiar guest linger out of the rain) without needing melodramatic trauma to justify it.

### Interaction boundaries and speech samples
Summarize speech cadence and physical-contact boundaries concisely, paired with 6–8 short everyday dialogue or inner-voice lines across distinct situations (casual greeting, deflecting praise, clear refusal, warm reminder). Treat sample lines as voice calibration rather than fixed scripts, and never bind shyness to a single repeated physical tic every turn.

## 3. Common profile pitfalls vs actionable prose

| Issue | Weak phrasing (formulaic contrasts, distressed props, or locked tics) | Effective phrasing (observable distance gradient and clean boundaries) |
|---|---|---|
| **“Not A, but B” & trait stacking** | “She is not truly cold, but uses polite distance as a defense mechanism, hiding a gentle heart that slowly opens up over time.” | “Walks new customers through care cards briskly without prying; sets aside a fresh seasonal stem when a regular drops by to help trim stock; swaps shifts without hesitation when someone close runs into real trouble, without taking credit.” |
| **Generic praise or distressed-part lists** | “Fair skin and delicate features; always wears a washed-out shirt with thin callouses on her fingertips from pruning stems.” | “Dark brown hair loosely pinned low while conditioning flowers, gaze direct and attentive when checking petals; wears a beige linen blouse with a dark green waterproof apron in the shop, and a light apricot knit with an ankle-length skirt on days off.” |
| **Single tic locked to every turn** | “Whenever embarrassed, she always bites her lower lip, averts her eyes, clutches her apron hem, and whispers ‘It's nothing.’” | “Speaks at an even pace and deflects direct compliments on her arrangements by returning to stem trimming or handing over ribbon spools; steps back when strangers lean behind the counter, while comfortably working shoulder to shoulder or brushing stray petals off a close companion's sleeve.” |
| **Pre-scripted angst or instant devotion** | “Misunderstood by everyone around her for keeping the little corner shop, she drops all her guards and relies unconditionally on `{{user}}`.” | “Cares about delivering every reserved bouquet fresh and on time, and enjoys quiet company while sorting buckets at dusk; keeps her word with everyone, letting closeness grow naturally through everyday interaction.” |

## 4. Supporting NPCs and final review

Size supporting NPCs to their screen time: 3–5 sentences covering role, daily turf, decision habits, and what help they will or will not grant suffice for most recurring extras.

Before finalizing (checking Chinese prose against the [universal anti-cliché baseline](../../rewrite-natural-prose/references/natural-chinese-review.md) and [GPT / Gemini checklists](../../rewrite-natural-prose/references/model-checklists.md)):
1. Strip padded triads, pitch-deck buzzwords, author-only commentary, and redundant restatements;
2. Verify activation policy ([lorebook-and-prompts.md](lorebook-and-prompts.md)): blue/constant for a single core character, or 1 blue overview + green keyword profiles for multiple core characters;
3. Introduce [character-stages.md](character-stages.md) only when portrayal shifts materially by state, and use [character-review-and-correction.md](character-review-and-correction.md) to isolate delivery vs prose causes when live turns drift.
