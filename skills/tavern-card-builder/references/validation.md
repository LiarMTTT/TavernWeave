# Whole-Card Validation and Handoff

## Contents

0. Review scope and status labels
1. Static chain checks
2. CoT checks
3. Artifact checks
4. Live SillyTavern runtime checks
5. Handoff report

## 0. Review scope and status labels

Match checks to the supplied material—whether a full card project, a worldbook slice, a character profile, or a single greeting—without flagging unrequested optional features as missing. Full playable cards require both a usable greeting and a substantive worldbook.

Report specific evidence states instead of a bare pass/fail:

| Status | Meaning |
|---|---|
| **Satisfied** | Verified directly in the supplied source or runtime trace |
| **Needs revision** | Concrete defect with observable impact |
| **Required & missing** | Mandatory surface absent for the requested delivery scope |
| **Optional & unused** | Optional capability intentionally omitted |
| **Material not supplied** | Cannot verify from files currently provided |
| **Unverified at runtime** | Source check passed; live SillyTavern execution not yet observed |

Review Chinese prose against [natural Chinese review](../../rewrite-natural-prose/references/natural-chinese-review.md) to remove padded triads and repetitive disclaimers without treating static prose review as live model evidence.

## 1. Static chain checks

- **Core completeness**: verify usable greetings and substantive worldbook entries ([shared core](card-types-and-runtime-dependencies.md#3-shared-core-and-component-architecture)), rather than marking a working frontend greeting as missing.
- **Type & classic fields**: confirm `text`, `mvu_zod`, or `hybrid` classification; leave classic fields empty on new projects while preserving active fields on scoped legacy edits.
- **Worldbook & prose**: confirm settled 小型 / 中型 / 大型 activity scope, [semantic invariants](../../worldbook-design-and-writing/references/writing-contracts.md#6-semantic-invariants), core-character blue/green policy (`scan_depth = 2`, bidirectional recursion off), and intact entry IDs/unknown fields.
- **Variables & routing (`mvu_zod`)**: verify every field has a reader, complete Zod child types, single-source `[InitVar]` initial values, explicit trigger/hold conditions, single writer ownership, and unambiguous `[mvu_plot]` / `[mvu_update]` routing.
- **Character & player boundaries**: check [character-design.md](character-design.md), [player-profile-and-agency.md](player-profile-and-agency.md), [character-stages.md](character-stages.md), and [character-review-and-correction.md](character-review-and-correction.md) (`{{user}}` portrayal rules match author requirements, read-only stage evaluation with safe missing-value fallback, and delivery-first portrayal diagnosis).

## 2. CoT checks

When custom CoT is used ([cot-design-and-authoring.md](cot-design-and-authoring.md)):
- Runs cleanly on `text` cards without requiring MVU;
- Stitches card-specific increments onto preset phases without copying the full preset CoT or repeating worldbook lore;
- Replaces generic filler (“think carefully”) with concrete scene questions;
- Keeps step labels and raw analysis out of player-visible story prose;
- Separates model semantic judgment from script arithmetic with zero competing writers.

## 3. Artifact checks

When exported JSON/PNG files exist, verify via `$sillytavern-card-pipeline` (`tw_card.py export` / `check`):
- Candidate JSON and PNG `chara`/`ccv3` payloads match maintained sources;
- All `embedded_required` schemas, helper scripts, regexes, and bound worldbook entries are present with expected `enabled` states (including parent script-folder inheritance);
- Unknown extensions survive round-trip intact, and release copy matches verified features.

## 4. Live SillyTavern runtime checks

Close runtime behavior inside a real SillyTavern instance:
- Clean-account PNG import, verifying embedded worldbook linking, character regex consent, and Tavern Helper script enablement;
- Every `first_mes` and `alternate_greetings` branch (including opening UIs: test sends or state writes only where the page provides them) and assembled model context;
- Single-pass and split-model MVU turns: state holds on casual mentions, updates once on valid triggers, persists across F5 reload, and projects into the next turn's prompt;
- Dual CDN mirror fallback, 15s timeout retry alert, chat-switch teardown, and console cleanliness.

When worldbook loading changes, apply [paired scope checks](../../worldbook-design-and-writing/references/planning-and-loading.md#7-pair-validate-and-deliver-the-changed-scope) and [isolated runtime checks](../../sillytavern-runtime-debug/references/worldbook-isolated-runtime-checks.md). Offline HTML or headless checks do not close this gate.

## 5. Handoff report

Summarize concisely by surface:

| Surface | Status & evidence | Impact | Minimal fix or next step | Remaining gap |
|---|---|---|---|---|
| Reviewed file or component | Verified check or defect | Play or build consequence | Scoped action | Unrun host or playtest check |

List static checks, exported artifacts, live SillyTavern observations, embedded vs host/remote dependencies, and pending author sign-off separately.
