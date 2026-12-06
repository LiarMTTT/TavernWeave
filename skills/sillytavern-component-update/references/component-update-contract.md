# Component update contract

## Delivery modes

`component` owns only standalone SillyTavern-importable component JSON artifacts
(worldbook, character-local regex, Tavern Helper script, or script folder).
It must not emit a character-card JSON, PNG, or release archive.

`full-card` owns component source updates in the card project and a handoff to
`$sillytavern-card-pipeline` for verified whole-card export. The handoff is not
a packed card and does not authorize silently overwriting an existing artifact.

## Direct export with `tw_card.py`

In a standard TavernWeave card project (`card.json` + `worldbook/` + `components/`),
export standalone hot-testable JSON directly without authoring an intermediate
build-spec file:

```sh
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export-item ./my-card --worldbook --out ./staging
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export-item ./my-card --regex "<id-or-scriptName>" --out ./staging
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export-item ./my-card --script "<id-or-name>" --out ./staging
```

Export guarantees and safety boundaries:

- Writes only the selected component JSON into `--out` using atomic temp-file
  replacement; never emits whole-card `.png` / `.json` in `component` mode.
- Refuses symlinked or reparsed target paths and refuses to overwrite an existing
  output file unless `--force` is explicitly passed. Unrelated files in the
  staging directory remain untouched.
- Converts project worldbook entries into standalone SillyTavern World Info JSON
  (keyed `entries` object) and preserves character-local regex or Tavern Helper
  script/folder fields intact.

When editing a standalone component file outside a `card.json` project, verify
directly before delivery that:

- The file is valid UTF-8 JSON matching [importable-formats.md](importable-formats.md);
- Every regex, folder, and child-script `id` is stable and unique across the batch;
- Regex `findRegex` compiles cleanly as JavaScript regex, and helper script
  `content` is non-empty JS without raw `</script>` closing tags;
- No absolute private paths, secrets, or production coordinates appear in public
  component JSON or handoff notes.

## Full-card handoff

When authorized to run in `full-card` mode, hand off to `$sillytavern-card-pipeline`
with:

- Target card project path and affected component stable ID(s);
- Exact modified source files and declared untouched scope;
- Post-rebuild verification that non-target greetings, worldbook entries,
  other components, and unknown extension fields remained unchanged.

## Preservation rules

- Preserve unknown object fields unless the target import format rejects them.
- Preserve item order, enabled state, helper buttons, helper data, and export flags.
- Never generate a new stable ID over an existing component unless explicitly
  replacing that component.
- Keep source, staging artifact, and packed card as distinct layers; do not
  treat a staging export as proof of live SillyTavern import or runtime behavior.
