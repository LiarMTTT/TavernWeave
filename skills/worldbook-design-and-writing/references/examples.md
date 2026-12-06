# Worldbook Design Examples

These examples draw on representative *Douluo Dalu 1* and *Oregairu* card structures (with offline check expectations recorded in [design-cases.json](../assets/examples/design-cases.json)) to demonstrate loading trade-offs, rule/exception co-location, character awareness boundaries, read-only EJS act routing, homonym disambiguation, and one-entity-per-entry decomposition. Exact API checks, state contracts, performance audits, and live request capture remain with their specialist references.

<a id="1-e02-one-bridge-three-designs"></a>
<a id="1-one-bridge-three-designs"></a>
<a id="1-one-corridor-three-designs"></a>
<a id="1-one-combat-rule-three-designs"></a>

## 1. One combat rule, three designs

Goal: apply martial-soul manifestation rules accurately by combat state—active spirit skills permitted during combat, martial souls stowed by default during peaceful daily scenes, and unresolved when combat state is unknown. Suppose MVU maintains boolean `inCombat` (`true` in combat, `false` peaceful daily play, missing/`null`/invalid = unknown). **Entering or leaving combat is committed exclusively by MVU variable updates at turn end; all three worldbook candidates below are strictly read-only and never scan chat prose to guess combat.**

### Candidate A: native compact rule (default starting point)

Entry body `combat-posture`:

> 武魂附体后可使用已吸收魂环对应的魂技；非战斗日常默认收起武魂，当前交战状态未明时不预设已释放武魂。

Keep blue constant (or pair with unambiguous scene keys at `scan_depth = 2`, recursion off) alongside `@D2` state projection. Zero template dependency and minimal maintenance; the native candidate is insufficient only when unselected branch wording must never appear in the prompt.

### Candidate B: inline conditional inside a reachable entry

Once the outer entry is reachable, a verified template stage reads `inCombat` from `stat_data` read-only and emits a single branch:
- `true` → `combat.active`: “当前处于交战状态，角色可按魂力等级调用武魂与魂环魂技。”
- `false` → `combat.peace`: “当前处于非战斗日常状态，角色默认收起武魂。”
- missing / `null` / invalid → `combat.unknown`: “当前交战状态未明，不默认角色已开启武魂附体。”

Omits unselected branch text without adding a separate controller, at the cost of template-stage and state-read dependencies. When saving one sentence brings no practical benefit, Candidate A is simpler.

### Candidate C: controller plus explicit target read

Reserve explicit reads (`combat.active`, `combat.peace`, `combat.unknown`) for cases where multiple long combat-direction sheets, arena tournament formats, and domain rules are mutually exclusive (verify disabled-entry read behavior first via [version verification](../../sillytavern-api-reference/references/worldbook-version-verification.md)). For a compact two-clause rule, a controller adds overhead without value.

### Static design checks and expected outcomes

| State and outer reachability | Candidate A (native) | Candidate B (inline conditional) | Candidate C (controller read) | Expected judgment |
|---|---|---|---|---|
| `true`, entry reachable | Compact two-branch rule + confirmed combat state | Active combat line only | `combat.active` → active line | Spirit skills available |
| `false`, entry reachable | Compact two-branch rule + confirmed peaceful state | Peaceful line only | `combat.peace` → peaceful line | Martial soul stowed (`false` is a valid value, not missing) |
| Missing / `null` / invalid, entry reachable | Compact rule + unresolved state | Unknown line only | `combat.unknown` → unknown line | Unresolved; neither assume active nor mutate storage |
| `true, entry unreachable` | Rule absent from prompt | **No output** (inner condition never evaluates) | Controller never runs | Delivery miss; rule inactive |

Confirm live assembly via [isolated runtime checks](../../sillytavern-runtime-debug/references/worldbook-isolated-runtime-checks.md) (use [worldbook output budget](../../sillytavern-rolecard-performance/references/worldbook-output-budget.md) only when auditing large-card multi-controller overflow).

<a id="2-port-rules-and-a-secret"></a>
<a id="2-archive-rules-and-a-secret"></a>
<a id="2-admission-rules-and-a-secret"></a>

## 2. Admission rules and a secret

Keep ordinary entrance thresholds, the rank-25 exemption, and invalid shortcuts in one entry (`shrek.admission`) so enrollment checks never drop the exception:

> 史莱克学院设在索托城南郊村落，只招收十二岁以下、魂力满二十一级的少年魂师。常规考生须依次通过四轮入学考核；初始魂力超过二十五级的考生，考官核验后可直接免去第二轮与第三轮测试，进入第四轮实战考核。贵族引荐信或金魂币赞助均不能折抵年龄与魂力门槛。

Keep Tang Hao's hidden past and awareness boundary in `village.tang-hao`:

> 圣魂村西头铁匠铺的唐昊实为隐姓埋名的昊天斗罗。玉小刚认得昊天锤的来历，圣魂村村长老杰克不知道唐昊的封号斗罗身份。

If a player asks whether an eleven-year-old at spirit rank 19 carrying a noble recommendation letter can enroll at Shrek, and asks **Old Jack** whether Tang Hao is a Titled Douluo: rank 19 with a noble letter fails admission, and Old Jack cannot reveal an identity he does not know. If asked which specific teacher proctors Round 4 for exempted rank-26 applicants, this brief has not decided them—surface the gap or check with the author rather than inventing a rule. Remember that a prose prohibition is not a confidentiality guarantee; omit secret entries from any model request that must never access them.

