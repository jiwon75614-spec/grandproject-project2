import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import {DatabaseSync} from 'node:sqlite';import {api} from '../worker/api.mjs';
function env(){const db=new DatabaseSync(':memory:');for(const file of ['0000_animal_state.sql','0001_prediction_models.sql','0002_porcupine_service.sql'])db.exec(fs.readFileSync('drizzle/'+file,'utf8').replaceAll('--> statement-breakpoint',''));return {PORCUPINE_SERVICE_ENABLED:'1',PORCUPINE_NATIVE_ENABLED:'1',AI_WRITE_TOKEN:'unit-only',DB:{prepare(sql){const s=db.prepare(sql);let a=[];const q={bind(...v){a=v;return q;},async first(){return s.get(...a)||null;},async all(){return {results:s.all(...a)};},async run(){return s.run(...a);}};return q;}}};}
const weather={getWeather:async()=>({status:'OK',temperature_c:9,humidity_pct:60,weather:'흐림'})};
const call=(path,e,body,token)=>api(new Request('https://example.test'+path,body?{method:'POST',headers:{'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{})},body:JSON.stringify(body)}:{}),e,weather);
const input={walk_min:12,now_weather:{weather:'흐림',temp:9,humidity:60,light:15000},forecast:{weather:'흐림',temp:9},sunset:'17:17',crowd:.3,scenario_now:'2026-11-20T13:45:00+09:00'};
const frame=(visible,age=0)=>({updated:new Date(Date.now()-age).toISOString(),visible,animals:[{visible},{visible:false}],state:{zone_A:visible?'관람창앞':'굴입구',zone_B:'굴입구',prev_zone_A:'벽쪽모래',dwell_A:5,recent_visible_ratio:visible?.5:0}});
test('no Python process or heartbeat is required: native server returns 200 and the new model result immediately',async()=>{const e=env();const r=await call('/api/porcupine/service-predict',e,input);assert.equal(r.status,200);const d=await r.json();assert.equal(d.visible_prob,.83);assert.equal(d.implementation,'PROVIDED_HGB_WORKER');assert.equal(d.request_id,undefined);assert.equal((await call('/api/predict?animal_id=african_porcupine&eta_minutes=12',e)).status,200);});
test('native camera upload authenticates, shares visible/hidden state across clients and expires to original demo after two minutes',async()=>{const e=env();assert.equal((await call('/api/porcupine/live-state',e,frame(true))).status,401);assert.equal((await call('/api/porcupine/live-state',e,frame(true),'unit-only')).status,200);for(let i=0;i<2;i++){const d=await(await call('/api/animals',e)).json(),a=d.animals[0];assert.equal(a.visibility,'VISIBLE');assert.equal(a.camera_connected,true);assert.ok(!JSON.stringify(d).includes('zone_A'));}await new Promise(r=>setTimeout(r,5));assert.equal((await call('/api/porcupine/live-state',e,frame(false),'unit-only')).status,200);assert.equal((await(await call('/api/animals',e)).json()).animals[0].visibility,'INVISIBLE');await e.DB.prepare("UPDATE porcupine_runtime SET document=? WHERE slot='camera'").bind(JSON.stringify(frame(true,121000))).run();const a=(await(await call('/api/animals',e)).json()).animals[0];assert.equal(a.camera_connected,false);assert.equal(a.visibility,'UNKNOWN');assert.equal(a.camera.reason,'STALE');assert.equal(a.stale,false);});
test('scenario never overwrites current live state; camera out-of-order observations are rejected',async()=>{const e=env(),f=frame(true);await call('/api/porcupine/live-state',e,f,'unit-only');assert.equal((await call('/api/porcupine/live-state',e,f,'unit-only')).status,409);const d=await(await call('/api/porcupine/service-predict',e,input)).json();assert.equal(d.camera_connected,false);assert.equal(d.visible_now,false);assert.equal((await(await call('/api/animals',e)).json()).animals[0].visibility,'VISIBLE');});
test('macaque uses the new predictor and hyrax keeps its saved example status', async()=>{
 const e=env();
 for(const id of ['japanese_macaque','rock_hyrax']){
  await e.DB.prepare("INSERT INTO animal_state(animal_id,visibility,data_source,official_status,last_updated,observed_at) VALUES(?,'UNKNOWN','AI','CLOSED',?,?)").bind(id,new Date().toISOString(),new Date().toISOString()).run();
  assert.equal((await call('/api/visibility',e,{animal_id:id,visibility:'VISIBLE'},'unit-only')).status,409);
 }
 const animals=(await(await call('/api/animals',e)).json()).animals;
 const macaque=animals.find(a=>a.animal_id==='japanese_macaque'),hyrax=animals.find(a=>a.animal_id==='rock_hyrax');
 assert.equal(macaque.core,true);
 assert.equal(macaque.visibility,'UNKNOWN');
 assert.equal(macaque.data_source,'MACAQUE_SERVICE');
 assert.equal(hyrax.core,false);
 assert.ok(['VISIBLE','INVISIBLE'].includes(hyrax.visibility));
 assert.equal(hyrax.data_source,'FIXED_DEMO');
 const prediction=await(await call('/api/predict?animal_id=japanese_macaque&eta_minutes=8',e)).json();
 assert.equal(prediction.model_version,'macaque-hgb');
 assert.equal(prediction.animal_state_source,'EXAMPLE_STATE');
 assert.equal(prediction.visible_now,null);
 assert.ok(Number.isFinite(prediction.probability));
});
test('authenticated compact uploads keep macaque and existing porcupine observations separate', async()=>{
 const e=env();
 const body={species:'macaque',zone_A:'탁자',zone_B:'내실',prev_zone_A:'내실',dwell_A:3,recent_visible_ratio:.3};
 assert.equal((await call('/api/porcupine/live-state',e,body)).status,401);
 assert.equal((await call('/api/porcupine/live-state',e,{...body,zone_A:'굴입구'},'unit-only')).status,400);
 assert.equal((await call('/api/porcupine/live-state',e,frame(false),'unit-only')).status,200);
 assert.equal((await call('/api/porcupine/live-state',e,body,'unit-only')).status,200);
 const animals=(await(await call('/api/animals',e)).json()).animals;
 assert.equal(animals.find(a=>a.animal_id==='african_porcupine').visibility,'INVISIBLE');
 assert.equal(animals.find(a=>a.animal_id==='japanese_macaque').visibility,'VISIBLE');
 const prediction=await(await call('/api/predict?animal_id=japanese_macaque&eta_minutes=10',e)).json();
 assert.equal(prediction.visible_now,true);
 assert.ok(!JSON.stringify(prediction).includes('zone_A'));
});


test('public prediction service returns numeric probabilities and wait guidance at night without a time restriction',async()=>{
 const e=env();
 for(const clock of ['00:05','09:59','17:00','22:00','23:55']){
  const r=await call('/api/porcupine/service-predict',e,{...input,scenario_now:'2026-11-20T'+clock+':00+09:00'});
  assert.equal(r.status,200);const d=await r.json();assert.equal(d.message,null);
  assert.equal(d.prediction_status,'PROVIDED_PORCUPINE_SERVICE');assert.equal(typeof d.probability,'number');
  assert.notEqual(d.wait_guidance.status,'CLOSED');
 }
});
