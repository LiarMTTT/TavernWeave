# A map the player can navigate

Use the [24-hour workflow](lighting-and-layers.md) for the default Gemini Nano Banana 3 route, scale checks, time, transparent lifts and interior power. The high-resolution tiling steps below are optional. No super-resolution model is required.

## Establish separate art directions

Open the assets actually used by the viewer. Compare the day overview, one native-size intersection, the vacant lots, an interior and its stairwell upstairs. If only a specification is available, say the artwork is unseen. Check how streets meet doors before judging the brushwork. Separate layout references, style keys, accepted masters and rejected drafts. A rejected draft can help locate a fault or recover approved geometry.

| Check | Hand-drawn anime map | Realistic map |
|---|---|---|
| Outdoors | Fine dark edges separate roofs, entrances, fences and curbs. Group foliage into painted shapes. Use restrained mineral greens, limestone and blue greys. | High, long-lens survey view. Full-size roofs, asphalt wear, variations in water depth and vegetation, one sun and coherent contact shadows. |
| Indoors | Dark hatched wall cuts, thin swing arcs, readable furniture contours, quiet floors, dark space beyond the cut. | Vertical architectural section with credible material scale, openings and shared landing light. Avoid a toy look. |
| Repair if | Foreground roofs hide lanes, orange grading covers the ground, doors vanish, or the image reads as a travel poster. | Perspective drops, focus blurs, contours look inked, specular effects obscure circulation or stairs become ramps. |

Share place IDs, orientation, routes, scale and anchors. Transfer layout between styles and derive lighting from a master in the chosen style. Compare at the same landmark and retain one gameplay state. See the [prompt recipes](prompts.md).

## Frame, streets and lots

1. Record canvas and world dimensions independently, north, road entries, shores, bridges, blocks, lots, accessible buildings and impassable regions. Keep source resolution, displayed size and metres distinct. `9:21` equals `3:7`, for example 2304×5376. 3060×5440 is `9:16`. A wider plan may suit 4:3. Use decoded dimensions. Do not stretch an approximate model result.
2. At small scale verify a high oblique view with uniform scale. Roofs and short facades should identify buildings. Trace intersections, both bridgeheads, pedestrian routes, pier connections, gates and return paths. Explain road endings. Do not cover broken routes with trees or allow clicks to cross water or cliffs. Seeing a road provides no pathfinding data.
3. Fix one daylight composition. Mark at least four distributed anchors plus all thresholds. Record units, image version and tolerances. Edit the original for dusk, night or unlit states. Blend only after checking alignment. Describe a two-state switch as such. The project owns the clock, outages, room lights and business rules.
4. For replaceable buildings, first reconstruct the vacant lot. Keep fences, paths, footings and curbs. Remove the original house, window glow and its cast shadow. Store a transparent building layer with offset, order, entrance, shadow, occlusion and light region. Separate foreground trees if needed. Check zero overlap only within mutually exclusive layers. A composite image alone does not provide removable buildings.
5. Record source and dimensions of each variant, clean base and building. Place the tiles in a common reference frame. Blink between layers at doorways, bridgeheads, windows, eaves, lights and shorelines. Measure drift before repairing, adapting presentation coordinates or disabling blending. Global similarity cannot establish doorway alignment.

## Walk the stairs

- Use the facade to establish street side, window count, wings and terrace per level. Note design choices for unseen walls. Use a vertical view with axes parallel to the frame. Preserve openings, swing zones, clear aisles, furnishings and drops outside windows.
- Fix corners, stair enclosure, openings, landing and guards. For example a returning stair may leave the left run on the ground floor and arrive at the right opening upstairs. Guard the exposed left edge there. Give the basement its own endpoints. Reverse the links for return trips. Two drawn flights need not be two active entrances. Match the actual stair type. Avoid copying street doors or exterior steps upstairs without a terrace.
- Change one use at a time, such as a chart cafe becoming a watch station. Keep shell, windows, stairs, kitchen, plumbing and paths. Measure door clearances, chair backs and landing space. Walk from the street into the hall, up, back, down, back and outside. Repair each obstruction locally.

## Optional local tools

Work from this skill directory. Replace `work` with an isolated test directory and choose fresh outputs. The compiler uses the Python standard library. Image tools also require Pillow and NumPy. Verify dependencies without installing them automatically. The names below are examples. Keep private originals, credentials, source trees and caches out of public assets.

```sh
python -B scripts/slice_and_blend_4k_tiles.py slice --input work/day.png --out-dir work/slices --grid 1x3 --overlap 0.15 --scale-hint 2
python -B scripts/slice_and_blend_4k_tiles.py merge --manifest work/slices/tiles_manifest.json --tiles-dir work/upscaled --scale 2 --output work/day-2x.png
python -B scripts/audit_map_cutouts.py --base-maps work/day.png work/night.png --manifest work/cutouts.json --report-out work/audit.json --heatmap-out work/overlap.png
python -B scripts/compile_tw_card_and_map.py --dev-src work/dev-src --mode inline --out-html work/preview.html
```

- The first command slices only. Independently upscale using the chosen project tool, inspect edges and put the results in a separate folder with the same names or supported scale suffixes. Specify the scale when merging. The default corrects colour in OKLab and feathers overlaps once. It cannot reconstruct a redrawn bridge. Merges beyond 24 million pixels are refused. Check available memory even below the limit.
- Distinguish the cutout manifest, tile manifest and [gameplay example](../assets/examples/harbor.json). The cutout example uses integer master pixels from the top left and manifest-relative files. Use the actual canvas size. By default every nonzero alpha counts. Investigate empty manifests, empty sprites, islands, out-of-bounds records, conflicting dimensions and overlap in exclusive sets. Review suspected stretched edges visually. A base-only audit cannot attest to building layers.

```json
{"canvas":[2304,5376],"cutouts":[{"id":"customs","file":"layers/customs.png","x":402,"y":3400}]}
```

- Use a dedicated `map.src.html`, local CSS and JS, `manifest.json` and a curated `assets/` folder. Use simple static relative module imports. Read `window.__TW_MANIFEST__` at runtime. Pre-bundle dynamic or cyclic imports with the project's own tools. `--mode vps --cdn-base` rewrites URLs only. Check hosting separately and process only authorized assets. Use the [card pipeline](../../sillytavern-card-pipeline/SKILL.md) to check the standalone view, embedded entry, full payload, extensions, old saves and new chats.
- Budget `width × height × 4` bytes per RGBA8 buffer. 2304×5376 is about 47.25 MiB. Decodes, transition images, canvases, back buffers and textures can coexist. Compressed size does not determine device headroom. Keep active and adjacent tiles, coalesce redraws, pause in the background and dispose listeners, timers, object URLs and canvases. Test memory, pan, pinch, back and reopen on the target device.

## Two coordinate systems in one index

Identify the revision in the viewer first. `cutoutFile` and `bbox4k` use image pixels. `maskFile` and `maskBox` use the hit-layer canvas. Audit listed records by folder, actual canvas and layer kind. Do not derive rounded local boxes from one global scale. Sizes here are examples. Use explicit report paths or an empty string for `--report-out` to suppress a detailed report. A narrow display-tile bleed prevents rendering cracks. Independent upscaling needs a separate overlap decision.

```sh
python -B scripts/audit_map_cutouts.py --manifest work/coordinates.json --cutouts-dir work/sprites --layer-kind cutout --canvas 2520x5880 --report-out work/sprites.json
python -B scripts/audit_map_cutouts.py --manifest work/coordinates.json --cutouts-dir work/masks --layer-kind mask --canvas 1800x4200 --report-out work/masks.json
```
