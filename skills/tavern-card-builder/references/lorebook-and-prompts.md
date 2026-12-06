# Worldbook Integration and Recipient Routing

## Contents

1. Whole-card integration boundaries
2. Core-character activation policy
3. Keyword scan window and state handoff
4. Recipient routing (`[mvu_plot]` vs `[mvu_update]`)
5. Conditional CoT modules and preset stitching
6. Paired configuration and shared-entry routing
7. Verification boundaries

## 1. Whole-card integration boundaries

Every playable `text`, `mvu_zod`, or `hybrid` card requires a usable greeting and a bound worldbook. New projects place character profiles, world rules, and state protocols in the worldbook while leaving classic prompt fields empty; inherited cards retain working classic fields until changes are authorized.

Entry splitting, loading mechanisms, and prose invariants are owned by [worldbook-design-and-writing](../../worldbook-design-and-writing/SKILL.md) ([scope and scale](../../worldbook-design-and-writing/references/planning-and-loading.md#1-scope-size-and-authority), [native loading baseline](../../worldbook-design-and-writing/references/planning-and-loading.md#3-native-foundations-and-preserved-tw-policy), and [writing contracts](../../worldbook-design-and-writing/references/writing-contracts.md)). Maintain one shared content map across the card rather than parallel plans.

<a id="model-facing-body-and-processed-source"></a>

### Model-facing body and processed source

Keep raw authoring notes, manifest metadata, and runtime template processing distinct per [model-facing body and processed source](../../worldbook-design-and-writing/references/writing-contracts.md#model-facing-body-and-processed-source): required macros or template delimiters stay intact, while author rationales stay out of model-visible text.

## 2. Core-character activation policy

Count independently defined **core characters** separately from card runtime type (`text` / `mvu_zod` / `hybrid`). Splitting one protagonist's profile across multiple thematic entries is still a single-character card; minor supporting NPCs do not turn a solo card into an ensemble card.

| Cast structure | Activation baseline |
|---|---|
| One core character | Set all profile entries for that core character to blue / constant (`constant: true`), even if split by topic. |
| Multiple core characters | Keep one concise cast overview blue / constant (`constant: true`), and set each character's detailed profile to green / keyword (`constant: false`). |

Shared world rules, variable suite entries, and location entries choose their own activation per [planning-and-loading.md](../../worldbook-design-and-writing/references/planning-and-loading.md), keeping one dedicated subject per entry (avoiding unnecessary `X and Y` compound titles) rather than blindly turning the entire book green on multi-character cards. Baseline identity and relationship overlap between the blue cast overview and green character profiles is intentional fallback design—green entries match only the 2-message chat window and never chain-fire from names inside the blue overview—whereas sibling green profiles do not duplicate one another.

### Scan depth, recursion, and clarifications

Follow the [native loading baseline](../../worldbook-design-and-writing/references/planning-and-loading.md#3-native-foundations-and-preserved-tw-policy): effective `scan_depth = 2` and native recursion disabled in both directions. Keep existing verified positions and `order` values when editing inherited cards. Add standalone portrayal-clarification entries only when [character-review-and-correction.md](character-review-and-correction.md) confirms a specific recurring misread that cannot be fixed more cleanly inside the primary profile.

## 3. Keyword scan window and state handoff

Handle scene entry, continuation across turns without repeated names, character departure, and alias collisions per [planning-and-loading.md](../../worldbook-design-and-writing/references/planning-and-loading.md#3-native-foundations-and-preserved-tw-policy). Persistent state fields stay owned by [variable-systems.md](variable-systems.md); when portrayal shifts by state, apply [character-stages.md](character-stages.md) remembering that an inner stage condition never evaluates if its outer green entry missed the 2-message scan window.

## 4. Recipient routing (`[mvu_plot]` vs `[mvu_update]`)

In split-generation setups (separate plot model and variable-updater model), track which recipient receives each enabled entry:
- **Single-pass generation**: one model sees plot context and update rules together.
- **Split mode — plot model**: receives unprefixed shared entries plus `[mvu_plot]` entries; omits `[mvu_update]` entries.
- **Split mode — updater model**: receives unprefixed shared entries (including `变量列表` current state projection) plus `[mvu_update]` entries; omits `[mvu_plot]` entries.

Routing prefixes filter recipients *after* normal worldbook activation; they do not override `enabled: false`, missing green keywords, or depth settings. Never place both `[mvu_plot]` and `[mvu_update]` on the same entry, and keep character awareness boundaries explicit ([awareness limits](../../worldbook-design-and-writing/references/writing-contracts.md#4-facts-knowledge-and-degrees-of-awareness)) even when the narrator sees shared context.

## 5. Conditional CoT modules and preset stitching

Introduce worldbook CoT modules only for conditional scene judgments. Declare one clear responsibility, target preset CoT phase, stable rule ID, activation/skip condition, recipient model, and output boundary:

```text
preset main CoT phase
+ always-on card increment for that phase
+ currently activated conditional modules
```

Avoid copying an entire preset CoT into worldbook entries or redefining main phase order inside conditional snippets. Deduplicate by rule ID, order dependencies deterministically, and generate any flat fallback prompt from the single maintained source rather than hand-editing two copies. See [cot-design-and-authoring.md](cot-design-and-authoring.md).

## 6. Paired configuration and shared-entry routing

Pair entry bodies and metadata per [paired configuration](../../worldbook-design-and-writing/references/planning-and-loading.md#7-pair-validate-and-deliver-the-changed-scope); packaging remains with `$sillytavern-card-pipeline`. In split mode, unprefixed entries go to both plot and updater requests, so tag recipient-specific rules with `[mvu_plot]` or `[mvu_update]`. Routine card authoring does not calculate or report token budgets; invoke `$sillytavern-rolecard-performance` only when explicitly auditing large-card performance or context overflow.

## 7. Verification boundaries

Check core-character activation, recipient routing, and greeting/initial-state alignment alongside whole-card [validation.md](validation.md), keeping static source checks distinct from live host request capture and playtesting.
