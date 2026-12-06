# Media asset and runtime conventions

Track audio, image, video, multimodal, and Live2D asset metadata directly in
the card's scripts, UI configuration, or concise design notes—without requiring
a standalone non-SillyTavern `media-manifest.json` paperwork file.

## Asset metadata and preload tiers

For every media asset referenced by a card, record and verify:

- **Stable `id`** and **`kind`**: `audio`, `image`, `video`, `multimodal`,
  `live2d-model`, `live2d-motion`, or `live2d-expression`. IDs must be unique;
  any `fallbackAssetId` must point to another existing asset and never to itself.
- **Provenance and source path**:
  - Local assets use a safe relative path under the maintained media root;
  - Remote assets use HTTPS (optionally noting expected byte size or immutable
    SHA-256). Static review never downloads or executes remote media.
- **Preload tier (`preload`)**: `eager`, `lazy`, or `on-demand`. Keep `eager`
  preloads minimal; keep optional tracks, videos, and large art `lazy` or
  `on-demand`, and never treat a remote asset of unknown byte size as an eager
  blocking preload.
- **Lifetime (`lifetime`)**: `card`, `chat`, or `message`—matching the teardown
  boundary in [audio-and-live2d-lifecycle.md](audio-and-live2d-lifecycle.md).

Preserve unknown metadata keys when editing existing card scripts or configs.

## Audio block

When configuring Tavern Helper audio channels:

- Supported channels are `bgm` and `ambient`.
- Modes are `repeat_one`, `repeat_all`, `shuffle`, and `play_one_and_stop`;
  volume is `0`–`100`.
- Apply partial settings updates (`enabled`, `mode`, `muted`, `volume`) and
  avoid wiping or replacing the player's existing playlists unless the user
  explicitly requested replacement.

## Live2D block

When integrating Live2D:

- Declare the target `provider` (named adapter or host extension), expected
  `runtimeGlobal`, `versionProbe`, required `modelAssetIds`, and a static
  `fallbackAssetId`.
- TavernWeave does not claim a universal built-in host Live2D API. Probing
  provider readiness, isolating adapter calls inside a provider-specific
  component, and falling back cleanly to a static portrait when the extension
  is absent are mandatory and require installed-runtime evidence.
