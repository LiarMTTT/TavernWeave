---
name: sillytavern-component-update
description: >-
  Build and validate the smallest SillyTavern rolecard component update while making
  the delivery boundary explicit. Use when changing only character-local regexes,
  Tavern Helper scripts or script folders, exporting importable component JSON,
  preparing a batch of component artifacts, or choosing between component-only
  delivery and a full-card packaging handoff. Do not silently repack a whole card;
  route authorized full-card assembly to sillytavern-card-pipeline.
---

# SillyTavern Component Update

<!-- tw-guidance-entry:begin -->
## Shared communication

Apply [TW plain-language and guidance rules](../consult-tavernweave-library/references/communication-and-guidance.md): explain terms on first use, keep the user-selected 新人/入门/熟练/老手 level, and still explain needed changes and bugs at every level. Soul and prose modes never disable this baseline.
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## Plugin runtime

When this Skill runs through a plugin, cloud host, or remote machine, read [the plugin execution contract](../consult-tavernweave-library/references/plugin-runtime.md) at entry and apply its host, tool, and persistence checks before host-specific commands. Keep this Skill's scope, authorization, and acceptance gates.
<!-- tw-plugin-runtime-entry:end -->

Keep the selected component as the unit of change and export SillyTavern-importable JSON directly from the card project without forcing an unrelated whole-card rebuild or authoring separate intermediate spec files.

## 1. Confirm the delivery boundary and target component

Before writing, confirm which delivery mode applies:
- **`component`**: emit only the standalone SillyTavern-importable JSON (worldbook, character-local regex, Tavern Helper script, or script folder) for quick hot-import testing, without repacking whole-card `.png` / `.json`;
- **`full-card`**: update the component source in the project and hand off to `$sillytavern-card-pipeline` for verified whole-card export when authorized.

Read [component-update-contract.md](references/component-update-contract.md) for boundary rules and [importable-formats.md](references/importable-formats.md) when selecting a card-native regex or Tavern Helper script dialect. Identify components by stable `id` (preserving unknown extension fields, button metadata, and enabled state), and check version-sensitive fields with `$sillytavern-api-reference` when needed.

## 2. Export standalone importable JSON via `tw_card.py`

In a standard TavernWeave card project, export individual hot-testable JSON files with zero extra configuration:

```sh
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export-item ./my-card --worldbook --out ./staging
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export-item ./my-card --regex "<id-or-scriptName>" --out ./staging
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export-item ./my-card --script "<id-or-name>" --out ./staging
```

When working on a standalone component file outside a `card.json` project, validate directly that the output is valid UTF-8 JSON, uses a unique stable `id`, compiles cleanly as a JavaScript regular expression (for regexes) or embeds non-empty JS without raw `</script>` tags (for helper scripts), and emits no whole-card artifacts in `component` mode.

Keep live host import, regex placement behavior, and iframe execution open until verified in SillyTavern via `$sillytavern-runtime-debug`.

## 3. Report and resources

State the delivery mode (`component` or `full-card`), updated source files, exported standalone JSON path, untouched scope, and remaining live-import checks.

- [component-update-contract.md](references/component-update-contract.md): delivery boundary and untouched-scope rules.
- [importable-formats.md](references/importable-formats.md): SillyTavern character-local regex and Tavern Helper script JSON shapes.
