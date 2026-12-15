import test from 'node:test';
import assert from 'node:assert/strict';
import { createExploration, createMapSpace, groupVisibleAvatars, project, selectPoint }
  from '../skills/tw-25d-map-builder/templates/tw_map_exploration.mjs';
import { queryLibrary } from '../skills/consult-tavernweave-library/scripts/query-library.mjs';

const cfg = { mapId: 'bay', spaceId: 'quay', widthMeters: 400, heightMeters: 1000,
  columns: 4, rows: 10, runId: 'one', resolution: 500 };
const pos = (x, y) => ({ x, y });
const actor = (id, kind, x, y, values) => ({ id, name: id, kind, x, y, spaceId: 'quay',
  known: true, connected: true, sightMeters: 20, ...values });
const player = actor('a', 'player', .25, .1);
const world = () => {
  const e = createExploration(cfg);
  e.snapshot({ actors: [player] });
  return e;
};

test('regional map intent reaches the map skill and preserves other owners', () => {
  const ask = intent => queryLibrary({ intent, catalogLimit: 0 });
  for (const item of ['2.5D 大地图','多层室内平面图','地图探索（黑雾/视野范围）和头像坐标系统',
    '角色卡地图昼夜差分','interactive map','fog of war','map tiles','avatar coordinates','floor plan']) {
    const row = ask(item);
    assert.equal(row.routeIds[0], 'tw-25d-map-builder', item);
    assert.ok(row.workflowReferences.includes('../tw-25d-map-builder/SKILL.md'), item);
  }
  assert.deepEqual(ask('剧情有向地图').routeIds, ['orchestrate-project-blueprint']);
  for (const item of ['人物头像','室内装修','用户头像','整理地图收藏','网站站点地图','worldbook']) {
    assert.ok(!ask(item).routeIds.includes('tw-25d-map-builder'), item);
  }
  assert.deepEqual(ask('小说转资料库并提取大地图').routeIds, ['build-work-library']);
  const mixed = ask('角色卡地图和黑雾探索，留给前端沙盒');
  assert.ok(mixed.routeIds.includes('sillytavern-embedded-ui') && mixed.routeIds.includes('tw-25d-map-builder'));
  const write = queryLibrary({ skill:'tw-25d-map-builder', intent:'地图探索与室内差分', write:true });
  assert.equal(write.documents[0].id,'ST-A0');
  assert.ok(write.workflowReferences.some(x => x.endsWith('/exploration.md')));
  assert.ok(write.workflowReferences.some(x => x.endsWith('/production.md')));
});

test('a grid cell straddling a shoreline uses the exact coast for point queries', () => {
  const landPolygons = [[[0,0],[.47,0],[.47,1],[0,1]]];
  const e = createExploration({ ...cfg, widthMeters:1000, resolution:16, landPolygons });
  landPolygons[0][1][0]=1;
  e.snapshot({actors:[{...player,x:.46,y:.5,sightMeters:80}]});
  assert.equal(e.fogAt(pos(.465,.5)),'visible');
  assert.equal(e.fogAt(pos(.47,.5)),'visible');
  assert.equal(e.fogAt(pos(.49,.5)),'outside');
  assert.throws(()=>createExploration({...cfg,landPolygons:false}));
});

test('only confirmed route history survives loss of contact and expires in story time', () => {
  const scout=actor('b','ally',.9,.9);
  const e=world();
  e.snapshot({actors:[player,scout]});
  e.travel('b',[scout,pos(.8,.9)],5);
  e.snapshot({actors:[player,{...scout,connected:false,y:.6}],timelineMinutes:6});
  assert.deepEqual(e.visibleActors().map(a=>a.id),['a']);
  const history=e.visibleRoutes();
  assert.deepEqual(history[0].points.at(-1),{x:.8,y:.9,t:5});
  history[0].points[1].x=.1;
  const restored=createExploration(cfg,e.save());
  restored.snapshot({actors:[player],timelineMinutes:10});
  assert.equal(restored.visibleRoutes()[0].points.at(-1).x,.8);
  restored.snapshot({actors:[player],timelineMinutes:35});
  assert.deepEqual(restored.visibleRoutes(),[]);
});

test('normalized world, local metres and screen inversion preserve raw positions', () => {
  const sea = createMapSpace({ ...cfg, widthMeters:36000, heightMeters:36000, columns:12, rows:12 });
  assert.equal(sea.grid(pos(0,0)), 'A1');
  assert.equal(sea.grid(pos(1,1)), 'L12');
  assert.equal(sea.grid(pos(1/12,1/12)), 'B2');
  assert.deepEqual(sea.meters(pos(.25,.5)), pos(9000,18000));
  const floor = createMapSpace({ ...cfg, spaceId:'1F', widthMeters:18, heightMeters:10 });
  assert.deepEqual(floor.normalize(pos(9,5)),pos(.5,.5));
  assert.throws(() => floor.normalize(pos(-1,5)));
  assert.throws(() => sea.grid(pos(NaN,.25)));
  const e=world(), before=e.save();
  for (const view of [{ left: 54, top: 30, width: 320, height: 812 }, { left: -230, top: -760, width: 900, height: 2450 }]) {
    for (const pt of [pos(.2777777,.80000003), pos(.131939,.700456), pos(1,1)]) {
      const p = selectPoint(project(pt,view),view);
      assert.ok(Math.abs(p.x - pt.x)<1e-14 && Math.abs(p.y - pt.y)<1e-14);
    }
    assert.equal(selectPoint(pos(view.left-1,25),view),null);
  }
  assert.deepEqual(e.save(),before);
});

