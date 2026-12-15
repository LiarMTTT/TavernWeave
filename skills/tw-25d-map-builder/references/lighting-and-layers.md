# A day on the map, lifted buildings and interiors

## Choose the tool

Prefer [Gemini Nano Banana 3](https://aistudio.google.com/docs/models/gemini-nano-banana-3). Pass only models actually available for this step in the host to `--available`. Omit it when unavailable and hand off originals, masks and [prompts](prompts.md). Use `--gpt-trial` only for an explicitly requested GPT trial, with `--available gpt-image` when present. The offline plan never discovers clients, makes network requests or generates art. Confirm permission and cost separately. Preserve Gemini originals. See [the skill entry](../SKILL.md) for light GPT cleanup.

Replace `<skill-root>` and `<work>` with the skill and test directories. Use fresh outputs. Planning and scale checks need only standard Python. Registration and extraction use NumPy and OpenCV with SIFT. Sheet keying also needs Pillow. Never auto-install dependencies.

```sh
python -B "<skill-root>/scripts/plan_map_art.py" --available gemini-nano-banana-3
```

## Establish ground scale, then a complete day

1. Pick independent realistic and hand-drawn anime masters. Lay out streets and parcels in metres. Start with a steep parallel projection about 70° down from horizontal along the north/south axis. Size buildings from footprints. Compare equal ground lengths with the same orientation at the top, middle and bottom. Keep foreground houses to scale. Use 90° overhead interiors.
2. In `survey.json` supply `canvas` in pixels, matching `worldMeters` width and depth, `elevationDegrees` (default 90), relative `tolerance` and a `samples` array. Measure both axes in each band. Example entry `{"id":"north","y":150,"widthPx":100,"widthMeters":10,"depthPx":94,"depthMeters":10}`. Exclude façades, diagonal bounds and margins. The tool checks supplied numbers. Rework the master if ground scale changes with depth.
3. Edit the same daylight master separately for dusk, illuminated night and moonlit blackout. Use `day.png`, `dusk.png`, `night.png` and `moon.png` with identical dimensions in 8-bit RGB. Lock thresholds, piers, roof edges and steps. Registration corrects small shifts. Redraw structural changes. Check `registration.json` and individual anchors for ghosting. No upscaling required.

```sh
python -B "<skill-root>/scripts/check_map_scale.py" --input "<work>/survey.json" --report "<work>/scale.json"
python -B "<skill-root>/scripts/register_map_frames.py" --day "<work>/day.png" --frame "dusk=<work>/dusk.png" --frame "night=<work>/night.png" --frame "moon=<work>/moon.png" --out "<work>/frames"
```

4. Use the [clock](../templates/tw_map_lighting.mjs) and [compositor](../templates/tw_map_frames.mjs) for 24 hourly rows interpolated by minute through midnight. Distinguish four original exposures from interpolated hours. The sample preserves pure dusk at 17:30. Supply separate artwork where a story hour requires it. Keep street lights, window lights and opening hours separate. Put switchable light in the illuminated night frame only to prevent blackout leaks.

## Separate the resting and raised silhouettes

- In `outlines.json` set pixel `canvas` dimensions and a `buildings` array. Give each building an `id`, visible `outline` in master pixel pairs, optional `holes` rings, `lightingProfile`, `backup` and `occluded`. Trace visible pixels only. Exclude trees, other roofs and cast shadows. Resting masks must not overlap.
- On the same canvas remove only the target and its cast shadow. Repaint the courtyard, road and foundation while preserving foreground objects. Put all four clean exposures with matching filenames in `clean`. Omitting `--plates` gives a provisional local fill. Hidden geometry still needs a complete redraw.
- Set `occluded: true` for obscured buildings. Allow about 20% extra crop space. Use a mask edit or layer separation if available. Prompt “Isolate this building. Complete wall bases, eaves and stairs hidden by trees and neighbouring roofs. Preserve visible pixels, camera and ground contact. Transparent background, no terrain, cast shadows or surroundings.” Prefer transparent output. Use the second command for white-backed sheets. Check white walls, pale tiles and cell edges. Match crops and alpha across exposures, align ridge and foundations, record the new crop origin `x,y` on the master.

```sh
python -B "<skill-root>/scripts/extract_map_buildings.py" --frames "<work>/frames" --outlines "<work>/outlines.json" --plates "<work>/clean" --out "<work>/layers"
python -B "<skill-root>/scripts/key_map_sprites.py" --input "<work>/sheet.png" --cols 2 --rows 1 --ids bell cafe --out "<work>/redrawn"
```

- The first command outputs `buildings.json`, resting atlases, time-specific repair atlases and building crops. Hit-test visible pixels at rest. Glow along the complete alpha on hover. Patch the original site, then draw the lifted selection last with a shadow. Hit-test its new silhouette. Selecting blank space clears it. A flagged building with no completed pose raises an error. Review overlaps, edges, light and reset before starting interiors.

## Work through interiors by building, floor and refit

Create the same four exposures per interior refit. Share the world clock. Keep stair landings, doors, windows, structural walls and coordinates fixed on each floor. Use disjoint paths in local floor pixels. Look up switches in room, floor, building, then schedule order. Only `backup: true` can supply power during outages. Use `windowless: true` for a room that uses the lit and unlit indoor pair all day. Add a separate lamp layer for independent daytime switching.

### Integration example

This fragment runs in the host renderer. Load `bundle` from the building manifest and `mask` from the resting atlas. Decode `patches`, `outdoorFrames`, `bellFrames` and `floorFrames` as four sets of `day/dusk/night/moon` images. Use a native-size map context `scene`, screen context `display`, floor context `indoor` and room Path2D `deskPath`. Keep `rect`, `point` and `lift` in the same local CSS pixels. Pass pixel ratio `dpr` and an exploration predicate `visible`. Replace coordinates and IDs.

```js
import { lightingAt } from './tw_map_lighting.mjs';
import { TWBuildingLayers } from './tw_map_buildings.mjs';
import { paintFloorHour } from './tw_map_interiors.mjs';

const restored = new Map([['bell', { x: 148, y: 42, frames: bellFrames }]]);
const layers = new TWBuildingLayers(bundle, mask, patches, { restored });
const grid = false;
const time = lightingAt(21 * 60 + 15, { grid });
const overrides = new Map([['bell', false], ['bell/1F/desk', true]]);
layers.expose(scene, outdoorFrames, time, { grid, overrides });
function pick(point) {
  layers.select(layers.hit(point, rect, { lift, visible }));
  redraw();
}
function paintBuildings() {
  layers.draw(display, scene.canvas, rect, { lift, visible, dpr });
}
paintFloorHour(indoor, floorFrames, time, {
  grid, overrides, building: { id: 'bell' }, floor: { id: '1F' },
  rooms: [{ id: 'desk', path: deskPath, backup: true }]
});
```

Call `expose` after time, image or power changes. On pointer move update `layers.hover` with `hit`. In `redraw` paint the map, call `paintBuildings` and then draw fog, paths and avatars. Call `pick` on click or tap without requiring hover. Remove listeners and call `layers.destroy()` on exit. Selection affects the UI only. Follow [exploration](exploration.md) for movement and saves.
