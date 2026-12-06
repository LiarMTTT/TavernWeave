---
name: sillytavern-media-live2d-runtime
description: >-
  Validate and plan SillyTavern rolecard audio, image, video, multimodal, and Live2D
  assets with explicit provenance, preload, binding, capability, fallback, and
  lifecycle contracts. Use when the task requires media planning, Tavern Helper audio
  wiring, Live2D adapter boundaries, preload discipline, or real-host acceptance plans
  without downloading or executing remote media.
---

# SillyTavern Media and Live2D Runtime

<!-- tw-guidance-entry:begin -->
## Shared communication

Apply [TW plain-language and guidance rules](../consult-tavernweave-library/references/communication-and-guidance.md): explain terms on first use, keep the user-selected 新人/入门/熟练/老手 level, and still explain needed changes and bugs at every level. Soul and prose modes never disable this baseline.
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## Plugin runtime

When this Skill runs through a plugin, cloud host, or remote machine, read [the plugin execution contract](../consult-tavernweave-library/references/plugin-runtime.md) at entry and apply its host, tool, and persistence checks before host-specific commands. Keep this Skill's scope, authorization, and acceptance gates.
<!-- tw-plugin-runtime-entry:end -->

Manage rolecard audio, image, video, and Live2D assets directly in the card's scripts and UI without requiring separate non-SillyTavern JSON manifest paperwork. Keep static review network-free and verify actual playback, decoding, and WebGL rendering in a live host gate.

## 1. Asset inventory, Tavern Helper audio, and Live2D lifecycle

Read [media-manifest-contract.md](references/media-manifest-contract.md) for asset metadata conventions and [audio-and-live2d-lifecycle.md](references/audio-and-live2d-lifecycle.md) before wiring events:

1. **Asset & preload hygiene**: use HTTPS or local assets, keep initial eager preloads minimal, lazy-load optional media on demand, and never mark remote assets of unknown size as eager-preload blockers.
2. **Tavern Helper audio channels**: operate only on supported `bgm` and `ambient` channels with partial settings updates, preserving the player's existing playlists unless replacement is explicitly requested.
3. **Live2D & teardown safety**: never assume a single universal built-in Live2D global—probe the actual host extension/provider, provide a clean static-portrait fallback when absent, and pair every audio playback or Live2D mount with `pagehide` / chat-switch teardown so listeners and WebGL contexts do not leak.

## 2. Live-host boundaries and resources

Static review cannot prove MIME/CORS headers, browser autoplay policy, audio track switching, WebGL context health, or mobile memory behavior: route live checks to `$sillytavern-runtime-debug`, card-wide size audits to `$sillytavern-rolecard-performance`, and single-script hot exports to `$sillytavern-component-update`.

- [media-manifest-contract.md](references/media-manifest-contract.md): asset, provenance, audio, and Live2D field guide.
- [audio-and-live2d-lifecycle.md](references/audio-and-live2d-lifecycle.md): event binding, teardown, fallback, and live acceptance rules.
