# Card Types and Runtime Dependencies

When turn-to-turn execution order needs review, read the relevant slice of [SillyTavern runtime foundations](../../consult-tavernweave-library/references/sillytavern-runtime-foundations.md) starting from a plain-text turn. Worldbook loading mode (native, conditional template, or mixed) is independent of card runtime type.

## Contents

1. Evidence for type classification
2. Runtime types and capability flags
3. Shared core and component matrix
4. Legacy non-Zod MVU handling
5. Dependency classes
6. Tracing `mvu_zod` dependencies
7. Dependency ledger fields
8. Author handoff summary

## 1. Evidence for type classification

Classify from actual source files and embedded payloads rather than card titles or filenames:
- Card spec version (`chara` / `ccv3`) and classic prompt fields;
- Variable initialization, update blocks, command dialects, and Zod schema registration;
- `data.extensions.regex_scripts` and `data.extensions.tavern_helper.scripts`;
- Embedded HTML UIs, EJS blocks, bound worldbooks, and remote CDN imports;
- Project `card.json`, `worldbook/manifest.json`, and vendored `kits/` manifests.

Preserve unknown extension keys untouched during inspection and edits.

## 2. Runtime types and capability flags

Assign one primary runtime type plus zero or more capability flags.

Primary types:

| Type | Defining evidence |
|---|---|
| `text` | Narrative and worldbook/prompt behavior with no persistent variable runtime. |
| `mvu_zod` | Persistent MVU state validated by a card-specific Zod schema, with its registration path and loader script packaged in the card. |
| `hybrid` | Two or more independent persistent state runtimes operating side by side. |

These are the three current types. Reserve `unknown` only for unresolved early planning. A `text` card with decorative regexes or helper UI stays `text`; an `mvu_zod` card with regexes, scripts, and a status bar stays `mvu_zod`—component count alone does not justify `hybrid`. Single-character vs multi-character cast is an independent content dimension ([lorebook-and-prompts.md](lorebook-and-prompts.md)).

Capability flags: `regex`, `tavern_helper`, `remote_loader`, `regional_loaders`, `embedded_ui`, `ejs`, `external_extension`, `extra_update_model`.

<a id="3-shared-core-and-component-architecture"></a>

## 3. Shared core and component architecture

Every finished card—including `hybrid`—requires both a usable greeting and a worldbook with substantive entries. A greeting may be text, an opening frontend, or a combination of both; a usable opening frontend satisfies the greeting requirement without an additional plain-text version, and greeting presentation neither changes the primary card type nor determines whether later play uses a frontend.

An empty greeting field, a decorative shell with no usable opening, or an empty placeholder worldbook fails readiness. See [opening-strategies.md](opening-strategies.md#3-custom-opening-pages) for opening carriers and model-context delivery.

| Surface | `text` | `mvu_zod` | `hybrid` |
|---|---|---|---|
| Greetings | Actionable starting scene | Starting scene aligned with initial `stat_data` per branch | Aligned across every active state store |
| Worldbook | Cast, world, and play rules | Cast/world plus `[InitVar]`, projection, update rules, and output format | Explicit per-system ownership and recipient routing |
| Persistent state | Narrative context or text block; an opening frontend or text/regex status display does not require MVU | Card-specific Zod-validated MVU state | Single declared writer per field across coexisting stores |
| Regex & scripts | Only what selected features need | Required MVU loader, schema registration, and `mvu-regex` cleanup rules (plus optional `mvu-fold` or `mvu-hide` display kit) | Scoped per owning subsystem |
| UI & media | Optional | Optional (custom read-only status bar or panel built per card) | Scoped read/write permissions per store |

## 4. Legacy non-Zod MVU handling

Report older non-Zod variable cards accurately as legacy MVU with missing Zod schema registration rather than relabeling them `mvu_zod` or `hybrid`. Inspecting or fixing prose on a legacy card does not force a runtime migration; upgrade to `mvu_zod` only when requested, and record the legacy non-Zod state honestly in project authority notes rather than silently assuming Zod coverage.

## 5. Dependency classes

| Class | Meaning | Handling |
|---|---|---|
| `host_required` | Host extension or capability not carried inside the PNG/JSON (such as Tavern Helper) | Document required host setup and first-import consent gates |
| `embedded_required` | Card-local schema, regexes, helper scripts, or bound worldbook | Block export if missing, disabled against contract, or dropped on round-trip |
| `remote_runtime` | Runtime bundles fetched from pinned jsDelivr CDN mirrors (`testingcf.jsdelivr.net` / `cdn.jsdelivr.net`) | Document mirror fallback and timeout retry; never tell players to `npm install` locally |
| `regional_alternative` | Equivalent regional loader scripts carried by legacy cards | Keep declared alternatives intact and enforce single-active policy |
| `optional` | Non-blocking enhancement with clean fallback | Document degraded behavior without blocking core play |
| `development_only` | Local Node, Python test runners, or local `zod` used during authoring | Omit from player-facing install instructions |

## 6. Tracing `mvu_zod` dependencies

Separate each link in the chain:
- Card `scripts/schema.js` -> `embedded_required` (bundled into the runtime script on export);
- Packaged MVU runtime script (`mvu-runtime` kit with dual CDN fallback, or legacy regional pair) -> `embedded_required` / `regional_alternative`;
- Remote MagVarUpdate + Zod bundle fetched at runtime -> `remote_runtime`;
- Tavern Helper extension executing character scripts -> `host_required`;
- Author's local `zod` package for offline `state-cases.json` validation -> `development_only`.

## 7. Dependency ledger fields

When auditing complex cards, record: `id`, `role`, `class`, `required`, `sourceOwner`, `evidence`, `delivery`, `enabledPolicy`, `region`, `versionOrRef`, `fallback`, `failureMode`, and `validationOwner` across the chain:

```text
host extension -> embedded MVU runtime script -> remote MVU/Zod bundle
               -> embedded createSchema(z) -> root-preserving registration
               -> update rules -> regex / status-bar consumers
```

## 8. Author handoff summary

Before export or handoff, state concisely: primary card type and capability flags, embedded components verified in the artifact, required SillyTavern extensions and first-import consent prompts, remote CDN fallback behavior, and greeting/worldbook readiness.
