import test from 'node:test';
import assert from 'node:assert/strict';
import { TWBuildingLayers } from '../skills/tw-25d-map-builder/templates/tw_map_buildings.mjs';
import { TWPixelHitTester } from '../skills/tw-25d-map-builder/templates/tw_map_lifecycle_and_bridge_template.mjs';
import { lightingAt } from '../skills/tw-25d-map-builder/templates/tw_map_lighting.mjs';
import { paintFloorHour } from '../skills/tw-25d-map-builder/templates/tw_map_interiors.mjs';
import { paintMapSprite } from '../skills/tw-25d-map-builder/templates/tw_map_frames.mjs';

const frames = (width, height) => Object.fromEntries(
  ['day','dusk','night','moon'].map(key => [key, { key, width, height }]));
function makeCanvas() {
  const canvas = { width: 100, height: 100, getContext: () => ctx };
  const ctx = { canvas, ops: [], save(){}, restore(){}, clearRect(){}, clip(){},
    drawImage(img, ...args) { this.ops.push([img.key, this.globalAlpha, ...args]); },
    fillRect() { this.ops.push([this.globalCompositeOperation]); } };
  return canvas;
}

test('only the raised pose owns a hidden roof. A visible hit stays on the source at rest', () => {
  const bundle = { canvas: [100, 100], atlas: [10, 10], buildings: [
    { id: 'bell', x: 40, y: 40, width: 10, height: 10, occluded: true,
      sourceRect: { x: 0, y: 0, width: 10, height: 10 }, outline: [[40,40],[45,40],[45,45]] }
  ] };
  const patches = frames(10,10), full = frames(20,20);
  const opts = { makeCanvas, makePath: () => ({moveTo(){}, lineTo(){}, closePath(){}}),
    hitTester: new TWPixelHitTester(null, {sampleAlpha: (img, x) => x ? 255 : 0}) };
  assert.throws(() => new TWBuildingLayers(bundle, patches.day, patches, opts), /complete redraw/);
  const map = new TWBuildingLayers(bundle, patches.day, patches, {
    ...opts, restored: new Map([['bell', {x:35, y:35, frames:full}]])
  });
  const rect = { left: 2, top: 3, width: 200, height: 200 }, lift = 10;
  const roof = { x: 76, y: 66 };
  assert.equal(map.hit(roof,rect), null);
  assert.equal(map.hit({x:86,y:88},rect), 'bell');
  map.select('bell');
  assert.equal(map.hit(roof,rect,{lift}), 'bell');
  assert.equal(map.hit({...roof,x:72},rect,{lift}), null);
  assert.equal(map.hit(roof,rect,{lift,visible:()=>false}), null);
  const scene = makeCanvas().getContext(), display = makeCanvas().getContext();
  map.expose(scene, frames(100,100), lightingAt(20*60));
  map.draw(display, scene.canvas, rect, {lift});
  assert.deepEqual(display.ops[0].slice(-4), [82,83,20,20]);
  assert.deepEqual(display.ops.at(-1).slice(-4), [72,63,40,40]);
  map.select(map.hit({x:0,y:0},rect,{lift}));
  assert.equal(map.selected,null);
  map.destroy();
});

test('RGBA exposure weights sum to one and tint preserves transparent pixels', () => {
  const ctx = makeCanvas().getContext();
  paintMapSprite(ctx, frames(100,100), lightingAt(18*60), .5);
  assert.deepEqual(ctx.ops.at(-1), ['source-atop']);
  const layers = ctx.ops.slice(0,-1);
  assert.deepEqual(layers.map(row=>row[0]), ['day','dusk','night','moon']);
  assert.ok(Math.abs(layers.reduce((total,row)=>total+row[1],0)-1)<1e-6);
});

test('a room can override the floor schedule but needs backup during blackout', () => {
  const ctx = makeCanvas().getContext();
  const res = paintFloorHour(ctx,frames(100,100),lightingAt(12*60), {
    building:{id:'bell'}, floor:{id:'B1',windowless:true}, grid:false,
    rooms:[{id:'desk', path:{}, backup:true},{id:'store',path:{}}],
    overrides:new Map([['bell/B1',false],['bell/B1/desk',true],['bell/B1/store',true]])
  });
  assert.deepEqual(res.rooms,[{id:'desk',level:1},{id:'store',level:0}]);
  assert.deepEqual(ctx.ops.map(row=>row[0]),['moon','night']);
});
