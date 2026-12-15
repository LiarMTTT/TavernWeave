// All four opaque layers use the same origin and pixel dimensions.
// Use a dedicated backing canvas and repaint it only on an art, power or clock change.
export function frameSize(frames) {
  let width, height;
  for (const key of ['day', 'dusk', 'night', 'moon']) {
    const image = frames?.[key];
    const w = image?.naturalWidth ?? image?.width;
    const h = image?.naturalHeight ?? image?.height;
    if (!Number.isInteger(w) || !Number.isInteger(h) || Math.min(w, h) < 1)
      throw new TypeError('Missing or undecoded frame: ' + key);
    if (width !== undefined && (width !== w || height !== h))
      throw new RangeError('Unregistered dimensions for ' + key);
    width = w;
    height = h;
  }
  return { width, height };
}

// Source-over on an opaque result. To go from a partially lit surface to a
// darker one we need (current-target)/current of the unlit source and vice versa.
export function powerLayer(current, target) {
  if (![current, target].every(x => Number.isFinite(x) && x >= 0 && x <= 1))
    throw new RangeError('Power levels must be between 0 and 1');
  if (target === current) return null;
  if (target < current) return { source: 'moon', alpha: (current-target)/current };
  return { source: 'night', alpha: (target-current)/(1-current) };
}

export function gradeScene(ctx, width, height, tint) {
  const [r, g, b, alpha] = tint;
  if (alpha <= 0) return;
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.fillStyle = 'rgb(' + [r,g,b].map(Math.round).join(',') + ')';
  ctx.fillRect(0, 0, width, height);
  ctx.restore();
}

// Paint the night subscene first, so windows are modulated independently of
// the streets. Clip to registered silhouettes, never to a circle around a pin.
// Zones have a Path2D and a level (0..1 relative to the illuminated night).
export function paintMapHour(ctx, frames, time, zones = []) {
  const { width, height } = frameSize(frames);
  const { day, dusk, night, street, tint } = time;
  if (![day, dusk, night, street].every(x => Number.isFinite(x) && x >= 0 && x <= 1)
      || Math.abs(day+dusk+night-1) > 1e-6) throw new RangeError('Invalid clock weights');
  function layer(image, opacity) {
    if (opacity <= 0) return;
    ctx.globalAlpha = opacity;
    ctx.drawImage(image, 0, 0);
  }
  ctx.save();
  try {
    ctx.globalCompositeOperation = 'source-over';
    if (night > 0) {
      if (street < 1) layer(frames.moon, 1);
      layer(frames.night, street);
      for (const zone of zones) {
        const over = powerLayer(street, zone.level);
        if (!over) continue;
        if (!zone.path) throw new TypeError('A controlled window needs a registered path');
        ctx.save();
        try {
          ctx.clip(zone.path, 'evenodd');
          layer(frames[over.source], over.alpha);
        } finally { ctx.restore(); }
      }
    }
    if (dusk > 0) layer(frames.dusk, dusk / (night+dusk));
    layer(frames.day, day);
    gradeScene(ctx, width, height, tint);
  } finally {
    ctx.restore();
  }
}

// Aligned RGBA crops share a single silhouette. Add premultiplied samples on
// a clear canvas so a partially transparent eave stays equally thin at dusk.
export function paintMapSprite(ctx, frames, time, level) {
  const { width, height } = frameSize(frames);
  const { day, dusk, night, tint } = time;
  if (![day, dusk, night, level].every(n => Number.isFinite(n) && n >= 0 && n <= 1)
      || Math.abs(day + dusk + night - 1) > 1e-6) throw new RangeError('Invalid sprite exposure');
  ctx.save();
  try {
    ctx.clearRect(0, 0, width, height);
    ctx.globalCompositeOperation = 'lighter';
    for (const [image, weight] of [[frames.day, day], [frames.dusk, dusk],
      [frames.night, night * level], [frames.moon, night * (1 - level)]]) {
      if (!weight) continue;
      ctx.globalAlpha = weight;
      ctx.drawImage(image, 0, 0);
    }
    ctx.globalCompositeOperation = 'source-atop';
    gradeScene(ctx, width, height, tint);
  } finally { ctx.restore(); }
}
