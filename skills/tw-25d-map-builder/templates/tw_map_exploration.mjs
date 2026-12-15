// Normalized positions are the authority. Distance and exposure use the physical
// dimensions of each space, including rectangular maps. No DOM or host writes.
function check(ok, reason) {
  if (!ok) throw new RangeError(reason);
}
function nonempty(value, key) {
  check(typeof value === 'string' && value.trim() && value.length <= 160, key);
  return value;
}
function finite(value, key, lo = 0, hi = Infinity) {
  check(Number.isFinite(value) && value >= lo && value <= hi, key);
  return value;
}
function integer(value, key, lo, hi) {
  check(Number.isInteger(value) && value >= lo && value <= hi, key);
  return value;
}
function point(p) {
  check(p && typeof p === 'object', 'position');
  return { x: finite(p.x, 'x', 0, 1), y: finite(p.y, 'y', 0, 1) };
}
function vertices(raw) {
  check(Array.isArray(raw) && raw.length >= 3 && raw.length <= 512, 'land polygon');
  const list = raw.map(([x, y]) => point({ x, y }));
  const area = list.reduce((n, p, i) => {
    const b = list[(i + 1) % list.length];
    return n + p.x * b.y - p.y * b.x;
  }, 0);
  check(Math.abs(area) > 1e-10, 'flat land polygon');
  return list;
}
function columnName(i) {
  let name = '';
  for (let n = i + 1; n; n = Math.floor((n - 1) / 26)) name = String.fromCharCode(65 + (n - 1) % 26) + name;
  return name;
}

export function createMapSpace({ mapId, spaceId, widthMeters, heightMeters, columns = 12, rows = 12 }) {
  nonempty(mapId, 'mapId');
  nonempty(spaceId, 'spaceId');
  finite(widthMeters, 'widthMeters', 0.001, 1e9);
  finite(heightMeters, 'heightMeters', 0.001, 1e9);
  integer(columns, 'columns', 1, 1024);
  integer(rows, 'rows', 1, 1024);
  function grid(at) {
    const { x, y } = point(at);
    return columnName(Math.min(columns - 1, Math.floor(x * columns))) + (1 + Math.min(rows - 1, Math.floor(y * rows)));
  }
  function meters(at) {
    const { x, y } = point(at);
    return { x: x * widthMeters, y: y * heightMeters };
  }
  function normalize(local) {
    return point({ x: finite(local.x, 'local x', 0, widthMeters) / widthMeters,
      y: finite(local.y, 'local y', 0, heightMeters) / heightMeters });
  }
  return Object.freeze({ mapId, spaceId, widthMeters, heightMeters, columns, rows, grid, meters, normalize });
}

// A view is the actual displayed image rectangle in CSS pixels, including
// letterboxing, zoom and pan. A click in a margin must not snap to a border.
function checkView(v) {
  check(v && Number.isFinite(v.left) && Number.isFinite(v.top) &&
    Number.isFinite(v.width) && v.width > 0 && Number.isFinite(v.height) && v.height > 0, 'view');
}
export function project(at, view) {
  checkView(view);
  const { x, y } = point(at);
  return { x: view.left + x * view.width, y: view.top + y * view.height };
}
export function selectPoint(screen, view) {
  checkView(view);
  const x = (screen.x - view.left) / view.width, y = (screen.y - view.top) / view.height;
  return x >= 0 && x <= 1 && y >= 0 && y <= 1 ? { x, y } : null;
}
export function groupVisibleAvatars(visible, digits = 3) {
  integer(digits, 'display precision', 0, 12);
  const grouped = new Map();
  for (const actor of visible) {
    const { x, y } = point(actor);
    const key = JSON.stringify([actor.spaceId, x.toFixed(digits), y.toFixed(digits)]);
    if (!grouped.has(key)) grouped.set(key, { key, x, y, actors: [] });
    grouped.get(key).actors.push({ ...actor });
  }
  return [...grouped.values()];
}

