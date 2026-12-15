import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {route,inside,gpsDecision,snap,arrivalProgress,distance} from '../shared/navigation.mjs';
const park=JSON.parse(fs.readFileSync(new URL('../src/data/park.json',import.meta.url)));
test('every starting point reaches all seven visitor-front destinations using displayed path edges',()=>{
 const pairs=new Set(park.edges.flatMap(([a,b])=>[a+'|'+b,b+'|'+a]));
 for(const start of park.starts)for(const target of park.zones){
  const r=route(park,start.node,target.node);assert.ok(r);assert.ok(r.distance>=0);assert.equal(r.eta_minutes,r.distance/70);
  for(let i=1;i<r.ids.length;i++)assert.ok(pairs.has(r.ids[i-1]+'|'+r.ids[i]));
 }
});
test('Dijkstra chooses the shortest weighted walk and rejects unreachable destinations',()=>{
 const graph={nodes:{a:[0,0],b:[0,1],c:[1,1],d:[9,9]},edges:[['a','b',2],['b','c',3],['a','c',10]]};
 assert.deepEqual(route(graph,'a','c').ids,['a','b','c']);assert.equal(route(graph,'a','c').distance,5);assert.equal(route(graph,'a','d'),null);
});
test('accurate external GPS is blocked, inaccurate GPS remains uncertain',()=>{
 assert.equal(gpsDecision([37.5665,126.978],8,park.boundary),'OUTSIDE');
 assert.equal(gpsDecision([37.5665,126.978],120,park.boundary),'LOW_ACCURACY');
 const center=park.zones[0].position;assert.equal(gpsDecision(center,8,park.boundary),'INSIDE');
});
test('GPS error circle near boundary is treated as uncertain',()=>{
 const square=[[0,0],[0,.001],[.001,.001],[.001,0]];
 assert.equal(gpsDecision([.0005,-.00001],10,square),'BOUNDARY_UNCERTAIN');
});
test('arrival requires three good readings over ten seconds and resets on bad GPS',()=>{
 const point=[37.549,127.081];let state={since:null,count:0,arrived:false};
 state=arrivalProgress(state,point,point,8,1000);assert.equal(state.arrived,false);
 state=arrivalProgress(state,point,point,8,6000);assert.equal(state.arrived,false);
 state=arrivalProgress(state,point,point,8,11000);assert.equal(state.arrived,true);
 state=arrivalProgress(state,point,point,70,12000);assert.equal(state.arrived,false);assert.equal(state.since,null);
});
test('next animal route begins at previous arrival, not initial entrance',()=>{
 const one=park.zones[0],two=park.zones[1];const next=route(park,one.node,two.node);
 assert.equal(next.ids[0],one.node);assert.notEqual(next.ids[0],park.starts[0].node);
});
test('all core markers are actual OSM zone centers and explicitly unverified',()=>{
 for(const z of park.zones){assert.ok(z.osm_way);assert.equal(z.enclosure_verified,false);assert.ok(['OSM_ZONE_ONLY','GUIDE_AREA_UNVERIFIED'].includes(z.location_status));assert.ok(inside(z.position,park.boundary));assert.ok(park.nodes[z.node]);}
});


test('zone routes end at visitor fronts rather than distant exterior-road snaps',()=>{
 for(const z of park.zones){
  assert.equal(z.route_location_status,'MAP_TRACED_VISITOR_FRONT');
  assert.deepEqual(park.nodes[z.node],z.approach_position);
  assert.ok(distance(z.approach_position,z.position)<40,z.id+' approach too far from zone');
  assert.ok(park.starts.some(s=>s.id===z.id&&s.node===z.node&&s.group==='zoo'));
 }
 const target=park.zones.find(z=>z.id==='midget');
 const start=park.zones.find(z=>z.id==='sea');const r=route(park,start.node,target.node);
 assert.deepEqual(r.points.at(-1),[37.54895,127.08187]);
 assert.ok(r.points.every(pt=>pt[1]>127.0812&&pt[0]<37.5496),'internal trip must stay inside zoo vicinity');
 assert.ok(r.distance>200&&r.distance<450,'marine-to-porcupine walk should use interior paths');
});

test('supplemental centerlines stay out of mapped buildings, animal pens, water and planting polygons',()=>{
 const obstacles=park.areas.filter(a=>!['629126179','976858879'].includes(a.id));
 for(const path of park.paths.filter(p=>p.id.startsWith('zoo-walk-'))){
  for(let i=1;i<path.points.length;i++){
   const a=path.points[i-1],b=path.points[i],steps=Math.max(1,Math.ceil(distance(a,b)));
   for(let j=0;j<=steps;j++){
    const pt=a.map((v,k)=>v+(b[k]-v)*j/steps);
    for(const obstacle of obstacles)assert.equal(inside(pt,obstacle.points),false,path.id+' intersects '+obstacle.id);
   }
  }
 }
});

test('all routeable graph edges are covered by displayed path geometry',()=>{
 const onSegment=(p,a,b)=>{const sum=distance(a,p)+distance(p,b);return Math.abs(sum-distance(a,b))<.05;};
 for(const [a,b] of park.edges){
  const pa=park.nodes[a],pb=park.nodes[b];
  assert.ok(park.paths.some(path=>path.points.some((q,i)=>i>0&&onSegment(pa,path.points[i-1],q)&&onSegment(pb,path.points[i-1],q))),'graph-only edge '+a+' / '+b);
 }
});
