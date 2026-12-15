---
name: sillytavern-card-pipeline
description: >-
  Orchestrate data-driven SillyTavern rolecard live development, incremental kit
  mounting, card unpacking, validation, JSON packaging, PNG payload embedding, release
  auditing, and delivery by adapting to project tools or the bundled tw_card.py CLI. Use
  when discovering or running a project watch build for Tavern Helper live editing;
  inspecting, initializing, upgrading, unpacking, or exporting card projects; choosing
  validation by changed-file impact; detecting card types and runtime dependencies;
  enforcing required embedded regex/schema/helper assets and vendored kits; verifying
  embedded payload parity; or preparing a checkpoint or release. Use
  sillytavern-card-components for exploratory disassembly or shared component registries.
---

# SillyTavern Card Pipeline

<!-- tw-guidance-entry:begin -->
## Shared communication

Apply [TW plain-language and guidance rules](../consult-tavernweave-library/references/communication-and-guidance.md): explain terms on first use, keep the user-selected 新人/入门/熟练/老手 level, and still explain needed changes and bugs at every level. Soul and prose modes never disable this baseline.
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## Plugin runtime

When this Skill runs through a plugin, cloud host, or remote machine, read [the plugin execution contract](../consult-tavernweave-library/references/plugin-runtime.md) at entry and apply its host, tool, and persistence checks before host-specific commands. Keep this Skill's scope, authorization, and acceptance gates.
<!-- tw-plugin-runtime-entry:end -->

Use a repository's verified build adapter when one exists; for new projects or standalone `.png / .json` cards, use the bundled [card project and vendored kits workflow](references/starter-project.md) (`scripts/tw_card.py`, backward-compatible with `scripts/starter.py`). Keep configuration, editable sources, and `dist/` artifacts separate.

Before writing files or building artifacts, invoke `$consult-tavernweave-library` under `sillytavern-card-pipeline` to load A0 and the relevant pipeline guides. Track static checks, offline pairs, live SillyTavern behavior, and author sign-off separately per [acceptance-ledger.md](references/acceptance-ledger.md); automation never sets `driver-accepted`.

## 1. Confirm target gate and read-only boundaries

- **Read-only inspection and verification**: `tw_card.py inspect <card>` and `tw_card.py check <project> <candidate>` perform zero disk writes or timestamp changes. Discover custom repository adapters without mutating files per [tool-adapter-contract.md](references/tool-adapter-contract.md).
- **Scoped delivery**: distinguish `source_iteration`, `live_watch`, `component_export` (route component-only exports to `$sillytavern-component-update`), `card_export`, and `public_release`. Do not repackage a whole card when only a single script or regex export was requested.

## 2. Single source of truth and vendored kits

Follow [configuration-contracts.md](references/configuration-contracts.md):
- `card.json` owns card metadata, runtime type (`text` or `mvu`), and vendored `kits` SHA-256 locks; `worldbook/manifest.json` owns book defaults (`scan_depth: 2`, bidirectional recursion disabled) and entry flags; headerless `.md` files own prose; `[InitVar]` owns initial state values.
- **Vendored kits (`kits/`)**: `init --with` and `add-kit` copy kit files into the project's `kits/` directory so exports stay reproducible across machines without depending on host-installed kit versions; upgrade kits explicitly via `update-kit`.
- **Default worldbook naming**: new projects bind `<Card Name> v<MajorVersion>` by default to prevent SillyTavern from silently skipping worldbook import when an older same-name book already exists.

## 3. Impact-scoped checks and atomic export

Choose checks by changed surface per [release-gate.md](references/release-gate.md):
- **Atomic staging and readback**: `tw_card.py export` writes candidate JSON and PNG into staging first, independently decodes PNG chunks (`chara`, plus `ccv3` parity whenever `ccv3` is present), verifies worldbook binding, effective script-folder inheritance, and regex flags, and updates `dist/<safe-name>.{png,json}` + `dist/.tw-state.json` + `dist/archive/<sha256>/` only when every check passes—preserving the previous valid artifact on error.
- For a map change, check the [$tw-25d-map-builder](../tw-25d-map-builder/SKILL.md) preview, asset paths, embedded entry, save isolation and return path. Keep the canonical export and readback here. A map compiler alone cannot verify the full card.
- **Live host boundary**: passing offline export proves artifact integrity, not browser execution. Close live import consent dialogs, remote mirror loading, and multi-turn state updates via `$sillytavern-runtime-debug` when host validation is in scope.

## 4. Handoff summary

Report concisely: primary card type and capability flags, verified JSON/PNG paths and SHA-256 digests, vendored kits vs host/remote dependencies, clean-host import prompts, and remaining unverified runtime or playtest checks.