// Rendering uses a grid. Clicks must still respect the actual shoreline.
function insidePolygon(p, vertices) {
  let inside = false;
  for (let i = 0, j = vertices.length - 1; i < vertices.length; j = i++) {
    const a = vertices[j], b = vertices[i];
    const dx = b.x - a.x, dy = b.y - a.y;
    const cross = (p.x - a.x) * dy - (p.y - a.y) * dx;
    if (Math.abs(cross) <= 1e-12 * Math.hypot(dx, dy) &&
        p.x >= Math.min(a.x, b.x) && p.x <= Math.max(a.x, b.x) &&
        p.y >= Math.min(a.y, b.y) && p.y <= Math.max(a.y, b.y)) return true;
    if ((a.y > p.y) !== (b.y > p.y) && p.x < a.x + dx * (p.y - a.y) / dy) inside = !inside;
  }
  return inside;
}
function parseLand(polygons) {
  if (polygons == null) return null;
  check(Array.isArray(polygons) && polygons.length > 0 && polygons.length <= 32, 'landPolygons');
  return polygons.map(vertices);
}
function rasterLand(polygons, w, h) {
  const mask = new Uint8Array(w * h);
  if (!polygons) return mask.fill(1);
  for (const polygon of polygons) {
    for (let row = 0; row < h; row++) {
      const y = (row + 0.5) / h;
      const hits = [];
      for (let j = 0; j < polygon.length; j++) {
        const a = polygon[j], b = polygon[(j + 1) % polygon.length];
        if ((a.y > y) !== (b.y > y)) hits.push(a.x + (y - a.y) * (b.x - a.x) / (b.y - a.y));
      }
      hits.sort((a, b) => a - b);
      for (let i = 0; i + 1 < hits.length; i += 2) {
        const left = Math.max(0, Math.ceil(hits[i] * w - 0.5));
        const right = Math.min(w, Math.ceil(hits[i + 1] * w - 0.5));
        mask.fill(1, row * w + left, row * w + right);
      }
    }
  }
  check(mask.includes(1), 'no land cells at this resolution');
  return mask;
}

function clipRoutes(routes, now, lifetime) {
  const start = now - lifetime, kept = [];
  for (const route of routes) {
    const points = [];
    for (let i = 1; i < route.points.length; i++) {
      const a = route.points[i - 1], b = route.points[i];
      if (b.t <= start || a.t > now) continue;
      const at = t => {
        const k = (t - a.t) / (b.t - a.t);
        return { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k, t };
      };
      if (!points.length) points.push(a.t < start ? at(start) : a);
      points.push(b.t > now ? at(now) : b);
    }
    if (points.length >= 2) kept.push({ id: route.id, points });
  }
  let count = kept.reduce((n, x) => n + x.points.length, 0);
  while (kept.length > 256 || count > 16384) count -= kept.shift().points.length;
  return kept;
}

function knownObserver(a) {
  return a.kind === 'player' || (a.kind === 'ally' && a.known && a.connected);
}

