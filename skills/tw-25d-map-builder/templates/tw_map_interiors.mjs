import { buildingLight } from './tw_map_lighting.mjs';
import { frameSize, paintMapHour } from './tw_map_frames.mjs';

// One registered exposure set per floor and refit. Room paths are in that
// floor's local pixels. Caller owns the game clock, switch state and writes.
export function paintFloorHour(ctx, frames, time, {
  building, floor, rooms = [], grid = true, overrides = new Map(),
} = {}) {
  const { width, height } = frameSize(frames);
  if (!building?.id || !floor?.id || !Array.isArray(rooms))
    throw new TypeError('Supply a building, floor and local room list');
  const key = (...ids) => ids.map(encodeURIComponent).join('/');
  const floorKey = key(building.id, floor.id);
  const seen = new Set();
  function resolve(room) {
    const id = room ? key(building.id, floor.id, room.id) : floorKey;
    const override = overrides.get(id) ?? overrides.get(floorKey) ?? overrides.get(key(building.id));
    const config = { ...building, ...floor, ...room, id };
    const local = config.windowless ? { ...time, day: 0, dusk: 0, night: 1 } : time;
    return { path: room?.path, windowless: Boolean(config.windowless),
      level: buildingLight(config, local, { grid, override }) };
  }
  const base = resolve();
  const zones = rooms.map(room => {
    if (!room?.id || !room.path || seen.has(room.id))
      throw new TypeError('Each room needs a unique id and a registered path');
    seen.add(room.id);
    return resolve(room);
  });
  const clock = { ...time, street: base.level };
  const enclosed = { ...clock, day: 0, dusk: 0, night: 1, tint: [0, 0, 0, 0] };
  ctx.save();
  try {
    ctx.clearRect(0, 0, width, height);
    paintMapHour(ctx, frames, base.windowless ? enclosed : clock,
      zones.filter(zone => zone.windowless === base.windowless));
    for (const zone of zones) {
      if (zone.windowless === base.windowless) continue;
      ctx.save();
      try {
        ctx.clip(zone.path, 'evenodd');
        paintMapHour(ctx, frames, { ...(zone.windowless ? enclosed : clock), street: zone.level });
      } finally { ctx.restore(); }
    }
  } finally { ctx.restore(); }
  return { level: base.level, rooms: zones.map((zone, index) => ({ id: rooms[index].id, level: zone.level })) };
}
