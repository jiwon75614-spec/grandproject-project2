import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {loadForest,porcupinePrediction,validatePorcupineInput} from '../worker/porcupine.mjs';
import {predictForWeb,nearestHorizon} from '../shared/porcupine-rf.mjs';
const base={time_str:'14:00',now:{weather:'흐림',temp:14,humidity:65,light:15000},forecast:{weather:'비',temp:11},walk_min:15};
test('exact exported forest matches location-free Python predict_for_web in 324 cases',async()=>{
 const model=await loadForest(),cases=JSON.parse(fs.readFileSync(new URL('./fixtures/porcupine/parity.json',import.meta.url)));
 for(const {input,expected} of cases){const actual=predictForWeb(model,input);const {model_horizon_minutes,...same}=actual;assert.deepEqual(same,expected,JSON.stringify(input));}
 assert.equal(cases.length,324);
});
test('nearby current-visible rule bypasses RF, unknown/hidden do not get guarantee',async()=>{
 const result=await porcupinePrediction({...base,walk_min:10},{currentVisible:true,forestProvider:()=>{throw Error('must bypass RF');}});
 assert.equal(result.prediction_status,'NEARBY_VISIBLE_RULE');assert.equal(result.probability,null);assert.equal(result.label,'도착해도 보여요');
 assert.equal((await porcupinePrediction({...base,walk_min:5},{currentVisible:false})).prediction_status,'SYNTHETIC_RF');
 assert.equal((await porcupinePrediction({...base,walk_min:10.01},{currentVisible:true})).prediction_status,'SYNTHETIC_RF');
});
test('Korean viewing hours and closing-time arrival bypass RF',async()=>{
 for(const [time_str,walk_min] of [['09:59',5],['17:00',0],['23:20',5],['16:55',5]]){const d=await porcupinePrediction({...base,time_str,walk_min},{forestProvider:()=>{throw Error('must bypass RF');}});assert.equal(d.label,'관람 시간이 아니에요');assert.equal(d.probability,null);}
});
test('closest horizon keeps first tie and all declared sensor inputs validated',()=>{
 assert.equal(nearestHorizon(7.5),5);assert.equal(nearestHorizon(12.5),10);assert.equal(nearestHorizon(25),20);assert.equal(nearestHorizon(80),30);
 for(const patch of [{walk_min:NaN},{time_str:'14:99'},{now:{...base.now,light:-1}},{now:{...base.now,weather:'눈'}},{forecast:{weather:'비',temp:'20'}}])assert.throws(()=>validatePorcupineInput({...base,...patch}),/INVALID_/);
});


test('read-only prediction endpoint returns original shape, synthetic status and rejects invalid inputs',async()=>{
 const {api}=await import('../worker/api.mjs');const req=body=>new Request('https://test.invalid/api/porcupine/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const response=await api(req(base),{});assert.equal(response.status,200);const d=await response.json();assert.equal(d.prediction_status,'SYNTHETIC_RF');assert.equal(d.badge,'시범 예측');assert.equal(d.visible_prob,d.probability);assert.equal(d.requires_current_location,false);assert.equal(d.zone_probs,undefined);assert.equal(d.now_zone,undefined);assert.ok(d.forecast_is_demo);
 assert.equal((await api(req({...base,now:{...base.now,humidity:101}}),{})).status,400);
});
test('main map API uses current Korean time and ETA with no simulated clock override in URL',async()=>{
 const {api}=await import('../worker/api.mjs');
 const request=new Request('https://test.invalid/api/predict?animal_id=african_porcupine&eta_minutes=15&time_str=14:00');
 const closed=await (await api(request,{}, {now:()=>Date.parse('2026-11-20T22:00:00+09:00')})).json();assert.equal(closed.prediction_status,'OUTSIDE_VIEWING_HOURS');
 const open=await (await api(request,{}, {now:()=>Date.parse('2026-11-20T14:00:00+09:00')})).json();assert.equal(open.prediction_status,'SYNTHETIC_RF');assert.equal(open.inputs.walk_min,15);
});



test('current animal position is absent from model, config and API, and changing it has no effect',async()=>{
 const {manifest,defaults}=await import('../worker/porcupine.mjs');
 assert.equal(manifest.requires_current_location,false);assert.equal(defaults.zone,undefined);assert.equal(defaults.dwell,undefined);assert.equal(defaults.camera_input,undefined);
 assert.ok(manifest.features.every(name=>!name.startsWith('z_')&&!/zone|dwell|visible_now/.test(name)));
 const plain=await porcupinePrediction(base,{currentVisible:false});
 for(const zone of ['굴입구','벽쪽모래','관람창앞']){const d=await porcupinePrediction({...base,zone,dwell:999},{currentVisible:false});assert.equal(d.visible_prob,plain.visible_prob);assert.equal(d.inputs.zone,undefined);assert.equal(d.inputs.dwell,undefined);assert.equal(d.camera_input,undefined);}
 const {api}=await import('../worker/api.mjs');
 const result=await (await api(new Request('https://test.invalid/api/porcupine/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(base)}),{})).json();
 assert.equal(result.visible_prob,plain.visible_prob);assert.equal(result.now_zone,undefined);
});

test('old current visibility may expire without blocking the location-free probability model',async()=>{
 const {api}=await import('../worker/api.mjs');
 const row={animal_id:'african_porcupine',visibility:'VISIBLE',data_source:'AI',observed_at:new Date(Date.now()-86400000).toISOString()};
 const env={DB:{prepare(){return {bind(){return this;},async first(){return row;}};}}};
 const d=await (await api(new Request('https://test.invalid/api/predict?animal_id=african_porcupine&eta_minutes=5'),env,{now:()=>Date.parse('2026-11-20T14:00:00+09:00')})).json();
 assert.equal(d.prediction_status,'SYNTHETIC_RF');assert.equal(d.requires_current_location,false);assert.equal(d.inputs.zone,undefined);
});