export function createExploration(config, saved = null) {
  const space = createMapSpace(config);
  const { mapId, spaceId, widthMeters: W, heightMeters: H } = space;
  const runId = nonempty(config.runId, 'runId');
  const resolution = integer(config.resolution ?? 512, 'resolution', 16, 1024);
  const w = Math.max(1, Math.round(resolution * W / Math.max(W, H)));
  const h = Math.max(1, Math.round(resolution * H / Math.max(W, H)));
  const farFactor = finite(config.farFactor ?? 3, 'farFactor', 1, 32);
  const lifetime = finite(config.trailMinutes ?? 30, 'trailMinutes', 1, 10080);
  const polygons = parseLand(config.landPolygons);
  const land = rasterLand(polygons, w, h);
  const seen = new Uint8Array(land.length);
  const landCount = land.reduce((n, x) => n + x, 0);
  // Reject incompatible art or scale even when a host reuses an old name.
  const geometry = JSON.stringify([W, H, w, h, config.landPolygons ?? null]);
  let seenCount = 0, now = 0, actors = [], routes = [], discoveries = new Map();
  const cell = p => Math.min(h - 1, Math.floor(p.y * h)) * w + Math.min(w - 1, Math.floor(p.x * w));
  const distance = (a, b) => Math.hypot((a.x - b.x) * W, (a.y - b.y) * H);
  const inView = (p, field) => actors.some(a => knownObserver(a) && distance(p, a) <= a[field] + 1e-9);
  const remember = i => { if (land[i] && !seen[i]) { seen[i] = 1; seenCount++; } };

  function segment(a, b, radius) {
    const x0 = Math.max(0, Math.floor((Math.min(a.x, b.x) - radius / W) * w));
    const x1 = Math.min(w - 1, Math.floor((Math.max(a.x, b.x) + radius / W) * w));
    const y0 = Math.max(0, Math.floor((Math.min(a.y, b.y) - radius / H) * h));
    const y1 = Math.min(h - 1, Math.floor((Math.max(a.y, b.y) + radius / H) * h));
    return { a, b, radius, x0, x1, y0, y1, cost: (x1 - x0 + 1) * (y1 - y0 + 1) };
  }
  function expose(parts) {
    check(parts.reduce((n, p) => n + p.cost, 0) <= 16000000, 'exploration budget');
    for (const { a, b, radius, x0, x1, y0, y1 } of parts) {
      remember(cell(a));
      remember(cell(b));
      const dx = (b.x - a.x) * W, dy = (b.y - a.y) * H;
      const len2 = dx * dx + dy * dy;
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        const i = y * w + x;
        if (!land[i] || seen[i]) continue;
        const rx = ((x + 0.5) / w - a.x) * W;
        const ry = ((y + 0.5) / h - a.y) * H;
        const k = len2 ? Math.min(1, Math.max(0, (rx * dx + ry * dy) / len2)) : 0;
        if ((rx - k * dx) ** 2 + (ry - k * dy) ** 2 <= radius * radius) remember(i);
      }
    }
  }

  function locationList(rows) {
    check(Array.isArray(rows) && rows.length <= 4096, 'location list');
    const entries = new Map();
    for (const row of rows) {
      const id = nonempty(row.id, 'location id');
      check(!entries.has(id) && row.spaceId === spaceId && typeof row.discovered === 'boolean', 'location');
      entries.set(id, { id, name: nonempty(row.name, 'location name'), ...point(row), spaceId, discovered: row.discovered });
    }
    return entries;
  }
  function snapshot({ actors: rows, timelineMinutes = now, locations = [] }) {
    check(Array.isArray(rows) && rows.length <= 512, 'actor list');
    finite(timelineMinutes, 'story time');
    const ids = new Set();
    const next = rows.map(row => {
      const id = nonempty(row.id, 'actor id');
      check(row.spaceId === spaceId && !ids.has(id), 'wrong space or duplicate actor');
      ids.add(id);
      check(['player', 'ally', 'npc'].includes(row.kind), 'actor kind');
      check(typeof row.known === 'boolean' && typeof row.connected === 'boolean', 'actor flags');
      const sight = finite(row.sightMeters ?? 0, 'sight', 0, 2e9);
      const far = finite(row.farSightMeters ?? sight * farFactor, 'far sight', sight, 64e9);
      return { id, kind: row.kind, ...point(row), spaceId, name: nonempty(row.name, 'actor name'),
        known: row.known, connected: row.connected, sightMeters: sight, farSightMeters: far };
    });
    check(next.filter(a => a.kind === 'player').length <= 1, 'duplicate player');
    const known = new Map(discoveries);
    for (const [id, row] of locationList(locations)) if (row.discovered) known.set(id, row);
    check(known.size <= 4096, 'too many locations');
    expose(next.filter(knownObserver).map(a => segment(a, a, a.farSightMeters)));
    actors = next;
    discoveries = known;
    now = timelineMinutes;
    routes = clipRoutes(routes, now, lifetime);
  }
  // Only the host can confirm movement. A discontinuous snapshot never implies a path.
  function travel(id, waypoints, endMinutes) {
    const actor = actors.find(a => a.id === id);
    check(actor && knownObserver(actor), 'no active observer');
    check(Array.isArray(waypoints) && waypoints.length >= 2 && waypoints.length <= 512, 'path length');
    const path = waypoints.map(point);
    check(distance(path[0], actor) <= 1e-6, 'path start');
    finite(endMinutes, 'end time', now, Number.MAX_SAFE_INTEGER);
    const sums = [0], parts = [];
    for (let i = 1; i < path.length; i++) {
      sums.push(sums[i - 1] + distance(path[i - 1], path[i]));
      parts.push(segment(path[i - 1], path[i], actor.farSightMeters));
    }
    check(sums.at(-1) > 0, 'zero travel');
    const points = path.map(({ x, y }, i) => ({ x, y, t: i === path.length - 1 ? endMinutes :
      Math.min(endMinutes, now + (endMinutes - now) * (sums[i] / sums.at(-1))) }));
    expose(parts);
    Object.assign(actor, path.at(-1));
    now = endMinutes;
    routes = clipRoutes([...routes, { id, points }], now, lifetime);
  }
  function fogAt(at) {
    const p = point(at), i = cell(p);
    if (polygons && !polygons.some(poly => insidePolygon(p, poly))) return 'outside';
    if (inView(p, 'sightMeters')) return 'visible';
    if (inView(p, 'farSightMeters')) return 'distant';
    return seen[i] ? 'remembered' : 'unexplored';
  }
  function visibleActors() {
    return actors.filter(a => knownObserver(a) || (a.known && inView(a, 'sightMeters'))).map(a => ({ ...a }));
  }
  function visibleRoutes() {
    // Only confirmed observer paths enter this ledger. Losing contact stops new fixes.
    return routes.map(route => ({ id: route.id, points: route.points.map(p => ({ ...p })) }));
  }
  function locations() {
    return Array.from(discoveries.values(), row => ({ ...row }));
  }
  function save() {
    const runs = [];
    for (let i = 0; i < seen.length;) {
      if (!seen[i]) { i++; continue; }
      const start = i;
      while (i < seen.length && seen[i]) i++;
      runs.push([start, i - start]);
    }
    return { version: 1, mapId, spaceId, runId, geometry, runs, timelineMinutes: now, locations: locations(),
      routes: routes.map(r => ({ id: r.id, points: r.points.map(p => ({ ...p })) })) };
  }
  if (saved !== null) {
    check(saved.version === 1 && saved.mapId === mapId && saved.spaceId === spaceId &&
      saved.runId === runId && saved.geometry === geometry, 'incompatible exploration save');
    now = finite(saved.timelineMinutes, 'saved time');
    check(Array.isArray(saved.runs) && saved.runs.length <= seen.length, 'saved mask');
    let last = 0;
    for (const [start, count] of saved.runs) {
      integer(start, 'mask start', last, seen.length - 1);
      integer(count, 'mask count', 1, seen.length - start);
      last = start + count;
      for (let i = start; i < last; i++) {
        check(land[i], 'saved exploration outside land');
        remember(i);
      }
    }
    discoveries = locationList(saved.locations);
    check([...discoveries.values()].every(row => row.discovered), 'unknown saved location');
    check(Array.isArray(saved.routes) && saved.routes.length <= 256, 'saved routes');
    let pointsLeft = 16384;
    routes = saved.routes.map(r => {
      check(Array.isArray(r.points) && r.points.length >= 2 && r.points.length <= 512, 'route size');
      pointsLeft -= r.points.length;
      check(pointsLeft >= 0, 'routes budget');
      let time = 0;
      const points = r.points.map(p => {
        time = finite(p.t, 'route time', time, now);
        return { ...point(p), t: time };
      });
      return { id: nonempty(r.id, 'route actor'), points };
    });
    routes = clipRoutes(routes, now, lifetime);
  }
  // This mask is for terrain only. A fully visible image cannot disclose an NPC.
  function fogMask() {
    const alpha = new Uint8ClampedArray(land.length);
    for (let i = 0; i < alpha.length; i++) alpha[i] = land[i] && !seen[i] ? 255 : 0;
    return { width: w, height: h, alpha };
  }
  return Object.freeze({ space, runId, snapshot, travel, fogAt, fogMask, visibleActors, visibleRoutes,
    locations, save, timeline: () => now, fraction: () => seenCount / landCount });
}
