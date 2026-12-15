// A small, artwork-independent lighting clock. Rows are local hours, not image layers.
// day/dusk/night are blend weights; tint is a restrained RGBA color grade over the art.
export const HARBOR_HOURS = [
  { hour: 0, day: 0, dusk: 0, night: 1, street: 1, sleepDim: .94, tint: [26, 36, 68, .18] },
  { hour: 1, day: 0, dusk: 0, night: 1, street: 1, sleepDim: .98, tint: [25, 38, 71, .19] },
  { hour: 2, day: 0, dusk: 0, night: 1, street: 1, sleepDim: 1, tint: [24, 40, 74, .20] },
  { hour: 3, day: 0, dusk: 0, night: 1, street: 1, sleepDim: 1, tint: [27, 42, 77, .21] },
  { hour: 4, day: 0, dusk: .05, night: .95, street: 1, sleepDim: .99, tint: [37, 48, 79, .19] },
  { hour: 5, day: 0, dusk: .30, night: .70, street: .95, sleepDim: .91, tint: [92, 75, 91, .15] },
  { hour: 6, day: .30, dusk: .50, night: .20, street: .55, sleepDim: .52, tint: [183, 126, 93, .12] },
  { hour: 7, day: .75, dusk: .25, night: 0, street: .10, sleepDim: .10, tint: [244, 172, 103, .08] },
  { hour: 8, day: 1, dusk: 0, night: 0, street: 0, sleepDim: 0, tint: [255, 203, 145, .072] },
  { hour: 9, day: 1, dusk: 0, night: 0, street: 0, sleepDim: 0, tint: [255, 218, 172, .052] },
  { hour: 10, day: 1, dusk: 0, night: 0, street: 0, sleepDim: 0, tint: [255, 228, 196, .036] },
  { hour: 11, day: 1, dusk: 0, night: 0, street: 0, sleepDim: 0, tint: [255, 235, 211, .016] },
  { hour: 12, day: 1, dusk: 0, night: 0, street: 0, sleepDim: 0, tint: [255, 242, 225, 0] },
  { hour: 13, day: 1, dusk: 0, night: 0, street: 0, sleepDim: 0, tint: [255, 237, 213, .024] },
  { hour: 14, day: 1, dusk: 0, night: 0, street: 0, sleepDim: 0, tint: [255, 226, 188, .042] },
  { hour: 15, day: 1, dusk: 0, night: 0, street: 0, sleepDim: 0, tint: [255, 211, 158, .062] },
  { hour: 16, day: .80, dusk: .20, night: 0, street: 0, sleepDim: 0, tint: [255, 186, 128, .075] },
  { hour: 17, day: .35, dusk: .65, night: 0, street: .20, sleepDim: 0, tint: [244, 145, 105, .12] },
  { hour: 18, day: .05, dusk: .70, night: .25, street: .70, sleepDim: 0, tint: [191, 103, 115, .16] },
  { hour: 19, day: 0, dusk: .20, night: .80, street: .96, sleepDim: 0, tint: [93, 70, 114, .17] },
  { hour: 20, day: 0, dusk: 0, night: 1, street: 1, sleepDim: 0, tint: [43, 51, 94, .17] },
  { hour: 21, day: 0, dusk: 0, night: 1, street: 1, sleepDim: .08, tint: [35, 45, 86, .18] },
  { hour: 22, day: 0, dusk: 0, night: 1, street: 1, sleepDim: .34, tint: [30, 41, 79, .19] },
  { hour: 23, day: 0, dusk: 0, night: 1, street: 1, sleepDim: .69, tint: [28, 38, 73, .19] },
];

function clamp01(value) { return Math.max(0, Math.min(1, value)); }
function mix(a, b, fraction) { return a + (b - a) * fraction; }
function smoothstep(start, end, value) {
  const fraction = clamp01((value - start) / (end - start));
  return fraction * fraction * (3 - 2 * fraction);
}
function wrapMinute(value) {
  if (!Number.isFinite(value)) throw new RangeError('minutes must be finite');
  return ((Math.floor(value) % 1440) + 1440) % 1440;
}

