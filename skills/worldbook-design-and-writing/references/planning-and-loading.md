# Planning Worldbook Scope and Loading

Use this guide to split entry responsibilities, select the simplest reliable loading mechanism, and pair prose with configuration. Whole-card worldbuilding, [core-character activation and model routing](../../tavern-card-builder/references/lorebook-and-prompts.md), and custom chain-of-thought (CoT) remain with `tavern-card-builder`.

<a id="1-scope-size-and-authority"></a>

## 1. Scope, size, and authority

Clarify whether “make the worldbook work better” means keeping per-turn context focused on active scene facts, fixing missed rules, or isolating entities for clean maintenance (see [shared communication rules](../../consult-tavernweave-library/references/communication-and-guidance.md)). Confirm **小型 / 中型 / 大型** only for new books or structural redesigns; reuse settled choices, and keep prose tweaks or read-only audits within their requested scope.

| Scale | Playable span and planning focus |
|---|---|
| **小型 (Small)** | One primary venue (such as a corner flower shop or apartment). One or two constant profiles plus a concise venue rule suffice. |
| **中型 (Medium)** | Connected everyday locations and a rotating cast (such as *Oregairu* at Sobu High). Keep a short constant school baseline and cast overview, splitting per-character and per-venue details into keyword entries. |
| **大型 (Large)** | Multi-region continent, shared power system, and factions (such as *Douluo Dalu 1*). Keep continental overview, cultivation rules, and cast overview in blue foundations; put characters, spirit beasts, nations/sects, and locations in one-entity-per-entry green files; gate staged plot arcs read-only via EJS. |

Scale describes the playable world span rather than entry count, word count, or whether MVU state is used.

<a id="2-joint-planning"></a>

## 2. Joint planning