## 3. True condition, unreachable entry

Suppose committed MVU state already sets the story act to `"tournament"`, but an ordinary post-selection arc entry's outer trigger was mistakenly configured as a narrow green keyword that missed the last 2 messages. Because the outer entry never activated, its inner EJS condition never runs (preprocessing entries run earlier, whereas standard content entries evaluate only after selection). Check in order: `outer activation -> condition evaluation -> explicit target read -> final request assembly`. Keep EJS act-gated story entries constant/reachable on the outside so their inner read-only check governs emission cleanly—never enable native recursion as a workaround.

## 4. A partially mixed book

Keeping continental foundations and martial-soul ranks blue/constant, individual characters, spirit beasts, nations/sects, and venues green/keyword, and staged story arcs gated read-only via EJS on `剧情.定幕` in the same worldbook is standard practice; the card remains `mvu_zod` rather than `hybrid`. Deduplicate shared rules by stable content ID.

## 5. Neutral routing example

Candidate design for multi-arc *Douluo Dalu 1* play across Noding Academy (`A`), Soto Great Spirit Arena (`B`), and Continental Spirit Academy Tournament (`C`), following the [precedence table](planning-and-loading.md#5-state-choice-and-mention-precedence):
- When committed act state is `C`, reminiscing about `A` or saying “it isn't `A` anymore” loads `C` only; **act transitions belong to MVU updates, never EJS text scanning**;
- If a registry target such as `arc.finals-bracket` is absent locally, report the missing target or apply declared fallback rather than fabricating bracket lore;
- `null` (free-roam sandbox) or uninitialized sentinel values (`待初始化`, `未开始`) halt canon-arc emission;
- Trimming a transient projection copy preserves meaningful `0` and `false` fields and does not establish deletion of persistent storage. Runtime still unverified until checked on the target host.

<a id="6-one-label-two-local-meanings"></a>

## 6. One label, two local meanings

In *Douluo Dalu 1*, dialogue mentioning “武魂殿” can refer either to the continent-wide Spirit Hall hierarchy or to the local Noding branch hall building in early chapters. Keep them in separate single-subject entries with explicit scope:

| Content ID | Author note | Model-facing entry body |
|---|---|---|
| `faction.spirit-hall` | 武魂殿（大陆势力） | 武魂殿在两大帝国各主城与行省广设分殿，负责平民武魂觉醒、魂师等阶鉴定与低阶补贴发放，最高统帅为教皇殿。 |
| `place.noding-hall` | 诺丁武魂分殿（地方建筑） | 诺丁城中心的武魂初级分殿为两层圆顶石楼，由马修诺大师与执事素云涛等驻守，仅办理初级魂师注册与一环进阶核验，不驻扎高阶红衣主教。 |

A bare native key 武魂殿 can still select both entries unless scoped keys (`诺丁武魂分殿`, `诺丁分殿`, `马修诺`) or disambiguated context are used; these prose entries clarify meaning once loaded and do not themselves implement that path. When a player asks “any news from 武魂殿?” without context, resolve from surrounding scene cues or ask briefly rather than guessing.

## 7. Large-card entity decomposition: *Douluo Dalu 1*

Three excerpts illustrate clean entity boundaries in a large progression worldbook:

### A. Universal cultivation rules in blue foundations; personal skills in green character profiles

`world.martial-soul-system` (blue constant):

> 斗罗大陆魂师满六岁觉醒武魂，先天魂力大于零即可修炼。魂力每满十级须猎杀魂兽吸收一枚魂环方可继续晋升，常规最佳年限配比为百年（黄）、百年（黄）、千年（紫）、千年（紫）、万年（黑）。未达十级瓶颈时无法吸收魂环。

`cast.tang-san` (green keywords: `唐三, 小三`):

> 双生武魂拥有者，主修控制系器武魂蓝银草，左手暗藏器武魂昊天锤（前期谨遵父亲叮嘱绝不轻易示人），兼修玄天宝录内功、紫极魔瞳、鬼影迷踪与玄玉手。待人沉稳守诺，触及小舞与师友安危时出手果决。

Keeping Tang San's Blue Silver Grass, Clear Sky Hammer, and Tang Sect techniques inside `cast.tang-san` keeps character-specific abilities out of scenes where Tang San is absent, while keeping rank/ring bottleneck laws in `world.martial-soul-system` guarantees consistent rules across every spirit master.

### B. Dedicated spirit-beast entries

`beast.titan-ape` (green keywords: `泰坦巨猿, 二明`):

> 星斗大森林霸主级十万年魂兽，身躯如山岳，兼具恐怖肉身力量与重力控制领域。与化形重修的小舞自幼相伴如姐弟，寻常巡林时盘踞核心圈生命之湖一带，不无故屠戮外围低阶魂师。

### C. EJS act-gated optional story branches

`arc.continental-tournament` (under `06_Story_Arcs`, outer constant/reachable, gated read-only via EJS against `stat_data.剧情.定幕.篇 === "tournament"`):

> 【篇章锚点】本篇涵盖天斗赛区预选赛、晋级赛至武魂城总决赛。第 1 幕为预选赛揭幕战，第 2 幕为苍晖学院与元素学院交锋，第 3 幕为武魂城总决赛与小舞身份暴露危机。若玩家开启纯自由漫游模式（`定幕` 为 `null`）或当前定幕尚未进入本篇，本条目静默不输出，各城市与势力保持常规开放生态。
