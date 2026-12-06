# From a One-Line Idea to an Editable Worldbook Outline

Align on structure with a one-page outline before drafting entries. Reuse any settled scale or card type; when open, offer concrete playable contrasts (for example, a single-venue corner flower shop card, a medium campus ensemble card like *Oregairu*, or a large multi-region progression epic like *Douluo Dalu 1*) and note that character rapport and state tracking often coexist.

## Present the card as a one-page tree

Show a Mermaid outline with concrete candidate entry titles in chat. Use an indented text tree when the diagram cannot be shown so the author can add, cut, or swap entries directly. Alongside the tree, state three items: the opening scene, the top-level state framework that must persist across turns, and any custom status bar or UI surface. Confirm the revised outline and permission to write before drafting entries one at a time (approving an outline settles structure; explicit build authorization is required before creating directories or files). Once world and cast structure settle, design variables top-down—agreeing on top-level domain blocks and keys before splitting subfields.

### 1. Small everyday variable card: Corner Flower Shop

Even when the entire card takes place in one corner flower shop with one resident florist, tracking affection, relationship stage, and bouquet reservations reliably across long conversations fits a compact `mvu` card (or omit `00_Variables` for a pure-text slice-of-life card):

```mermaid
flowchart TD
    R["Corner Flower Shop v1"]
    R --> V["00_Variables"]
    V --> I["[InitVar] · blue constant, disabled by default"]
    V --> L["变量列表 · blue constant, enabled @D2"]
    V --> U["[mvu_update]变量更新规则 · blue constant, enabled @D1"]
    V --> F["[mvu_update]变量输出格式 · blue constant, enabled @D0"]
    R --> C["01_Cast"]
    C --> H["Florist Lin Zhixia · blue constant"]
    R --> W["02_World"]
    W --> S["Flower Shop Routine · blue constant"]
    R -.-> P["03_Optional_Story · removable branch"]
    P --> O["Tanabata Flower Market · green keyword"]
```

- **Four-entry variable suite**: disabled `[InitVar]` holds initial date/time, affection, and relationship stage; `变量列表` projects `{{format_message_variable::stat_data}}`; `[mvu_update]变量更新规则` separates casual pleasantries (hold affection) from meaningful care, and casual price inquiries (hold promises) from confirmed pickup dates; `[mvu_update]变量输出格式` defines the `<UpdateVariable>` JSON Patch block.
- **Co-present cast**: if a part-time apprentice shares the counter every turn alongside the florist, both profiles can stay blue/constant without splitting into keyword entries.

### 2. Medium campus ensemble card: *My Teen Romantic Comedy SNAFU* (*Oregairu*)

Connected campus venues with a rotating cast can be outlined directly or generated via the outline script:

```sh
python "<worldbook-skill>/scripts/outline.py" --type variable --title "Oregairu Sobu High v1" --role "比企谷八幡" --role "雪之下雪乃" --role "由比滨结衣" --role "一色彩羽" --world "Campus Overview" "总武高等学园" --world "Venues" "侍奉部活动室" --world "Venues" "千叶站前商业街" --story "Optional Arcs" "文化祭执行委员会篇"
```

```mermaid
flowchart TD
    M["Oregairu Sobu High v1"]
    M --> MV["00_Variables"]
    MV --> MV1["[InitVar] · blue constant, disabled by default"]
    MV --> MV2["变量列表 · blue constant, enabled @D2"]
    MV --> MV3["[mvu_update]变量更新规则 · blue constant, enabled @D1"]
    MV --> MV4["[mvu_update]变量输出格式 · blue constant, enabled @D0"]
    M --> MC["01_Cast"]
    MC --> MC0["登场角色速览 · blue constant"]
    MC --> MC1["比企谷八幡 · green keyword"]
    MC --> MC2["雪之下雪乃 · green keyword"]
    MC --> MC3["由比滨结衣 · green keyword"]
    MC --> MC4["一色彩羽 · green keyword"]
    M --> MW["02_Venues"]
    MW --> MW0["总武高等学园 · blue constant"]
    MW --> MW1["侍奉部活动室 · green keyword"]
    MW --> MW2["千叶站前商业街 · green keyword"]
    M -.-> MS["03_Story_Branches · optional arcs"]
    MS --> MS1["文化祭执行委员会篇 · EJS act-gated"]
    MS --> MS2["京都修学旅行篇 · EJS act-gated"]
```

### 3. Large multi-region progression card: *Douluo Dalu 1*

