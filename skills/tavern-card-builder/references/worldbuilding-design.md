# Whole-Card Worldbuilding Design

## Contents

1. Scope and creative authority
2. Choosing playable scale (小型 / 中型 / 大型)
3. Building only what play uses
4. Facts, knowledge, and degrees of awareness
5. Structured prose and author rules
6. Work by the selected size
7. Connecting world, state, entries, and greetings
8. Readiness check

## 1. Scope and creative authority

Use this guide when designing a card's playable world and aligning it with cast, greetings, and state across `text`, `mvu_zod`, and `hybrid` cards. Standalone entry splitting, loading selection, and prose refinement belong to [worldbook-design-and-writing](../../worldbook-design-and-writing/SKILL.md) ([standalone author rules](#51-standalone-author-rules) remains reachable below).

New projects store setting and cast prose in the bound worldbook while leaving the six classic prompt fields empty; inherited cards retain active classic fields until changes are authorized. Track confirmed facts, proposals, open questions, and rejected ideas in [creative-authority.md](creative-authority.md) (optionally viewing them via [worldbook-design.md](../assets/templates/worldbook-design.md)), without leaking sample names or genre clichés into the author's world.

## 2. Choosing playable scale (小型 / 中型 / 大型)

Confirm **小型 / 中型 / 大型** for new designs or major structural rewrites per [scope and scale](../../worldbook-design-and-writing/references/planning-and-loading.md#1-scope-size-and-authority); reuse settled choices on follow-up edits.

## 3. Building only what play uses

Check only the world dimensions relevant to the card's intended play:
- **Reachable span**: active timeframe, accessible venues, and intentional blanks;
- **Causality & resources**: what triggers or blocks key phenomena, what scarce items or funds cost, and who enforces rules;
- **Connectivity**: how venues connect, travel times, and one-way or conditional access;
- **Information & agency**: who knows what, available player actions, and active exceptions.

Avoid padding a setting with unused magic tiers, distant continents, or economic histories just to fill headings. Ask the author only the 1–2 choices that materially alter play, and route concrete action-cost or route settlement to [world-mechanics-and-scenarios.md](world-mechanics-and-scenarios.md).

## 4. Facts, knowledge, and degrees of awareness

Follow [separate objective truth from character awareness](../../worldbook-design-and-writing/references/writing-contracts.md#4-facts-knowledge-and-degrees-of-awareness) so shared narrator facts do not turn every NPC omniscient; track changing awareness in [variable-systems.md](variable-systems.md) only when cross-turn branching requires it.

## 5. Structured prose and author rules

Term definitions, modal force, co-located exceptions, and semantic invariants follow [writing-contracts.md](../../worldbook-design-and-writing/references/writing-contracts.md).

<a id="51-standalone-author-rules"></a>

### 5.1 Standalone author rules

For single-rule requests, follow [standalone author rules](../../worldbook-design-and-writing/references/writing-contracts.md#standalone-author-rules) and return clean prose directly without forcing a whole-card workflow.

## 6. Work by the selected size

Apply the [worldbook scale and loading guide](../../worldbook-design-and-writing/references/planning-and-loading.md#1-scope-size-and-authority) against one shared content map so cast, locations, greetings, and state stay synchronized.

## 7. Connecting world, state, entries, and greetings

Trace the chain end to end:

```text
confirmed world facts and playable scope
-> necessary changing-state fields (only when needed)
-> authoritative variable contract and update/hold conditions
-> entry activation or explicit loading condition
-> recipient model and assembled prompt evidence
-> opening/current-state consistency
```

For example, suppose an old campus annex locks its second-floor walkway after evening bell. That rule is a world fact; current time and whether `{{user}}` holds a late-study slip are mutable state; a proctor misreading an expired slip differs from whether the slip is actually valid; and if curfew status derives cleanly from the clock field, avoid adding a second model-written boolean that can drift out of sync.

## 8. Readiness check

Confirm that playable venues have sufficient detail, greetings match initial state, and entry files pair cleanly with `manifest.json` per [paired configuration](../../worldbook-design-and-writing/references/planning-and-loading.md#7-pair-validate-and-deliver-the-changed-scope) before whole-card [validation.md](validation.md).