Give each entry one coherent topic and co-locate rules that must be evaluated together:
- What concrete judgment does the model make in this scene? State the condition and its effect rather than bare encyclopedia headings.
- **One dedicated entity per entry:** name each entry directly after its single character, spirit beast, state/sect, venue, or institution rather than combining `X and Y` compound titles unless inseparable. Avoid repeating lore across sibling entries, while retaining intentional baseline summary overlap between blue overviews and green detail profiles.
- Which exceptions cause a false judgment if omitted? Keep ordinary rules and active exceptions in the same entry (for example, Shrek Academy's four-round entrance exam alongside the rank-25 exemption from rounds two and three).
- Which facts carry character awareness gaps? Pair objective truth with who knows it and how uninitiated characters react, instead of leaking secrets in shared overviews.
- Keep author rationales, changelogs, and test notes outside model-visible prose.

<a id="3-native-foundations-and-preserved-tw-policy"></a>

## 3. Native foundations and preserved TW policy

- **Blue / constant (`constant: true`)**: compact global foundations, cultivation/world systems, ensemble cast overviews, enabled entries of the four-part MVU suite, and outer story entries whose inner EJS gates read committed act state.
- **Green / keyword (`constant: false`)**: individual character profiles, spirit beasts, factions/sects, and specific venues triggered by unambiguous names or aliases. Avoid overly broad keys such as `academy`, `forest`, or `city`.
- **Effective `scan_depth = 2`**: match keywords against the latest 2 messages only so passing mentions ten turns earlier do not keep pulling absent characters back in. `scan_depth` controls keyword matching and is independent of `@D2 / @D1 / @D0` prompt injection depth.
- **Bidirectional recursion disabled** (`exclude_recursion = true, prevent_recursion = true`): entries neither trigger from other worldbook text nor chain-activate further entries. Exclude any path dependent on native recursive scanning; fix missed rules via cleaner entry boundaries, explicit keywords, or state-driven reads.
- **One-way state ownership (MVU writes state; EJS only reads `stat_data`)**: current location, character presence, combat state, and active story act belong exclusively to MVU variable updates committed at turn end. Worldbook EJS templates perform deterministic read-only checks against `stat_data` and **must never scan chat prose to guess location, combat, or chapter transitions**.
- **Deterministic activation**: new projects avoid random probability, sticky timers, and cooldowns by default. When editing an existing card, Retain the host's `order` field, stable IDs, deliberate sticky/cooldown settings, and unknown fields.

## 4. Loading decision tree

```mermaid
flowchart TD
    Q1["1. Needed on every turn?"]
    Q1 --> Blue["Yes · Blue constant (shared foundations / cast overview / state projection)"]
    Q1 --> Q2["No · Reliable entity name in the last 2 messages?"]
    Q2 --> Green["Yes · Green keyword (scan_depth=2, recursion off)"]
    Q2 --> Q3["No · Driven by committed MVU state? Check branch size"]
    Q3 --> Inline["2-3 short branches · Read-only EJS branch inside a reachable entry"]
    Q3 --> Ctrl["Large mutually exclusive arcs · Read-only act routing or controller read"]
```

| Information need | Preferred mechanism | Cost and checks | Upgrade or exit reason |
|---|---|---|---|
| Short independent knowledge | Green keyword (`constant: false`) | Check 2-message hit rate, aliases, and false positives; native-only project does not need template installation | Keep native when cues are reliable; move to state-driven selection only when needed without text cues. |
| Short shared rule | Blue constant (`constant: true`) | Keep shared baseline rules and cast overviews focused; retain necessary overview summary overlap | Split character- or venue-specific detail into green entries while keeping core exceptions intact. |
| A few branches | Native compact rule or inline conditional inside a reachable entry | Verify template stage and `true / false / missing` handling ([version verification](../../sillytavern-api-reference/references/worldbook-version-verification.md)) | Fall back to one native entry when listing both short branches is harmless. |
| Long mutually exclusive material | Read-only EJS act gate or explicit target read from a verified controller | Maintain typed target IDs, missing-target fallback, and cross-controller deduplication | Remove the controller layer if branches shrink to short native rules. |
| Several entries need the same dependency | Shared `stat_data` snapshot read or co-located rule block | Verify evaluation order and single-source state | Inline directly when only one entry remains. |
| Only some scenes need complex state | Partial native + conditional mix | mixed loading does not require every entry to support both mechanisms; deduplicate by content ID | Leave ordinary cast, beast, faction, and location entries native. |

A controller is an organization choice; explicit loading is an action—they do not have to be bundled together (see [one combat rule, three designs](examples.md#1-one-combat-rule-three-designs)). Common neutral patterns—not an exclusive menu—cover: One value selects a rule, A special state takes precedence, A rule needs conditional supporting detail, Template-generated keywords, Date selects an event, and Render state to the player (route player-facing UI to [sillytavern-embedded-ui](../../sillytavern-embedded-ui/SKILL.md), checking valid/invalid/missing values separately from prompt delivery).

<a id="5-e04-state-choice-and-mention-precedence"></a>
<a id="5-state-choice-and-mention-precedence"></a>

## 5. State, choice, and mention precedence

Committed MVU state takes precedence over casual dialogue mentions, nostalgia, or negations (for example, while `currentStage` is `C` [Continental Spirit Academy Tournament], reminiscing about `A` [Noding Academy] or saying “it isn't `A` anymore” must not switch active story rules back to `A`; negation does not prove presence). Only an authorized writer and validated state update changes the active stage; pending/failed switches retain the prior committed stage:

| Case | Committed stage | Switch write result | Dialogue mention | Expected selection |
|---|---|---|---|---|
| R1 | C | None | Mentions A casually without asking to compare | Load current `C` only |
| R2 | C | None | Negates A (“this isn't A”) | Load current `C` only; negation does not activate A |
| R3 | C | None | Explicitly compares A and C | Load current `C` plus `A` labeled as historical reference; committed stage stays `C` |
| R4 | C | Switch to A is pending/failed | Any | Keep confirmed `C` (or emit agreed pending notice) |
| R5 | A | Switch to A committed | Dialogue still mentions old C | Load newly committed `A` |
| R6 | Missing, `null`, or uninitialized sentinel | No valid update | Mentions A | Follow unknown-state fallback; never scan dialogue in EJS to guess `A` |
| R7 | C | None | Mentions two entities across multiple aliases | Resolve aliases and load each relevant entity once without assuming physical presence |
| R8 | C | None | Mentions an entity whose entry requires in-scene presence while absent | Skip presence-gated entry; distinguish confirmed absence from unknown presence |

<a id="6-state-and-mixed-path-boundaries"></a>

## 6. State and mixed-path boundaries

Mixing native entries with conditional templates in one book keeps the card's primary runtime type (`text` or `mvu_zod`) rather than turning it into `hybrid`. Follow [target and state contracts](../../sillytavern-database-rolecards/references/worldbook-target-state-contract.md) to keep `undefined`, `null`, `""`, `0`, and `false` distinct. Routine worldbook planning and writing relies on clean blue/green role boundaries and concise prose—**do not calculate or report token budgets unless the user specifically requests a large-card performance audit or multi-controller overflow check** via [worldbook output budget](../../sillytavern-rolecard-performance/references/worldbook-output-budget.md).

<a id="7-pair-validate-and-deliver-the-changed-scope"></a>

## 7. Pair, validate, and deliver the changed scope

In new projects, pair headerless Markdown files under `worldbook/<group>/*.md` with `worldbook/manifest.json` (`book.defaults` sets `scan_depth: 2` and disables recursion in both directions; the optional [worldbook design worksheet](../../tavern-card-builder/assets/templates/worldbook-design.md) can aid planning).

For prose-only edits, check [semantic invariants](writing-contracts.md#6-semantic-invariants). When loading conditions change, verify `true / false / missing` branches and outer-entry reachability, and use [isolated runtime checks](../../sillytavern-runtime-debug/references/worldbook-isolated-runtime-checks.md) when live request capture is authorized.
