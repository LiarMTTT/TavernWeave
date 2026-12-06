# Adapting Existing Cards and Pure-Text Protocols

## Contents

1. Read-only inspection before editing
2. Minimal MVU retrofits
3. Structured text-only status blocks
4. Preservation checks
5. Inherited-card workflow: continuation vs derivative

## 1. Read-only inspection before editing

Before changing an existing PNG or JSON card, inspect its active surfaces (`tw_card.py inspect` for single-file cards):
- Classic prompt fields vs bound worldbook entries;
- `first_mes` and `alternate_greetings` swipes;
- Any inline text status block or MVU initialization/update dialect;
- Character-local regexes, Tavern Helper script folders, embedded UIs, and remote CDN imports;
- Whether maintained source files exist alongside the exported artifact.

Retain working structures—existing character palettes, stage controllers, or populated classic fields—unless the author specifically asks to restructure them. When fixing portrayal drift, run the [portrayal review checklist](character-review-and-correction.md) first so prompt-delivery misses are not misdiagnosed as profile prose flaws.

## 2. Minimal MVU retrofits

When adding persistent state to an existing card, introduce only the fields required by the new mechanic, pairing schema definitions, `[InitVar]`, update/hold rules, and prompt projection together (`tw_card.py add-kit` on standard projects). Leave static lore and descriptive details in the worldbook.

## 3. Structured text-only status blocks

Cards that stay portable without helper scripts can track lightweight context via a short text block appended by the model each turn:
- Fixed start/end delimiters;
- Explicit required vs optional lines;
- Carry-forward and summarization rules across turns;
- Display-stage regex folding that hides raw delimiters on screen while keeping prompt history readable where needed.

Keep pure-text cards free of MVU runtime scripts when the author wants zero extension dependencies.

## 4. Preservation checks

Compare before and after across six surfaces: character voice, greeting premise, worldbook trigger behavior, token footprint, runtime dependencies, and PNG/JSON round-trip fidelity (including `chara`/`ccv3` sync and unknown extensions).

## 5. Inherited-card workflow: continuation vs derivative

When an author supplies an existing `.png` or `.json` card:
1. **Inspect read-only first**: summarize cast, premise, greetings, UIs, worldbook entries, and runtime dependencies; note that extracted card payloads provide a working copy rather than the original creator's build repo.
2. **Confirm continuation vs derivative scope**: clarify what must stay untouched, what changes first, and whether existing chat saves need to stay compatible.
3. **Unpack into a separate working directory**: keep the original file untouched as a rollback baseline (`tw_card.py unpack <card> <dir>` once file writes are approved).
4. **Land one scoped change first**: explain expected effect and trade-offs (for example, whether an edit affects new chats only or existing chat state as well).
5. **Verify separately on fresh and existing chats**: test a fresh chat for opening and new-change behavior, and test a copy of an existing chat if save compatibility matters, before replacing the author's everyday card.

Keep client guidance preferences in host configuration rather than embedding them inside card payloads.
