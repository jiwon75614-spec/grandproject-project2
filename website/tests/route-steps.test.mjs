import test from 'node:test';
import assert from 'node:assert/strict';
import {routeSteps} from '../src/route-steps.mjs';
import {route} from '../shared/navigation.mjs';
import park from '../src/data/park.json' with {type:'json'};

test('route instructions preserve distance and distinguish walking turns', () => {
 const points = [[37,127],[37.001,127],[37.001,127.001],[37.002,127.001]];
 const walk = {ids: ['a','b','c','d'], points, distance: 300};
 const zones = [{id:'west',position:points[1]},{id:'east',position:points[3]}];
 const {steps, metersAt} = routeSteps(walk, zones);
 assert.deepEqual(steps.map(step=>step.direction), ['straight','right','left']);
 assert.equal(steps[0].landmark.id,'west');
 assert.equal(steps.at(-1).landmark.id,'east');
 assert.ok(Math.abs(metersAt.at(-1)-300)<1e-8);
 assert.ok(Math.abs(steps.reduce((sum,step)=>sum+step.meters,0)-300)<1e-8);
});

test('directions cover the real graph route and handle a starting point at the viewing path', () => {
 const destination = park.zones.find(z=>z.id==='midget');
 const walk = route(park,park.starts[0].node,destination.node);
 const {steps,metersAt} = routeSteps(walk,park.zones);
 assert.ok(steps.length>1);
 assert.equal(steps[0].start,0);
 assert.equal(steps.at(-1).end,walk.ids.length-1);
 assert.ok(Math.abs(metersAt.at(-1)-walk.distance)<1e-8);
 const zero = routeSteps(route(park,destination.node,destination.node),park.zones);
 assert.deepEqual(zero,{steps:[],metersAt:[0]});
});
