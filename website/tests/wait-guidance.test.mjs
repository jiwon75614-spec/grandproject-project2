import {SPECIES,predictSpecies} from '../shared/species-hgb.mjs';
import test from 'node:test';import assert from 'node:assert/strict';
import {recommendWait,WAIT_POLICY} from '../shared/wait-guidance.mjs';
import {nativeStatus} from '../worker/porcupine-native.mjs';
import {requestService} from '../worker/porcupine-service.mjs';
import demo from '../backend/spot_porcupine/1_web/demo_live_state.json' with {type:'json'};
const at=Date.parse('2026-11-20T13:35:00+09:00'),base={walk_min:8.2,arrival_probability:.3,at,pointProbability:n=>({10:.5,15:.72,20:.9,30:.95})[n]};
test('first supported future point above threshold gives waiting AFTER arrival, not total walk time',()=>{const d=recommendWait(base);assert.equal(d.status,'WAIT_RECOMMENDED');assert.equal(d.wait_minutes,6.8);assert.equal(d.probability,.72);assert.equal(d.target_at,new Date(at+15*60000).toISOString());assert.match(d.message,/약 7분/);assert.equal(d.samples[0].after_start_minutes,10);});
test('probabilities need not rise monotonically; earliest qualifying point wins over a later peak',()=>{const d=recommendWait({...base,pointProbability:n=>({10:.71,15:.22,20:.95})[n]});assert.equal(d.wait_minutes,1.8);assert.equal(d.probability,.71);});
test('marginal point probabilities are never added or multiplied into a fake cumulative probability',()=>{const d=recommendWait({...base,pointProbability:()=>.6});assert.equal(d.status,'THRESHOLD_NOT_REACHED');assert.equal(d.wait_minutes,null);assert.ok(d.samples.every(x=>x.probability===.6));assert.equal(d.method,'POINT_IN_TIME');});
test('already favorable arrival, nearby visible rule and invalid future ranges do not invent a wait',()=>{assert.equal(recommendWait({...base,arrival_probability:.7}).status,'ARRIVAL_FAVORABLE');assert.equal(recommendWait({...base,current_visible:true}).status,'NEARBY_VISIBLE');assert.equal(recommendWait({...base,walk_min:31,arrival_probability:.99}).status,'OUT_OF_RANGE');const limit=recommendWait({...base,walk_min:0,arrival_probability:.1,pointProbability:n=>n===20?.9:.2});assert.equal(limit.status,'THRESHOLD_NOT_REACHED');assert.ok(limit.samples.every(s=>s.wait_minutes<=15));assert.equal(recommendWait({...base,unavailable:true}).status,'UNAVAILABLE');});
test('waiting recommendations remain available before opening, after closing and across midnight',()=>{
 for(const clock of ['00:00:00','09:55:00','16:40:30','16:59:00','20:00:00','23:55:00']){
  const now=Date.parse('2026-11-20T'+clock+'+09:00');
  const d=recommendWait({...base,at:now,pointProbability:n=>n===20?.99:.2});
  assert.equal(d.status,'WAIT_RECOMMENDED');assert.equal(d.wait_minutes,11.8);
  assert.equal(d.target_at,new Date(now+20*60000).toISOString());
  assert.ok(d.samples.every(s=>s.wait_minutes<=WAIT_POLICY.max_wait_minutes));
 }
});
test('native wait samples preserve original current animal state and use supported MODEL horizons',async()=>{const body={walk_min:8.2,now_weather:{weather:'흐림',temp:9,humidity:60,light:15000},forecast:{weather:'흐림',temp:9},sunset:'17:17',crowd:.3,scenario_now:new Date(at).toISOString()},d=await nativeStatus(body,{},'SCENARIO'),m=SPECIES.porcupine.model,state={...demo.state,time:'13:35',sunset:'17:17',weekend:false,crowd:.3};for(const s of d.wait_guidance.samples)assert.equal(s.probability,predictSpecies(m,state,body.now_weather,body.forecast,s.after_start_minutes));assert.equal(d.wait_guidance.threshold,.7);assert.ok(!JSON.stringify(d).includes('zone_A'));const response=await requestService(body,{},'SCENARIO',{PORCUPINE_NATIVE_ENABLED:'1'});assert.equal(response.status,200);assert.ok((await response.json()).wait_guidance);});
