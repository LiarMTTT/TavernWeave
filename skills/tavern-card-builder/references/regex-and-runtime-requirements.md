# Regex, Script, and Runtime Requirements

## Contents

1. Character-local regex rules
2. Tavern Helper script contracts
3. Packaging and dependency rules
4. Secondary model / API boundaries

## 1. Character-local regex rules

Before adding or editing a regex rule, define:
- Source text and SillyTavern render stage (prompt filter vs display output, raw vs markdown);
- Exact replacement output and message depth window;
- Behavior both during live token streaming and after message completion;
- Execution order and idempotence (running twice yields the same result as running once);
- Clean fallback when the pattern does not match.

Never use regex replacements to paper over broken MVU patches or leaked prompt instructions. Test raw, mid-stream, and completed message fixtures—especially on structured message pages ([message-content UI](../../sillytavern-embedded-ui/references/message-content-ui.md)), keeping prose outside matched blocks untouched.

## 2. Tavern Helper script contracts

For every packaged helper script, specify:
- Trigger event and teardown lifecycle across chat switches;
- Exact read/write scope (read-only status-bar UI scripts never write state);
- Duplicate-registration guards and single-flight retry handling;
- Timeout/error UI feedback when remote CDN mirrors stall.

Use `$sillytavern-api-reference` before writing host API calls, and use `$sillytavern-runtime-debug` to verify live execution in SillyTavern.

## 3. Packaging and dependency rules

Classify every regex, helper script, schema, loader, and host extension per [card-types-and-runtime-dependencies.md](card-types-and-runtime-dependencies.md):
- Card-required local regexes, schemas, and scripts -> `embedded_required`; block export if missing or disabled against contract.
- Pinned jsDelivr CDN imports (`testingcf.jsdelivr.net` / `cdn.jsdelivr.net`) -> `remote_runtime`; document automatic mirror fallback and retry rather than asking players to install npm packages locally.
- Equivalent regional loaders on legacy cards -> `regional_alternative`; retain all declared alternatives and enforce single-active policy.
- Host extensions (Tavern Helper) -> `host_required`; never treat `enabled: true` inside the PNG as proof that the player's browser executed the script.

## 4. Secondary model / API boundaries

Treat any extra updater model or external API as an explicit subsystem with documented privacy, cost, timeout, cancellation, and fallback behavior. Never embed API keys or credentials inside card payloads or sample projects.
