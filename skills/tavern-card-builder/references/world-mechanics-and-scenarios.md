# World Laws, Directed Story Acts, and Divergence Flow

Using the long-form AI RP card *Douluo Dalu 1* (*Soul Land 1*) as a concrete example, this guide shows how to manage multi-chapter progression with a directed act graph, `剧情.定幕` (current act anchor), and `剧情.分歧` (divergences), while maintaining a strict one-way boundary between MVU state updates and read-only worldbook EJS. Whole-card worldbuilding lives in [worldbuilding-design.md](worldbuilding-design.md), entry splitting and activation belong to `$worldbook-design-and-writing`, and state contracts live in [variable-systems.md](variable-systems.md).

## 1. World Laws and Player Agency in AI RP

In SillyTavern roleplay, world laws exist to ground narrative stakes and character choices—**never turn conversation into a parser game that deducts rations, potions, or ferry tickets on every step**:
- **Enforce core power-system boundaries**: for example, in *Douluo Dalu 1*, a Spirit Scholar below bottleneck rank 10 cannot absorb a spirit ring, and a Spirit Grandmaster entering the Star Dou Great Forest core region alone faces an overwhelming gap against ten-thousand-year spirit beasts. Present authentic in-world consequences or alternative routes rather than fabricating ungrounded power-ups.
- **Keep route agency with the player**: long-form canon cards support following canon arcs, rewriting major outcomes mid-story, or roaming freely off-script by recording actual play history in `剧情.定幕` and `剧情.分歧` instead of railroading a fixed plot outline.

## 2. Act Progression, Divergences, and Free-Roam Contract

Long-form story cards maintain `{ 篇, 幕, 进展: "展开" | "高潮", 走向: "原作" | "改写" | "原创" }` inside `剧情.定幕` (or `null` in pure free-roam sandbox play):

| Turn situation | MVU update settlement | Narrative & downstream effect |
|---|---|---|
| Everyday interaction or buildup within the current act | Keep `篇` and `幕` unchanged; shift `进展` from `"展开"` to `"高潮"` when conflict peaks | Continue the active act naturally without spoiling downstream outcomes |
| Current act's closing milestone settled | Advance to the next act in the same chapter, or follow a declared directed edge to Act `1` of a reachable next chapter (resetting `进展` to `"展开"`) | Acts advance forward along valid edges without backward regression or ungrounded multi-chapter skips |
| Major outcome diverges from canon | Insert a record in `剧情.分歧` (noting act, change from canon, and downstream impact) and set `走向` to `"改写"` | Subsequent scenes honor the recorded divergence rather than snapping back to canon |
| Player leaves the main storyline to roam independently | Set `走向` to `"原创"`, holding `篇` and `幕` at the departure anchor | Play original adventures freely; switch `走向` back to `"改写"` if rejoining a reachable main-story act later |
| Pure free-roam sandbox mode (`定幕: null`) | Keep `定幕: null`; update only time, location, relationships, and `剧情.事件` | Canon chapter outlines remain inactive while the continent runs as an open sandbox |

## 3. Directed Chapter Graph and Stable Node IDs

Chapter nodes and transition edges use stable ASCII/pinyin IDs; display titles and UI coordinates (`view`) remain presentation metadata only. Optional highlight chapters (such as `icefire`, the Ice and Fire Yin Yang Well arc) can either be entered from `soto` or bypassed directly toward `tournament` without forcing unplayed side arcs.

The bounded JSON fixture below is used by static unit tests (not a SillyTavern import file):

<!-- tw-world-mechanics-fixture:begin -->
```json
{
  "nodes": [
    {"id":"noding","name":"诺丁求学篇","acts":2,"view":[0,0]},
    {"id":"shrek","name":"史莱克入学篇","acts":2,"view":[1,0]},
    {"id":"soto","name":"索托大斗魂场篇","acts":2,"view":[2,0]},
    {"id":"icefire","name":"冰火两仪眼篇","acts":2,"view":[3,1]},
    {"id":"tournament","name":"魂师精英大赛篇","acts":3,"view":[4,0]}
  ],
  "edges": [
    {"id":"edge-noding-shrek","from":"noding","fromAct":2,"to":"shrek","toAct":1},
    {"id":"edge-shrek-soto","from":"shrek","fromAct":2,"to":"soto","toAct":1},
    {"id":"edge-soto-icefire","from":"soto","fromAct":2,"to":"icefire","toAct":1},
    {"id":"edge-soto-tournament","from":"soto","fromAct":2,"to":"tournament","toAct":1},
    {"id":"edge-icefire-tournament","from":"icefire","fromAct":2,"to":"tournament","toAct":1}
  ],
  "courses": ["原作","改写","原创"],
  "progress": ["展开","高潮"],
  "initial": {
    "location":"斗罗大陆·天斗帝国·诺丁城·诺丁学院",
    "act":{"chapter":"noding","act":1,"progress":"展开","course":"原作"},
    "divergences":{}
  }
}
```
<!-- tw-world-mechanics-fixture:end -->

Renaming display titles, adjusting `view` coordinates, or reordering arrays preserves save compatibility and route reachability because transitions bind to stable `id` values.

## 4. Strict One-Way Boundary: State Updates Belong to MVU, Never Scan Chat Prose in EJS

Worldbook loading and state transitions follow a strict one-way data flow:
1. **All state transitions belong to MVU updates**: whether the player arrived at a new location (`世界.地点`), which characters are present (`角色.*.在场`), whether combat is active (`剧情.战斗状态`), and whether `剧情.定幕` advances or shifts course are **all written into `stat_data` by the end-of-turn MVU variable update based on settled turn facts**.
2. **Never scan chat prose inside worldbook EJS**: conditional or story-arc worldbook entries are **strictly read-only consumers of `stat_data`** (for example, checking `stat_data.剧情?.定幕?.篇 === "tournament"`). **Never read or regex-scan chat messages inside worldbook EJS to guess whether the player traveled to Spirit City or entered the Tournament arc.**
3. **Keyword recall is not a state transition**: casually mentioning “Star Dou Core Region” or “Sea God Island” in dialogue may recall the green location entry for conversation, while `世界.地点` and `剧情.定幕` remain unchanged until an actual arrival or milestone settles.

## 5. Boundary Check Table

| Input condition | Expected settlement |
|---|---|
| In `noding` Act 1; Dorm 7 check-in and apprenticeship milestone settle this turn | Advance `定幕` to `noding` Act 2 (`进展: "展开"`) |
| At the end of `soto` Act 2; player skips Dugu Bo's side arc and prepares directly for the qualifiers | Follow the declared edge directly to `tournament` Act 1 without forcing `icefire` |
| In `noding` Act 1; attempt to jump straight to `tournament` Act 1 or regress to Act 0 | Block invalid skip and regression; retain prior `定幕` |
| In `icefire` Act 2; player alters how immortal herbs are distributed | Record in `divergences` (`剧情.分歧`) and switch `走向` to `"改写"` |
| Player leaves the academy to train solo in the Far North | Set `走向` to `"原创"`, holding `chapter` and `act` at the departure anchor |
| Free-roam sandbox (`act: null`); dialogue mentions the Continental Spirit Academy Tournament | Keep `act: null`; worldbook does not inject Tournament plot scripts |

Bundled unit tests verify directed chapter reachability, act invariants, and negative cases on this synthetic fixture only; live SillyTavern floor storage and prompt delivery remain separate runtime checks.
