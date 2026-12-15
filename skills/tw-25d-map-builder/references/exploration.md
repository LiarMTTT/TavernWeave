# Exploration, sight, portraits and floors

## Coordinates and selection

Use the [harbour manifest](../assets/examples/harbor.json) and [exploration module](../templates/tw_map_exploration.mjs). This example is 420 by 980 metres with 9 columns and 21 rows, eight public stops, reversible footpaths, three independent floors and asset names for two styles. Supply authorized art. Replace place names and story details as needed. Use the example as `manifest.json`, place the module next to the page and put the snippet in a local module script.

- Use a top-left origin with positive right and down axes. Store `mapId + spaceId + x + y` per actor. Both normalized coordinates are in [0,1]. Multiply by width and height separately for metres. A 20 by 15 metre floor has centre (10, 7.5). A 12 by 12 grid runs from A1 to L12 including the bottom corner. Round for presentation only.
- Transform against the displayed image rectangle in CSS pixels including margins, zoom and pan. Keep pixel density on the rendering surface. Points in margins return null. If art requires calibration, apply a forward and inverse display transform and leave saved coordinates intact. Selecting, panning, previewing routes or switching art must not change actors, time or exploration.
- Connect spaces via portals. The example links the outside stop to 1F via `front`, with bidirectional stairs `upper` and `lower`. A threshold can differ from a stopping point. Switch to local coordinates indoors. Restore the stop and outdoor camera on return. A refit keeps its floor ID. Block missing art or show an explicit fallback. Reproject all layers and portraits after rotation.

```js
import { createExploration, createMapSpace, project, selectPoint, groupVisibleAvatars } from './tw_map_exploration.mjs';
const spec = window.__TW_MANIFEST__;
const runId = 'local-run-1';
const area = createExploration({ ...spec, runId });
const here = spec.locations.find(p => p.id === spec.start);
const player = { id:'p', kind:'player', name:'Lin', known:true, connected:true,
  x:here.x, y:here.y, spaceId:spec.spaceId, sightMeters:42 };
area.snapshot({ actors:[player], timelineMinutes:540, locations:spec.locations });
const rect = { left:12, top:-150, width:360, height:840 };
const screen = project(player, rect);
const selection = selectPoint(screen, rect);
const groups = groupVisibleAvatars(area.visibleActors());
const room = createMapSpace({ ...spec.rooms[0], mapId:spec.mapId });
const firstFloorCenter = room.normalize({ x:10, y:7.5 });
const link = spec.routes.find(r => r.from === here.id);
const target = spec.locations.find(p => p.id === link.to);
const steps = link.via.map(([x,y]) => ({x,y}));
function afterConfirmedMove() {
  area.travel(player.id, [here, ...steps, target], area.timeline() + link.minutes);
  return area.save();
}
```

Nothing calls `afterConfirmedMove` automatically. Call it once after gameplay confirms this route, then let the existing state owner save the new actor state and exploration record. Get a fresh starting point for the next move. A local sandbox confirmation is not a host receipt.

## Visibility and knowledge

| Layer | Rule |
|---|---|
| Fog | `landPolygons` is the union of explorable polygons, defaulting to the rectangle. `fogMask()` returns alpha at cell centres, 255 on unexplored land and 0 on water or explored land. `fraction()` counts land cells at the configured `resolution`. `fogAt()` checks the original coast. The raster may differ by about half a cell at its edges. |
| Sight | The player and known connected allies share sight. Near range uses `sightMeters`. Far range uses `farSightMeters` or three times near range by default. Far range reveals terrain only. Ordinary known actors outside near range and unknown actors even nearby remain hidden. Disabling fog changes rendering only. |
| Discovery | Remember explicit `discovered` locations independently. Seeing terrain does not teach names. Render `locations()` and `visibleActors()` only. Do not populate hidden elements, lists or tooltips with unknown actors or places. Keep actual secrets on the authoritative side. |
| Travel | `snapshot` observes current positions without inferring a route. `travel` accepts a confirmed polyline starting at the observer, exposing terrain along it. Use snapshots for teleportation, changing floors or skipping time. Loss of contact stops new sharing while preserving received terrain and routes. |
| Trails | Clip to the last 30 story minutes by default, allocating time by segment length. `visibleRoutes()` shows received history. Restore the matching save when switching branches, chats or loading the past. Moving the current clock backwards clips routes but cannot undo exploration. |

## Portraits and lifecycle

Filter by visibility first. Use `groupVisibleAvatars` to collect same-space positions at display precision and preserve each member’s raw coordinates. Use `TWLeaderLineOverlay` in the [UI module](../templates/tw_map_lifecycle_and_bridge_template.mjs) to place screen-space portrait cards and lines around toolbars, safe areas and inputs. Offer expansion on crowded views. Do not displace the ground position. Use `TWPixelHitTester` to test intrinsic image pixels in descending order, passing through transparent regions. Pan, selection and pinch must be mutually exclusive. Suppress the release tap after pinching.

`TWMapLifecycleGuard` owns invalidation, timers, canvases and cleanup. Unbind owned listeners and revoke object URLs on disposal. Supply storage or host adapters explicitly. Do not assume a parent window or duplicate the state writer. Changing portrait visibility cannot drive story state.

`save()` returns version 1 exploration, known places, recent routes and story time. The host owns actors. Validate map, floor, branch `runId`, geometry and resolution on load, then restore an actor snapshot. Other projects’ v2 saves need an explicit conversion on a backed-up copy. Test units, actor IDs, old saves, branch changes and reopening. Radius-based sight has no wall occlusion or pathfinding. Apply room or visibility constraints before exposing information if walls must block sight.
