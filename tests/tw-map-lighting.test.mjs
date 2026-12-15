import test from 'node:test';
import assert from 'node:assert/strict';
import { HARBOR_HOURS, lightingAt, buildingLight } from '../skills/tw-25d-map-builder/templates/tw_map_lighting.mjs';

test('every local hour has a distinct valid blend and restrained color grade', () => {
  assert.equal(HARBOR_HOURS.length, 24);
  const frames = Array.from({ length: 24 }, (_, hour) => lightingAt(hour * 60));
  assert.equal(new Set(frames.map(frame => JSON.stringify([frame.day, frame.dusk, frame.night, frame.street, frame.tint]))).size, 24);
  for (const [hour, frame] of frames.entries()) {
    assert.equal(frame.hour, hour);
    assert.equal(frame.label, `${String(hour).padStart(2, '0')}:00`);
    assert.ok(Math.abs(frame.day + frame.dusk + frame.night - 1) < 1e-12);
    for (const weight of [frame.day, frame.dusk, frame.night, frame.street, frame.sleepDim]) {
      assert.ok(weight >= 0 && weight <= 1);
    }
    assert.ok(frame.tint.slice(0, 3).every(channel => channel >= 0 && channel <= 255));
    assert.ok(frame.tint[3] >= 0 && frame.tint[3] <= 1);
  }
  assert.deepEqual(frames[12].day, 1);
  assert.ok(lightingAt(17 * 60 + 30).dusk > .6);
  assert.equal(frames[22].night, 1);
  assert.ok(frames[2].sleepDim > frames[22].sleepDim);
});

test('minute interpolation, midnight wrap, custom rows and power switches', () => {
  assert.deepEqual(lightingAt(-1), lightingAt(1439));
  assert.deepEqual(lightingAt(1440), lightingAt(0));
  assert.equal(lightingAt(60.9).minute, 60);
  assert.equal(lightingAt(1439).label, '23:59');
  for (let minute = 0; minute < 1440; minute++) {
    const a = lightingAt(minute);
    const b = lightingAt(minute + 1);
    assert.ok(Math.abs(a.day - b.day) < .02, `day jump at ${minute}`);
    assert.ok(Math.abs(a.dusk - b.dusk) < .02, `dusk jump at ${minute}`);
    assert.ok(Math.abs(a.night - b.night) < .02, `night jump at ${minute}`);
    assert.ok(Math.abs(a.street - b.street) < .02, `street jump at ${minute}`);
    assert.ok(Math.abs(a.tint[3] - b.tint[3]) < .01, `tint jump at ${minute}`);
  }
  const on = lightingAt(22 * 60);
  assert.equal(lightingAt(22 * 60, { grid: false }).street, 0);
  assert.equal(lightingAt(22 * 60, { street: false }).street, 0);
  assert.equal(on.street, 1);
  const hours = HARBOR_HOURS.map(row => ({ ...row, tint: [...row.tint] }));
  hours[22].street = .25;
  assert.equal(lightingAt(22 * 60, { hours }).street, .25);
  assert.equal(lightingAt(22 * 60).street, 1);
  assert.throws(() => lightingAt(Infinity), RangeError);
  assert.throws(() => lightingAt(0, { hours: [] }), RangeError);
});

test('building profiles follow time and stable per-building sleep schedules', () => {
  const noon = lightingAt(12 * 60);
  const evening = lightingAt(20 * 60);
  const late = lightingAt(23 * 60);
  const midnight = lightingAt(0);
  assert.equal(buildingLight('COMMERCIAL_24H', evening), 1);
  assert.equal(buildingLight('COMMERCIAL_24H', noon), .08);
  assert.equal(buildingLight('ABANDONED_DARK', evening), 0);
  assert.ok(buildingLight('NIGHTLIFE_VENUE', evening) > .9);
  assert.equal(buildingLight('NIGHTLIFE_VENUE', noon), 0);
  assert.equal(buildingLight('SHOP_STANDARD', midnight), 0);
  assert.ok(buildingLight('SHOP_STANDARD', evening) > 0);
  const houses = Array.from({ length: 30 }, (_, index) => ({ lightingProfile: 'RESIDENTIAL_STANDARD', id: `house-${index}` }));
  const levels = houses.map(house => buildingLight(house, late));
  assert.ok(new Set(levels.map(value => value.toFixed(3))).size > 1);
  assert.deepEqual(levels, houses.map(house => buildingLight(house, late)));
  assert.ok(houses.every(house => buildingLight(house, noon) === 0));
});

test('manual lamps need grid or backup, and remain independent of streetlight toggle', () => {
  const night = lightingAt(22 * 60, { street: false });
  const shop = { lightingProfile: 'SHOP_STANDARD', id: 'shop-a' };
  assert.equal(night.street, 0);
  assert.equal(buildingLight(shop, night, { grid: false, override: true }), 0);
  assert.equal(buildingLight({ ...shop, backup: true }, night, { grid: false, override: true }), 1);
  assert.equal(buildingLight(shop, night, { override: true }), 1);
  assert.equal(buildingLight('COMMERCIAL_24H', night, { override: false }), 0);
  assert.equal(buildingLight('ABANDONED_DARK', night, { override: true }), 1);
  assert.throws(() => buildingLight(shop, {}, {}), TypeError);
});