export function lightingAt(minutes, options = {}) {
  const minute = wrapMinute(minutes);
  const hours = options.hours ?? HARBOR_HOURS;
  if (!Array.isArray(hours) || hours.length !== 24) throw new RangeError('hours must have 24 rows');
  const hour = Math.floor(minute / 60);
  let fraction = (minute % 60) / 60;
  let current = hours[hour];
  let next = hours[(hour + 1) % 24];
  // The sample's low sun was painted for 17:30. Keep the exact exposure at
  // that half hour without imposing an extra knot on custom 24-row clocks.
  if (hours === HARBOR_HOURS && hour === 17) {
    const sunset = { day: 0, dusk: 1, night: 0, street: .45, sleepDim: 0, tint: [222, 124, 109, 0] };
    if (fraction < .5) next = sunset;
    else current = sunset;
    fraction = (minute % 30) / 30;
  }
  for (const row of [current, next]) {
    if (!row || !Array.isArray(row.tint) || row.tint.length !== 4 ||
        ![row.day, row.dusk, row.night, row.street, row.sleepDim, ...row.tint].every(Number.isFinite)) {
      throw new TypeError('hour rows need finite blend, street, sleepDim and RGBA values');
    }
  }
  const raw = ['day', 'dusk', 'night'].map(key => clamp01(mix(current[key], next[key], fraction)));
  const total = raw[0] + raw[1] + raw[2];
  if (total === 0) throw new RangeError('day, dusk and night cannot all be zero');
  const [day, dusk, night] = raw.map(value => value / total);
  const tint = current.tint.map((value, index) => {
    const mixed = mix(value, next.tint[index], fraction);
    return index === 3 ? clamp01(mixed) : Math.max(0, Math.min(255, mixed));
  });
  return {
    minute, hour, label: `${String(hour).padStart(2, '0')}:${String(minute % 60).padStart(2, '0')}`,
    day, dusk, night, street: options.grid === false || options.street === false ? 0 : clamp01(mix(current.street, next.street, fraction)),
    tint, sleepDim: clamp01(mix(current.sleepDim, next.sleepDim, fraction)),
  };
}

function stableOffset(id) {
  const text = String(id ?? '');
  let hash = 17;
  for (let index = 0; index < text.length; index++) hash = (hash * 31 + text.charCodeAt(index)) % 997;
  return hash / 997;
}

// A 0..1 window-light coefficient relative to a fully lit night image.
// Manual override controls the lamp, while grid/backup controls whether it can receive power.
export function buildingLight(profile, time, options = {}) {
  if (!time || !Number.isFinite(time.minute) || !Number.isFinite(time.day) ||
      !Number.isFinite(time.dusk) || !Number.isFinite(time.night)) {
    throw new TypeError('time must be a lightingAt result');
  }
  const building = typeof profile === 'string' ? { lightingProfile: profile } : (profile ?? {});
  if (options.grid === false && !building.backup) return 0;
  if (options.override === true) return 1;
  if (options.override === false) return 0;
  const kind = String(building.lightingProfile ?? 'SHOP_STANDARD').toUpperCase();
  if (kind === 'ABANDONED_DARK') return 0;
  const minute = wrapMinute(time.minute);
  const hour = minute / 60;
  const offset = stableOffset(building.id);
  const stagger = (offset - .5) * .8; // At most 24 minutes either side of the shared schedule.
  const visibility = clamp01(time.night + .55 * time.dusk);
  if (kind === 'COMMERCIAL_24H') return Math.max(.08, visibility);
  if (kind === 'NIGHTLIFE_VENUE') {
    const lateHour = hour < 12 ? hour + 24 : hour;
    const open = smoothstep(17.2 + stagger, 18.8 + stagger, lateHour);
    const close = 1 - smoothstep(26.5 + stagger, 28.2 + stagger, lateHour);
    return clamp01(visibility * open * close);
  }
  if (kind === 'RESIDENTIAL_STANDARD') {
    const evening = smoothstep(16.8 + stagger, 18.5 + stagger, hour);
    const morning = 1 - smoothstep(6.5 + stagger, 8 + stagger, hour);
    const awake = Math.max(evening, morning);
    const threshold = .17 + offset * .70;
    const asleep = smoothstep(threshold - .14, threshold + .14, clamp01(time.sleepDim ?? 0));
    return clamp01(visibility * awake * (1 - asleep));
  }
  const shopOpen = smoothstep(7.5 + stagger, 8.5 + stagger, hour);
  const shopClose = 1 - smoothstep(20 + stagger, 21.5 + stagger, hour);
  return clamp01(visibility * shopOpen * shopClose);
}