test('near vision uses ground metres on a tall map, far terrain does not expose people', () => {
  const e = world();
  assert.equal(e.fogAt(pos(.3,.1)),'visible');
  assert.equal(e.fogAt(pos(.25,.12)),'visible');
  assert.equal(e.fogAt(pos(.25,.13)),'distant');
  assert.equal(e.fogAt(pos(.25,.19)),'unexplored');
  const NPC = actor('n','npc',.25,.13);
  const hidden = actor('h','npc',.25,.1,{known:false});
  e.snapshot({ actors:[player,NPC,hidden] });
  assert.deepEqual(e.visibleActors().map(a=>a.id),['a']);
  e.snapshot({actors:[{...player,y:.13},NPC,hidden]});
  assert.deepEqual(e.visibleActors().map(a=>a.id),['a','n']);
  const a=e.visibleActors(); a[0].y=.9;
  assert.equal(e.visibleActors()[0].y,.13);
});

test('shore clipping and no-fog views cannot change identity or uncover a hidden POI', () => {
  const e=createExploration({...cfg,landPolygons:[[[0,0],[.5,0],[.5,1],[0,1]]]});
  e.snapshot({actors:[player,actor('guest','npc',.8,.8)],
    locations:[{id:'hide',spaceId:'quay',name:'hide',x:.25,y:.1,discovered:false}]});
  assert.equal(e.fogAt(pos(.8,.8)),'outside');
  assert.deepEqual(e.locations(),[]);
  assert.equal(e.visibleActors().length,1);
  const mask=e.fogMask(),i=mask.width-1;
  assert.equal(mask.alpha[i],0);
  assert.equal(mask.alpha[0],255);
  mask.alpha.fill(0);
  assert.equal(e.fogMask().alpha[0],255);
});

test('connected allies share sight, loss stops new exploration without losing old terrain', () => {
  const e=world(), scout=actor('b','ally',.9,.9);
  e.snapshot({actors:[player,scout]});
  assert.equal(e.fogAt(scout),'visible');
  const fraction=e.fraction();
  e.snapshot({actors:[player,{...scout,y:.5,connected:false}]});
  assert.equal(e.fogAt(scout),'remembered');
  assert.equal(e.fogAt(pos(.9,.5)),'unexplored');
  assert.equal(e.fraction(),fraction);
  assert.equal(e.visibleActors().length,1);
  assert.throws(()=>e.travel('b',[pos(.9,.5),pos(.1,.9)],2));
});

test('only confirmed travel reveals the intervening area, story time clips trails both ways', () => {
  const e=world(), start=pos(.25,.1), target=pos(.25,.9);
  e.snapshot({actors:[{...player,...target}]});
  assert.equal(e.fogAt(pos(.25,.5)),'unexplored');
  e.snapshot({actors:[player]});
  e.travel('a',[start,target],40);
  assert.equal(e.fogAt(pos(.25,.5)),'remembered');
  const pts=e.visibleRoutes()[0].points;
  assert.equal(pts[0].t,10);
  assert.ok(Math.abs(pts[0].y-.3)<1e-12);
  e.snapshot({actors:[player],timelineMinutes:20});
  assert.equal(e.visibleRoutes()[0].points.at(-1).t,20);
  e.snapshot({actors:[player],timelineMinutes:60});
  assert.deepEqual(e.visibleRoutes(),[]);
  assert.equal(e.fogAt(target),'remembered');
});

test('save isolation, rejected snapshot and movement leave the last good state intact', () => {
  const e=world(), before=e.save();
  assert.throws(()=>e.travel('a',[pos(.99,.1),pos(.6,.3)],1));
  assert.throws(()=>e.snapshot({actors:[player,player]}));
  assert.throws(()=>e.snapshot({actors:[{...player,spaceId:'1F'}]}));
  assert.throws(()=>e.snapshot({actors:[{...player,farSightMeters:4}]}));
  assert.deepEqual(e.save(),before);
  assert.deepEqual(createExploration(cfg,JSON.parse(JSON.stringify(before))).save(),before);
  for(const item of [{runId:'other'},{spaceId:'2F'},{mapId:'port'},{widthMeters:99}]){
    assert.throws(()=>createExploration({...cfg,...item},before));
  }
  assert.throws(()=>createExploration(cfg,{...before,runs:[[0,11],[3,2]]}));
  assert.equal(createExploration({...cfg,runId:'other'}).fraction(),0);
});

test('display buckets keep each raw member, separate neighbouring points and never merge floors', () => {
  const p=actor('p','player',.23456789,.6), b=actor('b','ally',.23456801,.6);
  const groups=groupVisibleAvatars([p,b,actor('c','ally',.245,.6),{...b,spaceId:'other'}]);
  assert.equal(groups.length,3);
  assert.deepEqual(groups[0].actors.map(a=>a.x),[p.x,b.x]);
  assert.equal(groupVisibleAvatars([p,b],10).length,2);
  assert.throws(()=>groupVisibleAvatars([{...p,x:-.2}]));
});
