import {SPECIES,predictSpecies} from '../shared/species-hgb.mjs';
import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import {createHash} from 'node:crypto';
import {predictionContext,probabilityEnvelope} from '../worker/porcupine-uncertainty.mjs';
import {loadProvidedModel,predictForWeb} from '../shared/provided-hgb.mjs';
import {nativeStatus,validateLiveState} from '../worker/porcupine-native.mjs';
import {requestService} from '../worker/porcupine-service.mjs';
const at=Date.parse('2026-11-20T13:45:00+09:00'),weather={weather:'흐림',temp:9,humidity:60,light:15000},forecast={weather:'흐림',temp:9};
const payload={walk_min:12,now_weather:weather,forecast,sunset:'17:17',crowd:.3};
const state={zone_A:'굴입구',zone_B:'굴입구',prev_zone_A:'벽쪽모래',dwell_A:40,recent_visible_ratio:0,time:'13:45',sunset:'17:17',weekend:false,crowd:.3};
function frame(){return {updated:new Date(at).toISOString(),visible:false,animals:[{id:'A',visible:false,zone:'굴입구',zone_basis:'ESTIMATED_HIDDEN',position_confidence:.99},{id:'B',visible:false,zone:'굴입구',zone_basis:'PRIOR_ONLY',position_confidence:.5}],state,tracking:{uncertain:true,history_complete:false,history_seconds:12,observation_status:'UNKNOWN'},analysis:{status:'OK'}};}
const env=(f,now=at)=>({PORCUPINE_NATIVE_ENABLED:'1',DB:{prepare(){return {async first(){return {document:JSON.stringify(validateLiveState(f,now)),updated_at:new Date(now).toISOString()};}};}}});
test('unseen and inferred locations generate a sensitivity envelope containing every enumerated model output',async()=>{const m=await loadProvidedModel(),f=frame(),c=predictionContext(f,true);assert.equal(c.states.length,225);const r=probabilityEnvelope(m,state,weather,forecast,12,c);for(const s of c.states){const p=predictForWeb(m,{...state,...s},weather,forecast,12);assert.ok(r.min<=p&&p<=r.max);}assert.ok(r.min<r.max);assert.match(r.note,/신뢰구간/);assert.equal(r.horizon_minutes,10);});
test('two freshly observed, unambiguous animals keep the single v2 fitted-model probability',async()=>{const f=frame();f.visible=true;f.animals=f.animals.map(a=>({...a,visible:true,zone_basis:'OBSERVED',position_confidence:1}));f.tracking={history_complete:true,uncertain:false,flags:[],observation_status:'VISIBLE'};const d=await nativeStatus(payload,env(f),'LIVE',at);assert.equal(d.probability_range,null);assert.equal(d.visible_prob,predictSpecies(SPECIES.porcupine.model,state,weather,forecast,12));});
test('uncertain animal inputs keep the single v2 HGB output and waiting uses that same prediction',async()=>{
 const f=frame(),d=await nativeStatus(payload,env(f),'LIVE',at),m=SPECIES.porcupine.model;
 assert.equal(d.probability_range,null);assert.equal(d.visible_prob,predictSpecies(m,state,weather,forecast,12));assert.equal(d.visible_prob,.83);
 assert.equal(d.wait_guidance.method,'POINT_IN_TIME');assert.equal(d.wait_guidance.status,'ARRIVAL_FAVORABLE');assert.equal(d.explanation_method,'TREE_PATH_REFERENCE');
 const lowAt=Date.parse('2026-11-20T12:00:00+09:00'),lowFrame=frame();lowFrame.updated=new Date(lowAt).toISOString();
 const lowState={...state,time:'12:00'},lowPayload={...payload,walk_min:8},low=await nativeStatus(lowPayload,env(lowFrame,lowAt),'LIVE',lowAt);
 assert.equal(low.visible_prob,predictSpecies(m,lowState,weather,forecast,8));assert.ok(low.wait_guidance.samples.length>0);
 for(const sample of low.wait_guidance.samples)assert.equal(sample.probability,predictSpecies(m,lowState,weather,forecast,sample.after_start_minutes));
 const text=JSON.stringify(d);for(const word of ['zone_A','dwell_A','hidden_probs'])assert.ok(!text.includes(word));
});
test('disconnected camera uses the existing example input without inventing a min/max range',async()=>{
 const d=await nativeStatus(payload,{},'LIVE',at),m=SPECIES.porcupine.model;assert.equal(d.camera_connected,false);assert.equal(d.animal_state_source,'EXAMPLE_STATE');
 assert.equal(d.probability_range,null);assert.equal(d.visible_prob,predictSpecies(m,state,weather,forecast,12));
 const response=await requestService(payload,{},'LIVE',{PORCUPINE_NATIVE_ENABLED:'1'}),publicResult=await response.json();
 assert.equal(response.status,200);assert.equal(publicResult.probability_range,null);assert.equal(publicResult.probability,publicResult.visible_prob);assert.equal(publicResult.label,Math.round(publicResult.visible_prob*100)+'%');
});
test('nearby visibility does not bypass the HGB with a promise of future visibility',async()=>{const r=await requestService({...payload,walk_min:5,scenario_now:new Date(at).toISOString(),scenario_state:'active'}, {},'SCENARIO',{PORCUPINE_NATIVE_ENABLED:'1'});const d=await r.json();assert.equal(d.prediction_status,'PROVIDED_PORCUPINE_SERVICE');assert.equal(typeof d.probability,'number');assert.notEqual(d.label,'도착해도 보여요');});
test('ETA beyond 30 minutes is explicitly outside the model horizon',async()=>{const r=await requestService({...payload,walk_min:45,scenario_now:new Date(at).toISOString()}, {},'SCENARIO',{PORCUPINE_NATIVE_ENABLED:'1'});const d=await r.json();assert.equal(d.probability,null);assert.equal(d.prediction_status,'OUT_OF_MODEL_RANGE');});
test('the supplied Python HGB artifact is byte-for-byte unchanged',()=>{const sha=createHash('sha256').update(fs.readFileSync('backend/spot_porcupine/1_web/porcupine_model.joblib')).digest('hex');assert.equal(sha,'98a6445979655b719f964a14055b6394116d524d41c1e0a4f735c99b1dc31444');});
