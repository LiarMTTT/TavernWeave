import { TWPixelHitTester } from './tw_map_lifecycle_and_bridge_template.mjs';
import { buildingLight } from './tw_map_lighting.mjs';
import { frameSize, paintMapHour, paintMapSprite } from './tw_map_frames.mjs';

function checkSize(image, expected) {
  const w = image?.naturalWidth ?? image?.width;
  const h = image?.naturalHeight ?? image?.height;
  if (w !== expected[0] || h !== expected[1])
    throw new RangeError('Sprite or backing atlas does not match the manifest');
}

export function buildingPath(row, makePath = () => new Path2D()) {
  const path = makePath();
  for (const ring of [row.outline, ...(row.holes ?? [])]) {
    if (ring.length < 3) throw new RangeError('Expected a closed silhouette');
    path.moveTo(...ring[0]);
    for (const point of ring.slice(1)) path.lineTo(...point);
    path.closePath();
  }
  return path;
}

// Input coordinates are local CSS pixels; all crops use the master, including
// while lifted. Always pass a visibility predicate if exploration is enabled.
export class TWBuildingLayers {
  constructor(bundle, mask, patches, {
    hitTester = new TWPixelHitTester(),
    makeCanvas = () => document.createElement('canvas'),
    makePath,
    restored = new Map(),
  } = {}) {
    const { width, height } = frameSize(patches);
    checkSize(mask, bundle.atlas);
    if (width !== bundle.atlas[0] || height !== bundle.atlas[1])
      throw new RangeError('Unexpected lift patch dimensions');
    this.size = bundle.canvas;
    this.patches = patches;
    this.hitTester = hitTester;
    this.byId = new Map();
    for (const row of bundle.buildings) {
      const s = row.sourceRect;
      if (!row.id || this.byId.has(row.id) || !s ||
          ![row.x, row.y, row.width, row.height, s.x, s.y].every(Number.isSafeInteger) ||
          Math.min(row.x, row.y, s.x, s.y) < 0 || Math.min(row.width, row.height) <= 0 ||
          s.width !== row.width || s.height !== row.height ||
          row.x + row.width > this.size[0] || row.y + row.height > this.size[1] ||
          s.x + s.width > width || s.y + s.height > height)
        throw new RangeError('Invalid or duplicate building crop: ' + row.id);
      // Visible and restored masks are deliberately independent. A tree over
      // a roof must still be clickable at rest, but cannot notch the lifted roof.
      const full = restored.get(row.id);
      if (row.occluded && !full) throw new Error('Missing complete redraw for ' + row.id);
      let pose;
      if (full) {
        const { x, y, frames } = full;
        const { width: w, height: h } = frameSize(frames);
        if (![x, y].every(Number.isSafeInteger) || x >= row.x + row.width || y >= row.y + row.height ||
            x + w <= row.x || y + h <= row.y)
          throw new RangeError('Restored pose is not anchored to ' + row.id);
        pose = { id: row.id, x, y, width: w, height: h, frames, image: frames.day };
      }
      this.byId.set(row.id, { ...row, pose, image: mask, path: buildingPath(row, makePath) });
    }
    this.repairs = makeCanvas();
    this.repairs.width = width;
    this.repairs.height = height;
    this.cutout = makeCanvas();
    this.cached = null;
    this.selected = null;
    this.hover = null;
  }

  select(id = null) {
    if (id !== null && !this.byId.has(id)) throw new RangeError('Unknown map object');
    this.selected = id;
    this.hover = null;
    return this.byId.get(id) ?? null;
  }

