import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createExploration, createMapSpace } from '../skills/tw-25d-map-builder/templates/tw_map_exploration.mjs';

const example = JSON.parse(readFileSync(new URL('../skills/tw-25d-map-builder/assets/examples/harbor.json',import.meta.url)));
const here = id => example.locations.find(p=>p.id===id);

test('the sample is connected and its shoreline includes each dock and bridge in both directions', () => {
  const known = new Set([example.start]);
  const paths = example.routes.flatMap(r=>[r,{...r,from:r.to,to:r.from,via:[...r.via].reverse()}]);
  for(let n=0;n<example.locations.length;n++) {
    for(const path of paths) if(known.has(path.from)) known.add(path.to);
  }
  assert.deepEqual(known,new Set(example.locations.map(p=>p.id)));
  for(const {from,to,via,minutes} of paths) {
    const area = createExploration({...example,runId:'one',resolution:256});
    const me={...here(from),id:'me',kind:'player',known:true,connected:true,sightMeters:8};
    area.snapshot({actors:[me],locations:example.locations});
    const steps=[me,...via.map(([x,y])=>({x,y})),here(to)];
    for(let i=1;i<steps.length;i++) {
      const a=steps[i-1],b=steps[i];
      for(let j=0;j<=20;j++){
        const pt={x:a.x+(b.x-a.x)*j/20,y:a.y+(b.y-a.y)*j/20};
        assert.notEqual(area.fogAt(pt),'outside',from+' -> '+to);
      }
    }
    area.travel(me.id,steps,minutes);
    assert.equal(area.timeline(),minutes);
    assert.equal(area.visibleActors()[0].x,here(to).x);
    assert.equal(area.visibleActors()[0].y,here(to).y);
  }
});

test('portals have independent floor coordinates and every refit is named in both art sets', () => {
  const rooms=new Map(example.rooms.map(row=>[row.spaceId,createMapSpace({...row,mapId:example.mapId})]));
  const [front,...stairs]=example.portals;
  assert.equal(front.outside.locationId,front.returnTo);
  assert.equal(front.returnTo,example.start);
  assert.equal(front.inside.spaceId,'1F');
  const variants=['day','dusk','night','moon',...example.rooms.flatMap(x=>x.variants)];
  for(const style of ['anime','real']) {
    const files=example.styles[style];
    assert.deepEqual(new Set(Object.keys(files)),new Set(variants));
    assert.equal(new Set(Object.values(files)).size,variants.length);
  }
  const floors=[front.inside.spaceId], feet=new Set();
  for(const {from,to,twoWay} of stairs) {
    assert.equal(from.spaceId,front.inside.spaceId);
    assert.equal(twoWay,true);
    for(const p of [from,to])rooms.get(p.spaceId).grid({x:p.at[0],y:p.at[1]});
    feet.add(String(from.at));
    floors.push(to.spaceId);
  }
  assert.equal(feet.size,stairs.length);
  assert.deepEqual(new Set(floors),new Set(rooms.keys()));
});