Large worldbooks spanning continents, power systems, factions, spirit beasts, and multi-stage canon arcs split cleanly into **shared blue foundations + one green entry per entity (character, spirit beast, empire/sect, location) + EJS act-gated story branches**:

```mermaid
flowchart TD
    K["Douluo Dalu 1 v1"]
    K --> V["00_Variables"]
    V --> V1["[InitVar] · blue constant, disabled by default"]
    V --> V2["变量列表 · blue constant, enabled @D2"]
    V --> V3["[mvu_update]变量更新规则 · blue constant, enabled @D1"]
    V --> V4["[mvu_update]变量输出格式 · blue constant, enabled @D0"]
    K --> G["01_Foundations"]
    G --> G1["斗罗大陆世界概况 · blue constant"]
    G --> G2["武魂修炼体系 · blue constant"]
    G --> G3["登场角色速览 · blue constant"]
    K --> C["02_Characters"]
    C --> C1["唐三 · green keyword"]
    C --> C2["小舞 · green keyword"]
    C --> C3["戴沐白 · green keyword"]
    C --> C4["千仞雪 · green keyword"]
    K --> B["03_Spirit_Beasts"]
    B --> B1["泰坦巨猿 · green keyword"]
    B --> B2["人面魔蛛 · green keyword"]
    K --> F2["04_Nations_Sects"]
    F2 --> F2A["天斗帝国 · green keyword"]
    F2 --> F2B["武魂殿 · green keyword"]
    F2 --> F2C["七宝琉璃宗 · green keyword"]
    K --> W["05_Locations"]
    W --> W1["诺丁学院 · green keyword"]
    W --> W2["史莱克学院 · green keyword"]
    W --> W3["星斗大森林 · green keyword"]
    W --> W4["海神岛 · green keyword"]
    K -.-> S["06_Story_Arcs · EJS act-gated"]
    S --> S1["诺丁求学篇 · EJS reads act state"]
    S --> S2["索托大斗魂场篇 · EJS reads act state"]
    S --> S3["魂师精英大赛篇 · EJS reads act state"]
```

### Four structural principles

1. **One entity per entry; shared foundations stay blue, personal abilities stay with green entity entries.** Name every entry directly after a single character, spirit beast, state/sect, or location without unnecessary `X and Y` compound titles. Continental geography and universal martial-soul rank/ring rules apply everywhere and belong in `01_Foundations` (`blue`). Individual martial souls and spirit skills stay inside each character's `green` profile (`唐三`, `小舞`), and beast traits stay in `03_Spirit_Beasts`, rather than bloating global rules or fragmenting into one entry per skill.
2. **Ensemble cast pairs one constant overview with keyword profiles, preserving necessary summary overlap.** `登场角色速览` (`blue`) retains baseline identities and relationships overlapping the `green` profiles so unactivated characters never draw blanks; full voice samples and details load via `green` keywords when named within `scan_depth = 2` (while sibling `green` profiles do not repeat one another).
3. **Story episodes are optional, organized by stage and gated read-only via EJS.** Grouping arcs under `06_Story_Arcs` and gating them through EJS checks on committed MVU act state prevents casual early mentions of the Continental Tournament from dumping late-game plot outlines into Chapter 1; disabling story branches leaves a complete free-roam sandbox across all characters, beasts, factions, and locations.
4. **Settle world structure before locking variable paths.** If an author drafts world and cast `.md` entries in a `text` project first and later adds affection, spirit rings, and act progression, `tw_card.py add-kit` attaches the variable suite in place without overwriting authored `.md` files.

## Scale summary

| Playable scale | Planning focus |
|---|---|
| **小型 (Small)** | Single everyday venue with 1–2 core characters (such as a corner flower shop). One constant profile plus a concise venue entry suffice; choose `text` or `mvu` based on whether affection and promises must persist across long chats. |
| **中型 (Medium)** | Connected everyday venues and a rotating ensemble (such as *Oregairu* at Sobu High). Pair a compact blue cast overview and school baseline with green keyword entries per character and venue, plus optional arc branches. |
| **大型 (Large)** | Multi-region map, shared power system, and multiple factions (such as *Douluo Dalu 1*). Keep continental overview, cultivation rules, and cast overview in blue foundations; put characters, spirit beasts, nations/sects, and locations in one-entity-per-file green entries; gate staged plot arcs read-only via EJS. |

Keep one coherent topic per entry; see [planning-and-loading.md](planning-and-loading.md) for activation and state-routing rules.
