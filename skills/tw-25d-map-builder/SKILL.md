---
name: tw-25d-map-builder
description: Design, generate with available host image tools, inspect and assemble interactive 2.5D world maps, top-down multi-floor interiors and lighting or furnishing variants. Use for map tiles, building cutouts, stair registration, fog of war, shared sight, trails, avatar coordinates or a navigable rolecard atlas. Keep formal card delivery with the card pipeline.
---

# Interactive maps and floor plans

<!-- tw-guidance-entry:begin -->
## Shared communication

Apply [TW plain-language and guidance rules](../consult-tavernweave-library/references/communication-and-guidance.md): explain terms on first use, keep the user-selected 新人/入门/熟练/老手 level, and still explain needed changes and bugs at every level. Soul and prose modes never disable this baseline.
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## Plugin runtime

When this Skill runs through a plugin, cloud host, or remote machine, read [the plugin execution contract](../consult-tavernweave-library/references/plugin-runtime.md) at entry and apply its host, tool, and persistence checks before host-specific commands. Keep this Skill's scope, authorization, and acceptance gates.
<!-- tw-plugin-runtime-entry:end -->

## Choose the image source before spending quota

Prefer [Gemini Nano Banana 3](https://aistudio.google.com/docs/models/gemini-nano-banana-3) (`gemini-nano-banana-3`) for every map, relight, occlusion repair and interior. Check the tools and reference editing available in this session. If missing, hand off the originals, masks and prompts. Never silently switch to GPT Image. A user's explicit GPT trial applies only to that run. Stop generation as soon as the user ends trials. No automatic paid calls.

Use the [24-hour map and building workflow](references/lighting-and-layers.md). Lock a steep parallel projection and ground scale. Relight the same daylight master for a full day, then separate buildings and reconstruct hidden edges. Check the selected silhouette and the vacant ground before working through interiors one building at a time. Keep realistic and hand-drawn anime art separate. Start at native resolution.

## Start with the map the player needs

1. Resume existing design, assets and coordinate rules. For new work, establish what the player can do, an original setting or authorized references, target device and delivery surface. Follow [$consult-tavernweave-library](../consult-tavernweave-library/SKILL.md) and A0 before writes. Keep the working originals, the approved edits and the test output separate.
2. Choose only the stages requested. Lock one actual master, landmark IDs, camera, playable boundaries and map dimensions. Agree on the intended pilot before expensive batches. A good pilot is one outdoor view, a lighting change, an enterable building and a changed floor. Reuse current decisions.
3. Look for real image generation and reference editing in this host. When the chosen source is available and requested, make the images, inspect them and keep their prompts. If unavailable, offer the [prompt recipes](references/prompts.md) and a reference checklist. Never claim rendered art or exact registration from a prompt. No automatic downloads, installs, paid calls, LAN logging or edits to host preferences.
4. Use the [art and tooling guide](references/production.md) for angle, alignment, access, memory, layers, command lines and the optional local compiler. Review actual output dimensions and anchors before accepting a variant. A closed passage requires an art correction even when image checks pass.
5. Use [exploration and coordinates](references/exploration.md) for fog, near and far sight, discovery, team knowledge, travel and avatars. It includes a rectangular map and local floor example. Inspect the [example manifest](assets/examples/harbor.json) as input design, never as a verified playthrough.

## Source-specific denoising before alignment

**GPT Image** · [hehee9/gpt-image-restore](https://github.com/hehee9/gpt-image-restore) · tested at [bc9a9091](https://github.com/hehee9/gpt-image-restore/tree/bc9a90916a2213b14024b57e79be4773aa60c3ca). Use the local CPU `safe` preset on a copy of each original outdoor or indoor exposure. It leaves bright dots alone. Check the roof lines, stairs, tiny window lights and foliage at 1:1 before continuing. Keep the original if the cleanup damages detail. This external CLI is separate from TW. The adapter never downloads, installs or uploads anything.

**Gemini** · Skip denoising entirely. Retain the original bytes. For unknown or already processed images, use `original` until the source is known. Never infer the image provider from the client or art style.

Replace the three path placeholders with the actual skill directory, trusted local tool directory and test directory. Use a fresh output per series.

```sh
python -B "<skill-root>/scripts/prepare_map_art.py" --source gpt --script "<restore-root>/restore_gpt_image.py" --preset safe --input "<work>/day.png" "<work>/dusk.png" "<work>/night.png" "<work>/moon.png" --out "<work>/prepared"
python -B "<skill-root>/scripts/prepare_map_art.py" --source gemini --input "<work>/day.png" --out "<work>/originals"
```

## Connect the right owner

- For a sandbox or embedded viewer, use [$sillytavern-embedded-ui](../sillytavern-embedded-ui/SKILL.md). Start from [the lifecycle module](templates/tw_map_lifecycle_and_bridge_template.mjs) and [the exploration module](templates/tw_map_exploration.mjs). Keep redraw and cleanup local. Only publish confirmed gameplay changes through the project's existing state writer.
- For an existing card, preserve its identifiers, artwork ownership, history and save contract. Use [$tavern-card-builder](../tavern-card-builder/SKILL.md) for whole-card structure and [$sillytavern-card-pipeline](../sillytavern-card-pipeline/SKILL.md) for canonical builds and readback. A standalone map preview cannot replace that build. Ask [$sillytavern-runtime-debug](../sillytavern-runtime-debug/SKILL.md) to verify an actual host failure with the exact artifact.

## Report what was observed

Show original versus corrected art, any anchor drift, failed checks and exact coverage. Include a runnable local preview when requested and supported. Distinguish asset checks, simulated interactions, real host/device behavior and author approval. Flag missing assets or unverified interfaces. Never assume an image count, map scale, floor count, power system or transport from another story.
