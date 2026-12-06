# Whole-Card Authoring Workflow

## Contents

1. Initial discovery
2. Key architecture choices
3. Design maps for complex cards
4. Optional CoT placement
5. End-to-end build sequence
6. Specialist handoffs

Use this end-to-end sequence for full card builds. Scoped requests—drafting a single greeting, prop, or profile—should go straight to [card-writing.md](card-writing.md) or [character-design.md](character-design.md) without filling out whole-card maps.

## 1. Initial discovery

- **New card**: align on an [editable worldbook outline](../../worldbook-design-and-writing/references/first-card-outline.md) in chat covering the opening premise, top-level state blocks, and UI surface. Once scope and file writes are approved, draft worldbook entries first, then confirm top-level variable blocks and keys before splitting subfields.
- **Existing card**: inspect the supplied PNG/JSON or repo read-only (`tw_card.py inspect` for single-file cards) to record format version, active classic fields, greetings, worldbook entries, regexes, helper scripts, state dialect, and runtime dependencies before proposing edits. Keep a read-only baseline snapshot before unpacking or modifying files.

## 2. Key architecture choices

Settle only the choices that change structure or ownership:
- Primary runtime type (`text`, `mvu_zod`, or `hybrid`) and capability flags ([card-types-and-runtime-dependencies.md](card-types-and-runtime-dependencies.md));
- Activity scope (小型 / 中型 / 大型, [planning-and-loading.md](../../worldbook-design-and-writing/references/planning-and-loading.md#1-scope-size-and-authority)) and single vs multiple core characters ([lorebook-and-prompts.md](lorebook-and-prompts.md));
- Fixed multi-swipe greetings vs dynamic setup ([opening-strategies.md](opening-strategies.md));
- Optional custom CoT increments, embedded UI surfaces, SFW/NSFW release boundaries, and—only when explicitly requested by the user—`{{user}}` portrayal restrictions ([player-profile-and-agency.md](player-profile-and-agency.md)).

Every finished card requires a usable greeting and a substantive worldbook; leave active classic fields untouched on inherited cards unless migration is requested.

## 3. Design maps for complex cards

Use only the slices a project genuinely needs (a small `text` card needs little more than `card.json` and `worldbook/manifest.json`):
1. **Content map** — cast, venues, shared rules, optional arcs, and greetings.
2. **State map** — field paths, Zod types, `[InitVar]` provenance, update/hold triggers, and readers.
3. **CoT map** — preset phases, card-local increments, conditional modules, and recipient models.
4. **Runtime & dependency ledger** — vendored `kits/`, character regexes, helper scripts, host extensions, and CDN fallbacks.

When a repository maintains a shared component registry, consume it through `$sillytavern-card-components` rather than duplicating registry definitions inside authoring notes.

## 4. Optional CoT placement

Custom CoT is optional and independent of MVU ([cot-design-and-authoring.md](cot-design-and-authoring.md)):
- Keep generic turn checks in the preset's main CoT;
- Put card-specific rules in a compact increment or conditional module routed to the plot model (`[mvu_plot]` when split);
- Route variable update rules to the updater (`[mvu_update]`), and keep deterministic arithmetic inside scripts;
- Verify version-sensitive worldbook depth, order, or macro behavior via `$sillytavern-api-reference`.

## 5. End-to-end build sequence

1. Confirm scope, card type, activity scale, and build authorization.
2. Scaffold the project (`tw_card.py init`) or unpack a working copy (`tw_card.py unpack`).
3. Draft worldbook entries ([worldbook-design-and-writing](../../worldbook-design-and-writing/SKILL.md)) and core-character profiles ([character-design.md](character-design.md)), pairing headerless `.md` files with `worldbook/manifest.json`.
4. For `mvu` cards (or mid-flight upgrades via `tw_card.py add-kit`), agree on top-level state modules and keys first, then split subfields and author `[InitVar]`, `scripts/schema.js`, update/hold rules, `变量列表`, and `state-cases.json` ([variable-systems.md](variable-systems.md)); ask whether to install the minimal `mvu-fold` kit or build custom variable styling, adding [character-stages.md](character-stages.md) only if portrayal branches by state.
5. Write `greetings/*.md` ([opening-strategies.md](opening-strategies.md)) and hand any custom status bar or embedded UI to `$sillytavern-embedded-ui`.
6. Review Chinese prose against [natural Chinese review](../../rewrite-natural-prose/references/natural-chinese-review.md), run `tw_card.py export` to verify JSON/PNG readback, and diagnose any live-turn drift via [character-review-and-correction.md](character-review-and-correction.md).

## 6. Specialist handoffs

State the target skill, input files, expected output, and verification gate on every handoff without treating creative sign-off as host-install or public-release permission.
