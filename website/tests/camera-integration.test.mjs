import {createHash} from 'node:crypto';
import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import {DatabaseSync} from 'node:sqlite';
import {api} from '../worker/api.mjs';
import {validateLiveState,nativeStatus,readCamera} from '../worker/porcupine-native.mjs';
import {SPECIES,predictSpecies,predictSpeciesRaw,speciesFeatures} from '../shared/species-hgb.mjs';
function env(){const db=new DatabaseSync(':memory:');for(const file of ['0000_animal_state.sql','0001_prediction_models.sql','0002_porcupine_service.sql'])db.exec(fs.readFileSync('drizzle/'+file,'utf8').replaceAll('--> statement-breakpoint',''));return {PORCUPINE_SERVICE_ENABLED:'1',PORCUPINE_NATIVE_ENABLED:'1',AI_WRITE_TOKEN:'unit-camera',DB:{prepare(sql){const s=db.prepare(sql);let a=[];const q={bind(...v){a=v;return q;},async first(){return s.get(...a)||null;},async all(){return {results:s.all(...a)};},async run(){return s.run(...a);}};return q;}}};}
const weather={getWeather:async()=>({status:'OK',temperature_c:9,humidity_pct:60,weather:'흐림'})};
const call=(path,e,body,token)=>api(new Request('https://example.test'+path,body?{method:'POST',headers:{'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{})},body:JSON.stringify(body)}:{}),e,weather);
const kstNaive=t=>new Date(t+9*3600000).toISOString().slice(0,23);
const PRIVATE=['zone_A','dwell','hidden_probs','last_seen_point','굴입구','타이어은신처','벽쪽모래','덤불더미','관람창앞','zone_seconds','position_confidence'];
function frame({visible=true,age=0,status='OK',kind='RECORDED_VIDEO',uncertain=false,basis='DETECTED',at=Date.now()}={}){
 const t=at-age;
 return {updated:kstNaive(t),visible,schema:'spot-live-state/2',seq:Math.floor(t),session_id:'unit-session',
  animals:[{id:'A',visible,zone:visible?'관람창앞':'굴입구',zone_basis:visible?'OBSERVED':'ESTIMATED_HIDDEN',last_observed_zone:'관람창앞',estimated_hidden_zone:visible?null:'굴입구',hidden_probs:visible?{}:{'굴입구':.8,'타이어은신처':.2},position_confidence:visible?1:.8,last_seen_at:kstNaive(t),last_seen_point:[900,500],current_zone_dwell_sec:42,zone_seconds:{observed:{'관람창앞':42},estimated:{}},flags:[]},{id:'B',visible:false,zone:'굴입구',zone_basis:'PRIOR_ONLY',hidden_probs:{'굴입구':.5,'타이어은신처':.5},position_confidence:.25,flags:['NEVER_SEEN']}],
  state:{zone_A:visible?'관람창앞':'굴입구',zone_B:'굴입구',prev_zone_A:'벽쪽모래',dwell_A:3,recent_visible_ratio:visible?.6:.1},
  source:{type:kind,label:'포큐파인 관찰 0-15초 (18).mp4',pace:'realtime',video_time_sec:52.4,video_duration_sec:293.7,segment_index:3,segment_count:20},
  analysis:{status,detector:'MegaDetector V6 (MDV6-yolov10-e)',detector_mode:'LIVE_INFERENCE',conf_threshold:.3,frame_interval_sec:1,frames_processed:40,infer_sec:5.4,last_frame_at:kstNaive(t),animal_boxes:visible?1:0,secret_debug:'x'},
  tracking:{confidence:.25,uncertain,flags:uncertain?['POSSIBLE_DUPLICATE','NOT_A_FLAG']:[],visibility_basis:basis,location_estimated:true},
  visibility:{recent_ratio_30min:.6,recent_ratio_5min:.7},last_observed_at:kstNaive(t),operator_note:'must not be stored'};
}
test('recorded-video live state is stored, shared and labelled as a test without leaking zone or dwell details',async()=>{
 const e=env();assert.equal((await call('/api/porcupine/live-state',e,frame(),'unit-camera')).status,200);
 for(let i=0;i<2;i++){const d=await(await call('/api/animals',e)).json(),a=d.animals[0],text=JSON.stringify(d);
  assert.equal(a.visibility,'VISIBLE');assert.equal(a.display_visibility,'VISIBLE');assert.equal(a.display_visibility_source,'RECORDED');assert.equal(a.camera_connected,true);assert.equal(a.camera.kind,'RECORDED_VIDEO');assert.equal(a.camera.status,'OK');assert.equal(a.camera.visibility_basis,'DETECTED');assert.ok(a.camera.last_observed_at);
  for(const word of PRIVATE)assert.ok(!text.includes(word),'public animal API leaked '+word);}
 const row=await e.DB.prepare("SELECT document FROM porcupine_runtime WHERE slot='camera'").first(),doc=JSON.parse(row.document);
 assert.equal(doc.operator_note,undefined);assert.equal(doc.analysis.secret_debug,undefined);assert.equal(doc.detail[0].zone,'관람창앞');assert.deepEqual(doc.tracking.flags,[]);
 const p=await(await call('/api/predict?animal_id=african_porcupine&eta_minutes=12',e)).json(),ptext=JSON.stringify(p);
 assert.equal(p.camera_connected,true);assert.equal(p.visible_now,true);assert.equal(p.animal_state_source,'RECORDED_VIDEO_ANALYSIS');assert.match(p.current_reason_note,/녹화 영상/);
 for(const word of PRIVATE)assert.ok(!ptext.includes(word),'prediction API leaked '+word);
});
test('analysis end, camera loss and stopped program disconnect immediately instead of waiting two minutes',async()=>{
 for(const status of ['ENDED','CAMERA_LOST','STOPPED','DETECTOR_ERROR']){const e=env();
  assert.equal((await call('/api/porcupine/live-state',e,frame({age:2000}),'unit-camera')).status,200);
  assert.equal((await call('/api/porcupine/live-state',e,frame({status}),'unit-camera')).status,200);
  const a=(await(await call('/api/animals',e)).json()).animals[0];assert.equal(a.camera_connected,false);assert.equal(a.visibility,'UNKNOWN');assert.equal(a.display_visibility,'INVISIBLE');assert.equal(a.display_visibility_source,'DEFAULT');assert.equal(a.camera.reason,status);
  const p=await(await call('/api/predict?animal_id=african_porcupine&eta_minutes=12',e)).json();assert.equal(p.camera_connected,false);assert.equal(p.animal_state_source,'EXAMPLE_STATE');}
});
test('duplicate and older frames are rejected so stale data never overwrites the newest state',async()=>{
 const e=env(),now=Date.now(),newer=frame({at:now}),older=frame({at:now-5000,visible:false});
 assert.equal((await call('/api/porcupine/live-state',e,newer,'unit-camera')).status,200);
 assert.equal((await call('/api/porcupine/live-state',e,newer,'unit-camera')).status,409);
 assert.equal((await call('/api/porcupine/live-state',e,older,'unit-camera')).status,409);
 assert.equal((await(await call('/api/animals',e)).json()).animals[0].visibility,'VISIBLE');
 assert.equal((await call('/api/porcupine/live-state',e,frame({at:now+10}))).status,401);
});
test('tracking uncertainty and grace-period visibility are surfaced as such, with invalid flags dropped',async()=>{
 const e=env();assert.equal((await call('/api/porcupine/live-state',e,frame({uncertain:true,basis:'RECENT_DETECTION'}),'unit-camera')).status,200);
 const a=(await(await call('/api/animals',e)).json()).animals[0];assert.equal(a.camera.tracking_uncertain,true);assert.equal(a.camera.visibility_basis,'RECENT_DETECTION');
 const doc=JSON.parse((await e.DB.prepare("SELECT document FROM porcupine_runtime WHERE slot='camera'").first()).document);assert.deepEqual(doc.tracking.flags,['POSSIBLE_DUPLICATE']);
 const p=await(await call('/api/predict?animal_id=african_porcupine&eta_minutes=12',e)).json();assert.match(p.current_reason_note,/불확실/);
 if(p.visible_prob!==null)assert.match(p.current_reason,/최근 30초/);
});
test('the video state reaches the provided model unchanged: same probability as the new species predictor with the uploaded state',async()=>{
 const at=Date.parse('2026-11-20T13:45:00+09:00'),e=env(),f=frame({at,visible:false});
 const stored=validateLiveState(f,at+1000);await e.DB.prepare("INSERT INTO porcupine_runtime(slot,document,updated_at) VALUES('camera',?,?)").bind(JSON.stringify(stored),new Date(at).toISOString()).run();
 const cam=await readCamera(e,at+5000);assert.equal(cam.connected,true);assert.deepEqual(cam.live.state,f.state);
 const payload={walk_min:12,now_weather:{weather:'흐림',temp:9,humidity:60,light:15000},forecast:{weather:'흐림',temp:9},sunset:'17:17',crowd:.3};
 const d=await nativeStatus(payload,e,'LIVE',at+5000),model=SPECIES.porcupine.model;
 assert.equal(d.camera_connected,true);assert.equal(d.visible_now,false);
 assert.equal(d.visible_prob,predictSpecies(model,{...f.state,time:'13:45',sunset:'17:17',weekend:false,crowd:.3},payload.now_weather,payload.forecast,12));
 const demo=await nativeStatus(payload,env(),'LIVE',at+5000);assert.equal(demo.visible_prob,.83);assert.equal(demo.animal_state_source,'EXAMPLE_STATE');
});
test('frames without the new fields (original live_camera.py format) are still accepted and shown as unlabelled video analysis',async()=>{
 const e=env(),f={updated:kstNaive(Date.now()),visible:true,animals:[{id:'A',visible:true,zone:'관람창앞'},{id:'B',visible:false,zone:'굴입구'}],state:{zone_A:'관람창앞',zone_B:'굴입구',prev_zone_A:'벽쪽모래',dwell_A:1,recent_visible_ratio:1}};
 assert.equal((await call('/api/porcupine/live-state',e,f,'unit-camera')).status,200);
 const a=(await(await call('/api/animals',e)).json()).animals[0];assert.equal(a.visibility,'VISIBLE');assert.equal(a.camera.kind,'UNSPECIFIED');assert.equal(a.camera_connected,true);
});
test('field and legacy shelter labels share the pooled feature and produce one trained estimate', async () => {
 const at=Date.now(), e=env(), f=frame({at});
 f.state={...f.state,zone_A:'가운데 모래',zone_B:'덤불 뒤',prev_zone_A:'덤불 앞'};
 f.animals[0].zone=f.state.zone_A;
 f.animals[1].zone=f.state.zone_B;
 f.animals[1].estimated_hidden_zone=f.state.zone_B;
 const endpoint='/api/porcupine/live-state';
 assert.equal((await call(endpoint,e,f)).status,401);
 assert.equal((await call(endpoint,e,f,'unit-camera')).status,200);

 const camera=await readCamera(e,at);
 assert.equal(camera.connected,true);
 assert.deepEqual(camera.live.state,f.state);
 assert.equal(camera.live.detail[1].estimated_hidden_zone,'덤불 뒤');
 const nowWeather={weather:'흐림',temp:9,humidity:60,light:15000};
 const forecast={weather:'맑음',temp:10}, sunset='17:17';
 const kst=new Date(at+9*3600000);
 const model=SPECIES.porcupine.model;
 const modelState={...f.state,time:kst.toISOString().slice(11,16),sunset,
  weekend:[0,6].includes(kst.getUTCDay()),zone_A:'벽쪽모래',prev_zone_A:'덤불더미'};
 const pooled=speciesFeatures(model,{...modelState,zone_B:'가려짐'},nowWeather,forecast,10);
 for(const zone_B of ['덤불 뒤','굴입구','타이어은신처'])assert.deepEqual(speciesFeatures(model,
  {...modelState,zone_B},nowWeather,forecast,10),pooled);
 const d=await nativeStatus({walk_min:10,now_weather:nowWeather,forecast,sunset},e,'LIVE',at);
 assert.equal(d.visible_prob,Math.round(predictSpeciesRaw(model,pooled)*100)/100);
 assert.equal(d.visible_now,true);
 assert.ok(!JSON.stringify(d).includes('덤불 뒤'));
 const visitors=await (await call('/api/predict?animal_id=african_porcupine&eta_minutes=10',e)).json();
 assert.equal(visitors.camera_connected,true);
 assert.equal(typeof visitors.probability,'number');
 assert.equal((await call(endpoint,e,{...f,state:{...f.state,zone_A:'덤불 뒤'}},'unit-camera')).status,400);
 assert.equal((await call('/api/macaque/live-state',e,{...f,species:'macaque'},'unit-camera')).status,400);
});

test('compact field uploads deduce visibility and preserve the brush-rear history', async () => {
 const e=env();
 const state={zone_A:'관람창 앞',zone_B:'굴입구',prev_zone_A:'덤불 뒤',dwell_A:0,recent_visible_ratio:.4};
 const update={species:'porcupine',state};
 assert.equal((await call('/api/porcupine/live-state',e,update,'unit-camera')).status,200);
 const camera=await readCamera(e,Date.now());
 assert.deepEqual(camera.live.state,state);
 assert.deepEqual(camera.live.animals.map(animal=>animal.visible),[true,false]);
});

test('recorded demo hold pins the observed state, weather and clock until a new run or heartbeat expiry', async () => {
 const at=Date.now(), e=env();
 const f=frame({visible:false,at,basis:'NOT_DETECTED'});
 f.tracking.observation_status='HIDDEN';
 f.analysis.demo_holding=true;
 f.analysis.detector_mode='CACHED_INFERENCE';
 f.source.replay_policy='TRACKER_REPLAY';
 const endpoint='/api/porcupine/live-state';
 let now=at, temperature=9, reads=0;
 const services={now:()=>now,getWeather:async()=>{reads++;return {status:'OK',weather:'흐림',temperature_c:temperature,humidity_pct:60};}};
 const request=(path,body)=>api(new Request('https://example.test'+path,body?{
  method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer unit-camera'},body:JSON.stringify(body),
 }:{}),e,services);
 assert.equal((await request(endpoint,{...f,source:{...f.source,type:'LIVE_CAMERA'}})).status,400);
 assert.equal((await request(endpoint,{...f,source:{...f.source,replay_policy:null}})).status,400);
 assert.equal((await request(endpoint,f)).status,200);
 const forecast='/api/predict?animal_id=african_porcupine&eta_minutes=12';
 const before=await(await request(forecast)).json();
 assert.equal(before.visible_now,false);
 assert.equal(before.camera.demo_holding,true);
 assert.equal(typeof before.probability,'number');
 assert.ok(!JSON.stringify(before).includes('forecast_hold'));
 assert.equal(reads,1);

 now+=8000;temperature=-10;
 const ping={...f,updated:kstNaive(now),seq:f.seq+1,state:{...f.state,dwell_A:80}};
 assert.equal((await request(endpoint,ping)).status,200);
 const held=await(await request(forecast)).json();
 assert.equal(held.probability,before.probability);
 assert.equal(held.predicted_at,before.predicted_at);
 assert.equal(reads,1);
 assert.equal((await readCamera(e,now)).live.state.dwell_A,3);
 assert.equal((await readCamera(e,now+26000)).camera.reason,'STALE');

 now+=3000;
 assert.equal((await request(endpoint,{...frame({at:now}),session_id:'another-run'})).status,200);
 const restarted=await(await request(forecast)).json();
 assert.equal(restarted.camera.demo_holding,false);
 assert.equal(restarted.probability,0);
 assert.equal(reads,2);
 assert.equal((await readCamera(e,now)).live.forecast_hold,undefined);
});

test('a real live_state.json written by camera/live_camera.py from the demo video passes the server contract unchanged',async()=>{
 const raw=JSON.parse(fs.readFileSync('tests/fixtures/camera/live_state_recorded_video_ended.json','utf8')),at=Date.parse(raw.updated+'+09:00');
 const stored=validateLiveState(raw,at+1000);
 assert.equal(stored.source.type,'RECORDED_VIDEO');assert.equal(stored.analysis.status,'ENDED');assert.equal(stored.detail.length,2);
 assert.deepEqual(stored.state,raw.state);assert.ok(stored.detail.every(a=>a.zone===null||['굴입구','벽쪽모래','덤불더미','타이어은신처','관람창앞'].includes(a.zone)));
 const e=env();await e.DB.prepare("INSERT INTO porcupine_runtime(slot,document,updated_at) VALUES('camera',?,?)").bind(JSON.stringify(stored),new Date(at).toISOString()).run();
 let cam=await readCamera(e,at+5000);assert.equal(cam.connected,false);assert.equal(cam.camera.reason,'ENDED');assert.equal(cam.camera.kind,'RECORDED_VIDEO');
 const ok=validateLiveState({...raw,analysis:{...raw.analysis,status:'OK'}},at+1000);await e.DB.prepare("UPDATE porcupine_runtime SET document=? WHERE slot='camera'").bind(JSON.stringify(ok)).run();
 cam=await readCamera(e,at+5000);assert.equal(cam.connected,true);assert.equal(cam.live.visible,raw.visible);
 const payload={walk_min:12,now_weather:{weather:'흐림',temp:9,humidity:60,light:15000},forecast:{weather:'흐림',temp:9},sunset:'17:17',crowd:.3};
 const d=await nativeStatus(payload,e,'LIVE',at+5000);assert.equal(d.animal_state_source,'RECORDED_VIDEO_ANALYSIS');assert.equal(d.camera_connected,true);
});


test('presentation lock rejects public and legacy writers while keeping the delivered device uploader usable',async()=>{
 const e=env(),token='private-device-unit-'.repeat(4);
 e.PORCUPINE_PRESENTATION_LOCK='1';e.PORCUPINE_DEVICE_TOKEN_HASH=createHash('sha256').update(token).digest('hex');
 for(const path of ['/api/demo/visibility','/api/visibility','/api/prediction/model','/api/integration/access','/api/porcupine/bridge/lease','/api/porcupine/bridge/complete']){
  assert.equal((await call(path,e,{},'unit-camera')).status,423,path);
  assert.equal((await call(path,e,{})).status,423,path);
 }
 for(const t of [undefined,'unit-camera','wrong-device-key'])assert.equal((await call('/api/porcupine/live-state',e,frame(),t)).status,401);
 assert.equal((await call('/api/porcupine/live-state',e,frame(),token)).status,200);
 const a=(await(await call('/api/animals',e)).json()).animals[0];assert.equal(a.visibility,'VISIBLE');
 assert.equal((await call('/api/predict?animal_id=african_porcupine&eta_minutes=12',e)).status,200);
});

test('recorded replay preserves the uploader decision while real live detection gaps remain unknown',async()=>{
 const e=env(),t=Date.now();
 const first=frame({at:t,basis:'RECENT_DETECTION'});first.source.replay_policy='TRACKER_REPLAY';first.tracking.observation_status='UNKNOWN';
 assert.equal((await call('/api/porcupine/live-state',e,first,'unit-camera')).status,200);
 let a=(await(await call('/api/animals',e)).json()).animals[0];assert.equal(a.visibility,'VISIBLE');assert.equal(a.camera.replay_policy,'TRACKER_REPLAY');assert.equal(a.camera.visibility_basis,'RECENT_DETECTION');
 const prediction=await(await call('/api/predict?animal_id=african_porcupine&eta_minutes=12',e)).json();assert.equal(prediction.visible_now,true);assert.match(prediction.current_reason,/보임 상태를 유지/);assert.equal(prediction.model_version,'porcupine-hgb-v2-pooled-hidden');
 const detected=frame({at:t+1,basis:'DETECTED'});detected.source.replay_policy='TRACKER_REPLAY';
 assert.equal((await call('/api/porcupine/live-state',e,detected,'unit-camera')).status,200);
 a=(await(await call('/api/animals',e)).json()).animals[0];assert.equal(a.visibility,'VISIBLE');
 const last=frame({at:t+2,visible:false,basis:'NOT_DETECTED'});last.source.replay_policy='TRACKER_REPLAY';last.tracking.observation_status='UNKNOWN';
 assert.equal((await call('/api/porcupine/live-state',e,last,'unit-camera')).status,200);
 a=(await(await call('/api/animals',e)).json()).animals[0];assert.equal(a.visibility,'INVISIBLE');
 const actual=frame({at:t+3,basis:'RECENT_DETECTION',kind:'LIVE_CAMERA'});actual.source.replay_policy='TRACKER_REPLAY';actual.tracking.observation_status='UNKNOWN';
 assert.equal((await call('/api/porcupine/live-state',e,actual,'unit-camera')).status,200);
 a=(await(await call('/api/animals',e)).json()).animals[0];assert.equal(a.visibility,'UNKNOWN');assert.equal(a.camera.replay_policy,null);
});

test('all 121 saved replay frames in the two-minute rehearsal agree with terminal visibility in independent API reads',async()=>{
 const {spawnSync}=await import('node:child_process');
 const program="import json,sys;from pathlib import Path;sys.path.insert(0,'camera');from replay_analysis import load_recording;print(json.dumps([r for r in load_recording(Path('.'),reset_cuts=False) if 160<=r['t']<=280]))";
 const python=spawnSync('python3',['-c',program],{encoding:'utf8'});assert.equal(python.status,0,python.stderr);
 const rows=JSON.parse(python.stdout),e=env(),start=Date.now();assert.equal(rows.length,121);let previous;const changes=[];
 for(const [i,row] of rows.entries()){
  const doc=frame({at:start+i,visible:row.visible,basis:row.tracking.visibility_basis});doc.source.replay_policy='TRACKER_REPLAY';doc.source.video_time_sec=row.t;doc.animals=row.animals;doc.state=row.state;doc.tracking=row.tracking;
  assert.equal((await call('/api/porcupine/live-state',e,doc,'unit-camera')).status,200);
  for(let client=0;client<2;client++){
   const animal=(await(await call('/api/animals',e)).json()).animals[0];assert.equal(animal.visibility,row.visible?'VISIBLE':'INVISIBLE',`video second ${row.t}`);
  }
  if(previous!==row.visible)changes.push({t:row.t,visible:row.visible});previous=row.visible;
 }
 assert.deepEqual(changes,[{t:160,visible:false},{t:172,visible:true},{t:252,visible:false},{t:271,visible:true}]);
});
