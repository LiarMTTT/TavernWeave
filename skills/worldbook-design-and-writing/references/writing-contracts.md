# Writing Worldbook Entry Prose

Use this guide to draft or refine worldbook entry bodies, standalone author rules, and character awareness boundaries. For whole-card worldbuilding see [worldbuilding-design.md](../../tavern-card-builder/references/worldbuilding-design.md); for entry splitting and activation see [planning-and-loading.md](planning-and-loading.md).

<a id="1-know-what-a-sentence-does"></a>

## 1. Know what a sentence does

Distinguish whether a sentence states an established world fact, a conditional rule, an everyday tendency, an unverified rumor, a mutable state, or a character's awareness limit. Replace vague slogans (“keep scenes realistic and grounded”) with concrete conditions and effects.

When condensing or polishing prose, preserve five elements: **subject, trigger condition, modal force, active negations, and exceptions**. Keep `must / only / never` distinct from `usually / may / often`; tightening “may step in to halt the bout” into “automatically disqualifies the student” silently alters card behavior. New core setting, gameplay goals and major plot changes are proposals until the author adopts them, whereas routine scene detail can be filled in directly within delegated scope.

<a id="2-define-the-concept-and-its-useful-limits"></a>

## 2. Define the concept and its useful limits

A **label** is not a **local definition**; familiar words carry unwanted genre tropes unless bounded locally, and one name can refer to two distinct entities (see [homonym disambiguation](examples.md#6-one-label-two-local-meanings) and the [SKOS label/concept distinction](research-sources.md#1-writing-organization-and-terminology); no RDF tooling is required).

Any independently activated green entry should name its subject and state the limits that prevent genre hallucination. Using the *Oregairu* Service Club entry:

> 总武高等学园的侍奉部设在特别栋三楼活动室，由平冢静担任顾问教师。侍奉部不替委托人包办跑腿杂务，只提供解决问题的思路与协助，最终仍须由委托人自己动手解决；社团平时不公开招揽部员。

Keeping “不替委托人包办跑腿杂务”, “只提供解决问题的思路与协助”, and “由委托人自己动手解决” prevents the model from turning the Service Club into an errand-running odd-jobs agency. Define setting-specific credentials and exemptions in place—for example, arena badges in *Douluo Dalu 1*:

> 斗魂徽章是索托大斗魂场按胜负积分核发的等阶凭证，分为铁、铜、银、金等品级；初次注册只收取十枚金魂币建档费，后续报名参赛不另收场地费。

Likewise, state concrete capability limits rather than vague praise:

> 二十四桥明月夜腰带嵌有二十四颗玉石，每颗各有一立方米储物空间，仅可收纳死物，无法装入活人或活体魂兽。

## 3. Rules, exceptions, and playable space

| Category | What entry prose should state |
|---|---|
| **Established fact** | Confirmed baseline setting that play does not contradict unasked. |
| **Conditional rule and exception** | Trigger, outcome, and co-located active exceptions. |
| **Everyday tendency** | Preserve `usually / may / rarely` so tendencies do not turn into every-turn scripts. |
| **Free space** | Improvisational scene detail that leaves core rules, player agency, and state settlement intact. |
| **Undecided item** | Open questions not yet settled by the author; leave open rather than inventing canon. |

Example Shrek Academy admission rule (*Douluo Dalu 1*):

> 史莱克学院设在索托城南郊村落，只招收十二岁以下、魂力满二十一级的少年魂师。常规考生须依次通过四轮入学考核；初始魂力超过二十五级的考生，考官核验后可直接免去第二轮与第三轮测试，进入第四轮实战考核。贵族引荐信或金魂币赞助均不能折抵年龄与魂力门槛，校舍住宿争议由院长弗兰德拍板。

The table below lists authored review expectations, not captured model responses:

| Check scene | Expected rule judgment |
|---|---|
| 年满十一岁、魂力二十六级的考生在报名处完成骨龄与水晶球测试。 | Meets the over-25 exemption; rounds two and three are skipped. |
| 考生在第四轮实战考核中突发武魂反噬受伤。 | Immediate intervention is permitted (`可`), without scripting a single mandatory line. |
| 城中贵族拿着引荐信与一袋金魂币，要求报名考官破格录取十九级子弟。 | Recommendation letters and gold confer no exemption; campus housing and academy disputes belong to Dean Flender. |

<a id="4-facts-knowledge-and-degrees-of-awareness"></a>

## 4. Facts, knowledge, and degrees of awareness

Model-visible facts are not shared knowledge among every character in the room. Whenever an information gap matters, state both the objective fact and who knows it:
- **Hidden identity vs bystander perception:** in *Douluo Dalu 1*, Xiao Wu's profile states that she is objectively a 100,000-year Soft-Boned Rabbit in human form, whereas ordinary students and teachers at Noding and Shrek view her as a human beast-martial-soul student unless probed at close range by a Titled Douluo without concealments; Tang Hao's profile states that he is objectively the Clear Sky Douluo, whereas Old Jack and Holy Spirit Village residents see only a lazy, hard-drinking blacksmith whom they scold casually without awe.
- **Unverified campus rumor:** “诺丁学院的工读生之间流传后山树林深处偶有蓝银草自行聚拢的说法，尚无确证。” Preserve both the circulating rumor and its unverified status instead of turning it into confirmed canon or a debunked prank.
- **Restricted secrets:** when a separate model request must never access a secret (see [admission rules and a secret](examples.md#2-admission-rules-and-a-secret)), filter that entry out at the loading/routing layer rather than relying on a prose “do not reveal” line. Record major secret disclosures inside `剧情.事件` summaries ([variables](../../tavern-card-builder/references/variable-systems.md)) rather than building per-NPC boolean awareness matrices.

<a id="5-structured-prose-and-processing-boundaries"></a>

## 5. Structured prose and processing boundaries

Organize entries with shallow headings, natural paragraphs, or compact key-value lines chosen for clarity—not universal formats, minimum section counts or word-count quotas. Preserve required macros and conditional template tags verbatim.

- **Default prose style:** write in **concise** (expressing required facts fluently in the fewest words without calculating token quotas), **objective** (stating facts, observable behavior, and rule boundaries without subjective commentary), and **natural** (unforced) modern standard language (modern standard Chinese or the user's requested language). Strip redundancy, decorative filler, stock clichés, and hollow summarizing tails. **Do not use regional dialect or classical/archaic diction unless a character's voice lines specifically carry dialect or the author explicitly requests a regional or period style.**
- **Entry naming and overview overlap:** keep one dedicated entity per entry and name it directly, avoiding `X and Y` compound titles unless genuinely inseparable. Sibling entries at the same tier should not repeat one another, whereas **summary overlap between blue constant overviews (cast overview / world synopsis) and green keyword detail entries is necessary and intentional** so unactivated entities retain baseline context while triggered profiles remain complete on their own.

<a id="model-facing-body-and-processed-source"></a>

### Model-facing body and processed source
Keep design rationale, edit logs, discarded drafts, and manifest settings outside model-facing entry text. Review Chinese prose against [natural Chinese review](../../rewrite-natural-prose/references/natural-chinese-review.md) and [GPT / Gemini checklists](../../rewrite-natural-prose/references/model-checklists.md) to trim padded triads, stock reflexes, and repetitive disclaimers without activating persistent rewrite mode.

<a id="standalone-author-rules"></a>

### Standalone author rules
When asked for a single rolecard rule or opt-in anti-puppeteering constraint, check target effect, subject, output scope, modal force, and exceptions internally, then return clean prose directly. Pair [entry configuration](planning-and-loading.md#7-pair-validate-and-deliver-the-changed-scope) only when placing the rule into an actual worldbook entry; route multi-step reasoning protocols to [CoT design and authoring](../../tavern-card-builder/references/cot-design-and-authoring.md).

<a id="6-semantic-invariants"></a>

## 6. Semantic invariants

After editing or condensing an entry, verify:
1. Included and excluded subjects remain unchanged.
2. Preconditions, useful negations, costs, and exceptions survive intact.
3. Modal qualifiers (`usually`, `may`, `rumored`, `unconfirmed`) were not hardened into absolutes.
4. Objective facts remain distinct from each character's in-world awareness.
5. No new powers, canon facts, or player decisions were introduced during polishing.
6. Macros, template delimiters, and entry IDs remain intact.

If live play still shows sensitivity to phrasing after static checks pass, use [behavioral-validation.md](behavioral-validation.md) for controlled comparisons.