  // The clock is independent of exploration. Repaint only after changing its
  // inputs. The output is an opaque native-size backing canvas for pan/zoom.
  expose(ctx, frames, time, { grid = true, overrides = new Map() } = {}) {
    const { width, height } = frameSize(frames);
    checkSize(ctx.canvas, this.size);
    if (width !== this.size[0] || height !== this.size[1])
      throw new RangeError('Different crop: check the master image');
    const zones = [];
    for (const row of this.byId.values()) {
      row.level = buildingLight(row, time, { grid, override: overrides.get(row.id) });
      zones.push(row);
    }
    const clock = grid ? time : { ...time, street: 0 };
    paintMapHour(ctx, frames, clock, zones);
    const under = this.repairs.getContext('2d');
    paintMapSprite(under, this.patches, clock, clock.street);
    this.clock = clock;
    this.cached = null;
  }

  hit(point, rect, { lift = 0, visible = () => true } = {}) {
    if (!(rect.width > 0 && rect.height > 0)) return null;
    const x = (point.x - rect.left) * this.size[0] / rect.width;
    const y = (point.y - rect.top) * this.size[1] / rect.height;
    const raised = this.byId.get(this.selected);
    if (raised && lift > 0 && visible(raised)) {
      const id = this.hitTester.hitTest(x, y + lift * this.size[1] / rect.height, [raised.pose ?? raised]);
      if (id !== null) return id;
    }
    const layers = [...this.byId.values()].filter(row => (!lift || row !== raised) && visible(row));
    return this.hitTester.hitTest(x, y, layers);
  }

  sprite(scene, row) {
    if (this.cached === row) return this.cutout;
    const { x, y, width: w, height: h, sourceRect: s } = row.pose ?? row;
    this.cutout.width = w;
    this.cutout.height = h;
    const gc = this.cutout.getContext('2d');
    if (row.pose) {
      if (!this.clock) throw new Error('Expose the map before drawing restored buildings');
      paintMapSprite(gc, row.pose.frames, this.clock, row.level);
    } else {
      gc.drawImage(scene, x, y, w, h, 0, 0, w, h);
      gc.globalCompositeOperation = 'destination-in';
      gc.drawImage(row.image, s.x, s.y, w, h, 0, 0, w, h);
      gc.globalCompositeOperation = 'source-over';
    }
    this.cached = row;
    return this.cutout;
  }

  // Call after the full map and before fog, routes, names and player avatars.
  draw(ctx, scene, rect, { lift = 0, visible = () => true, dpr = 1 } = {}) {
    const sx = rect.width / this.size[0], sy = rect.height / this.size[1];
    for (const id of new Set([this.hover, this.selected])) {
      const row = this.byId.get(id);
      if (!row || !visible(row)) continue;
      const s = row.sourceRect, selected = id === this.selected;
      const rise = selected ? lift : 0;
      const pose = row.pose ?? row;
      const x = rect.left + pose.x*sx, y = rect.top + pose.y*sy;
      const w = pose.width*sx, h = pose.height*sy;
      const sprite = this.sprite(scene, row);
      ctx.save();
      try {
        if (rise > 0) {
          ctx.drawImage(this.repairs, s.x, s.y, s.width, s.height,
            rect.left + row.x*sx, rect.top + row.y*sy, s.width*sx, s.height*sy);
          ctx.shadowColor = 'rgba(7, 22, 31, .92)';
          ctx.shadowOffsetY = (rise + 3) * dpr;
          ctx.shadowBlur = Math.min(18, rise + 4) * dpr;
          ctx.drawImage(sprite, x, y-rise, w, h);
        }
        ctx.shadowOffsetY = 0;
        ctx.shadowColor = selected ? '#ffd477' : '#fff2bc';
        ctx.shadowBlur = (selected ? 11 : 7) * dpr;
        ctx.drawImage(sprite, x, y-rise, w, h);
        ctx.shadowBlur = 2.5 * dpr;
        ctx.drawImage(sprite, x, y-rise, w, h);
      } finally {
        ctx.restore();
      }
    }
  }

  destroy() {
    this.byId.clear();
    this.cached = this.selected = this.hover = this.patches = this.clock = null;
    this.cutout.width = this.cutout.height = this.repairs.width = this.repairs.height = 0;
  }
}
